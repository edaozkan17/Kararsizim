from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import User

from .models import Option, Poll, Vote
from .results import badge, percentages

QUESTION = "Bugün sinemaya mı gitsem, restorana mı?"


def make_poll(author, counts=(0, 0), **fields):
    poll = Poll.objects.create(author=author, question=QUESTION, total_votes=sum(counts), **fields)
    for i, count in enumerate(counts):
        Option.objects.create(poll=poll, text=f"Seçenek {i}", position=i, vote_count=count)
    return poll


class CreatePollTests(TestCase):
    url = reverse("polls:create")

    def setUp(self):
        self.user = User.objects.create_user("yazar", "yazar@example.com", "parola-12345-x")

    def post(self, options, **data):
        self.client.force_login(self.user)
        return self.client.post(self.url, {"question": QUESTION, "description": "", "option": options, **data})

    def assertRejected(self, options, **data):
        response = self.post(options, **data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertFalse(Poll.objects.exists())

    def test_anonymous_is_redirected_to_login(self):
        self.assertRedirects(self.client.get(self.url), "/giris/?next=/anket/olustur/")

    def test_valid_poll_is_created_and_blank_rows_ignored(self):
        response = self.post(["Sinema", "", "  Restoran  "])
        poll = Poll.objects.get()
        self.assertRedirects(response, poll.get_absolute_url())
        self.assertEqual(list(poll.options.values_list("text", "position")), [("Sinema", 0), ("Restoran", 1)])

    def test_one_option_rejected(self):
        self.assertRejected(["Sinema", "  "])

    def test_six_options_rejected(self):
        self.assertRejected([str(i) for i in range(6)])

    def test_duplicate_options_rejected_with_turkish_casing(self):
        self.assertRejected(["İzmir", "izmir"])

    def test_short_question_rejected(self):
        self.assertRejected(["a", "b"], question="Kısa?")

    def test_daily_limit(self):
        for _ in range(10):
            make_poll(self.user)
        response = self.post(["a", "b"])
        self.assertContains(response, "10 anket sınırına")
        self.assertEqual(Poll.objects.count(), 10)


class FeedTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user("yazar", "yazar@example.com", "parola-12345-x")

    def query_count(self):
        with CaptureQueriesContext(connection) as queries:
            self.client.get("/")
        return len(queries)

    def test_query_count_does_not_grow_with_polls(self):
        self.client.force_login(User.objects.create_user("okur", "okur@example.com", "parola-12345-x"))
        make_poll(self.author)
        one = self.query_count()
        for _ in range(19):
            make_poll(self.author)
        self.assertEqual(self.query_count(), one)

    def test_pagination(self):
        for _ in range(25):
            make_poll(self.author)
        first = self.client.get("/")
        self.assertEqual(len(first.context["page"].object_list), 20)
        self.assertContains(first, "Daha fazla göster")
        self.assertEqual(len(self.client.get("/?page=2").context["page"].object_list), 5)

    def test_tabs(self):
        quiet = make_poll(self.author)
        busy = make_poll(self.author)
        closed = make_poll(self.author, status=Poll.Status.CLOSED)
        Vote.objects.create(poll=busy, option=busy.options.first(), voter_key="a")
        self.assertEqual(self.client.get("/?tab=populer").context["page"].object_list[0], busy)
        self.assertEqual(self.client.get("/?tab=kapananlar").context["page"].object_list, [closed])
        self.assertIn(quiet, self.client.get("/?tab=yeni").context["page"].object_list)


class VisibilityAndPrivacyTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user("yazar", "gizli@example.com", "parola-12345-x")
        self.poll = make_poll(self.author, counts=(3, 1))

    def test_percentages_hidden_until_allowed(self):
        response = self.client.get(self.poll.get_absolute_url())
        self.assertNotContains(response, "%75")
        self.assertNotContains(response, "width: 75%")
        self.assertNotContains(response, "Karar net")

        self.client.force_login(self.author)
        response = self.client.get(self.poll.get_absolute_url())
        self.assertContains(response, "%75")
        self.assertContains(response, "Karar net")

    def test_email_never_rendered(self):
        for url in ["/", self.poll.get_absolute_url(), "/kullanici/YAZAR/"]:
            self.assertNotContains(self.client.get(url), "gizli@example.com")


class ResultTests(TestCase):
    def test_percentages_always_sum_to_100(self):
        for counts in ([1, 1, 1], [1, 2, 4], [1] * 3 + [4], [0, 7]):
            self.assertEqual(sum(percentages(counts)), 100, counts)

    def test_badges(self):
        self.assertEqual(badge([0, 0], 0), "İlk oyu sen ver")
        self.assertEqual(badge([52, 48], 100), "Kalabalık da kararsız")
        self.assertEqual(badge([60, 40], 100), "Az farkla önde")
        self.assertEqual(badge([75, 25], 4), "Karar net")

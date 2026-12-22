from django.db import connection
from django.template.loader import render_to_string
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


class VoteTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user("yazar", "gizli@example.com", "parola-12345-x")
        self.voter = User.objects.create_user("okur", "okur@example.com", "parola-12345-x")
        self.poll = make_poll(self.author, counts=(0, 0))
        self.first, self.second = self.poll.options.all()

    def vote(self, option_id, client=None, poll=None):
        poll = poll or self.poll
        return (client or self.client).post(
            f"/anket/{poll.public_id}/oy/", {"option_id": option_id}, headers={"accept": "application/json"}
        )

    def assertCounts(self, total, first):
        self.poll.refresh_from_db()
        self.first.refresh_from_db()
        self.assertEqual((self.poll.total_votes, self.first.vote_count, Vote.objects.count()), (total, first, total))

    def test_anonymous_vote_counts_once_per_session(self):
        response = self.vote(self.first.pk)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["voted_option_id"], self.first.pk)
        self.assertEqual(response.json()["options"][0]["percent"], 100)
        self.assertEqual(self.vote(self.second.pk).status_code, 409)
        self.assertCounts(1, 1)

    def test_user_cannot_vote_twice_from_another_session(self):
        other = self.client_class()
        for client in (self.client, other):
            client.force_login(self.voter)
        self.assertEqual(self.vote(self.first.pk).status_code, 200)
        self.assertEqual(self.vote(self.first.pk, client=other).status_code, 409)
        self.assertCounts(1, 1)

    def test_foreign_or_bad_option_rejected(self):
        foreign = make_poll(self.author).options.first()
        for option_id in (foreign.pk, "abc", ""):
            self.assertEqual(self.vote(option_id).status_code, 400, option_id)
        self.assertCounts(0, 0)

    def test_closed_poll_rejects_votes_and_disables_buttons(self):
        Poll.objects.filter(pk=self.poll.pk).update(status=Poll.Status.CLOSED)
        self.assertEqual(self.vote(self.first.pk).status_code, 403)
        self.assertCounts(0, 0)
        self.assertContains(self.client.get(self.poll.get_absolute_url()), "disabled", count=2)

    def test_form_post_without_js_redirects_and_marks_own_vote(self):
        response = self.client.post(f"/anket/{self.poll.public_id}/oy/", {"option_id": self.first.pk}, follow=True)
        self.assertRedirects(response, self.poll.get_absolute_url())
        self.assertContains(response, "option--mine")
        self.assertNotContains(response, 'name="option_id"')

    def test_csrf_is_enforced(self):
        client = self.client_class(enforce_csrf_checks=True)
        self.assertEqual(self.vote(self.first.pk, client=client).status_code, 403)
        self.assertCounts(0, 0)

    def test_results_hidden_before_voting_and_never_leak_identity(self):
        url = f"/anket/{self.poll.public_id}/sonuc/"
        self.vote(self.first.pk, client=self.client_class())
        data = self.client.get(url).json()
        self.assertEqual(data["total"], 1)
        self.assertEqual([(o["count"], o["percent"]) for o in data["options"]], [(None, None)] * 2)
        self.assertIsNone(data["badge"])
        self.vote(self.second.pk)
        response = self.client.get(url)
        self.assertEqual([o["percent"] for o in response.json()["options"]], [50, 50])
        self.assertNotIn("example.com", response.content.decode())
        self.assertEqual(set(response.json()), {"total", "options", "voted_option_id", "is_open", "badge"})


class OwnerActionTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user("yazar", "yazar@example.com", "parola-12345-x")
        self.poll = make_poll(self.author)
        self.base = self.poll.get_absolute_url()

    def test_others_cannot_close_or_delete(self):
        self.assertEqual(self.client.post(self.base + "kapat/").status_code, 302)
        self.client.force_login(User.objects.create_user("okur", "okur@example.com", "parola-12345-x"))
        for action in ("kapat/", "sil/"):
            self.assertEqual(self.client.post(self.base + action).status_code, 403)
        self.poll.refresh_from_db()
        self.assertTrue(self.poll.is_open)

    def test_owner_closes_then_deletes_with_confirmation(self):
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(self.base + "kapat/").status_code, 405)
        self.client.post(self.base + "kapat/")
        self.poll.refresh_from_db()
        self.assertFalse(self.poll.is_open)
        self.assertContains(self.client.get(self.base + "sil/"), "Geri alınamaz")
        self.assertTrue(Poll.objects.exists())
        self.assertRedirects(self.client.post(self.base + "sil/"), "/")
        self.assertFalse(Poll.objects.exists())


class ResultTests(TestCase):
    def test_percentages_always_sum_to_100(self):
        for counts in ([1, 1, 1], [1, 2, 4], [1] * 3 + [4], [0, 7]):
            self.assertEqual(sum(percentages(counts)), 100, counts)

    def test_badges(self):
        self.assertEqual(badge([0, 0], 0), "İlk oyu sen ver")
        self.assertEqual(badge([52, 48], 100), "Kalabalık da kararsız")
        self.assertEqual(badge([60, 40], 100), "Az farkla önde")
        self.assertEqual(badge([75, 25], 4), "Karar net")


class PagePolishTests(TestCase):
    def test_share_meta_uses_question(self):
        poll = make_poll(User.objects.create_user("yazar", "yazar@example.com", "parola-12345-x"))
        response = self.client.get(poll.get_absolute_url())
        self.assertContains(response, f'<meta property="og:title" content="{QUESTION}">', html=True)
        self.assertContains(response, 'content="http://testserver/static/img/og.png"')

    def test_custom_404_and_500(self):
        response = self.client.get("/anket/yokboyle/")
        self.assertContains(response, "Sayfa bulunamadı", status_code=404)
        self.assertIn("Bir şeyler ters gitti", render_to_string("500.html"))

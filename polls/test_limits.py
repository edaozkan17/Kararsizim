from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import Client, TestCase
from django.utils import timezone

from accounts import throttle

from . import services
from .models import Poll, Vote

PASSWORD = "Uzun-Parola-9137"


class LimitTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("sahip", "sahip@example.com", PASSWORD)

    def poll(self, question="Sınır testi sorusu"):
        return services.create_poll(author=self.user, question=question, description="", options=["a", "b"])

    def vote(self, client, poll, **extra):
        data = {"option_id": poll.options.first().pk}
        return client.post(f"/anket/{poll.public_id}/oy/", data, HTTP_ACCEPT="application/json", **extra)

    def test_anonymous_votes_per_poll_and_address_are_limited(self):
        poll = self.poll()
        for _ in range(throttle.ANON_VOTE_LIMIT_PER_POLL):
            self.assertEqual(self.vote(Client(), poll).status_code, 200)
        response = self.vote(Client(), poll)
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("options", response.json())
        self.assertEqual(self.vote(Client(), poll, REMOTE_ADDR="10.0.0.2").status_code, 200)
        poll.refresh_from_db()
        self.assertEqual(poll.total_votes, throttle.ANON_VOTE_LIMIT_PER_POLL + 1)

    def test_cannot_vote_again_after_logging_in(self):
        poll = self.poll()
        self.assertEqual(self.vote(self.client, poll).status_code, 200)
        self.client.post("/giris/", {"username": "sahip", "password": PASSWORD})
        self.assertIn("_auth_user_id", self.client.session)
        self.assertEqual(self.vote(self.client, poll).status_code, 409)
        poll.refresh_from_db()
        self.assertEqual(poll.total_votes, 1)

    def test_deleting_polls_does_not_reset_daily_limit(self):
        for i in range(services.DAILY_POLL_LIMIT):
            self.poll(f"Silinecek soru {i}").delete()
        with self.assertRaises(services.DailyLimitReached):
            self.poll()


class SmallFixTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser("yonetici", "y@example.com", PASSWORD)
        self.poll = services.create_poll(author=self.admin, question="Küçük düzeltme sorusu", description="", options=["a", "b"])
        self.url = f"/anket/{self.poll.public_id}/oy/"

    def vote(self, option_id, client=None):
        return (client or Client()).post(self.url, {"option_id": option_id}, HTTP_ACCEPT="application/json")

    def test_nul_in_option_is_a_form_error(self):
        self.client.force_login(self.admin)
        response = self.client.post("/anket/olustur/", {"question": "Geçerli bir soru metni", "option": ["a\x00", "b"]})
        self.assertContains(response, "geçersiz bir karakter")

    def test_rejected_votes_do_not_create_sessions(self):
        self.assertEqual(self.vote("x").status_code, 400)
        option = self.poll.options.first().pk
        for _ in range(throttle.ANON_VOTE_LIMIT_PER_POLL):
            self.vote(option)
        before = Session.objects.count()
        self.assertEqual(self.vote(option).status_code, 429)
        self.assertEqual(Session.objects.count(), before)

    def test_expired_sessions_are_pruned(self):
        Session.objects.create(session_key="eski", session_data="", expire_date=timezone.now() - timedelta(days=1))
        throttle.prune()
        self.assertFalse(Session.objects.filter(session_key="eski").exists())

    def test_admin_cannot_delete_votes_but_can_delete_polls(self):
        self.vote(self.poll.options.first().pk)
        vote = Vote.objects.get()
        self.client.force_login(self.admin)
        response = self.client.post(f"/admin/polls/vote/{vote.pk}/delete/", {"post": "yes"})
        self.assertEqual(response.status_code, 403)
        self.client.post(f"/admin/polls/poll/{self.poll.pk}/delete/", {"post": "yes"})
        self.assertFalse(Poll.objects.exists())
        self.assertFalse(Vote.objects.exists())

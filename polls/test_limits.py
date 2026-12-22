from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from accounts import throttle

from . import services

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

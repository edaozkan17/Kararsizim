from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from . import throttle
from .models import RateEvent

PASSWORD = "Uzun-Parola-9137"


class LoginThrottleTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user("Deneme", "deneme@example.com", PASSWORD, is_staff=True)

    def login(self, password, username="deneme", url="/giris/", **extra):
        return self.client.post(url, {"username": username, "password": password}, **extra)

    def fail(self, times, **kwargs):
        for i in range(times):
            self.login(f"yanlis-{i}", **kwargs)

    def test_correct_password_is_rejected_after_limit(self):
        self.fail(throttle.LOGIN_LIMIT_PER_ACCOUNT)
        response = self.login(PASSWORD, username="DENEME")
        self.assertContains(response, "Çok fazla hatalı deneme")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_admin_login_is_limited_too(self):
        self.fail(throttle.LOGIN_LIMIT_PER_ACCOUNT, url="/admin/login/")
        self.login(PASSWORD, url="/admin/login/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_other_address_is_not_locked_out(self):
        self.fail(throttle.LOGIN_LIMIT_PER_ACCOUNT)
        response = self.login(PASSWORD, REMOTE_ADDR="10.0.0.2")
        self.assertEqual(response.status_code, 302)

    def test_lock_expires(self):
        self.fail(throttle.LOGIN_LIMIT_PER_ACCOUNT)
        RateEvent.objects.update(created_at=timezone.now() - throttle.LOGIN_WINDOW - timedelta(seconds=1))
        self.assertEqual(self.login(PASSWORD).status_code, 302)

    def test_successful_login_leaves_no_events(self):
        self.fail(3)
        self.login(PASSWORD)
        self.assertEqual(RateEvent.objects.filter(scope="login").count(), 0)
        self.assertEqual(RateEvent.objects.filter(scope="login_ip").count(), 3)


class RegisterThrottleTests(TestCase):
    def register(self, i):
        self.client.logout()
        data = {"username": f"kisi_{i}", "email": f"k{i}@example.com", "password1": PASSWORD, "password2": PASSWORD}
        return self.client.post("/kayit/", data)

    def test_accounts_per_address_are_limited(self):
        for i in range(throttle.REGISTER_LIMIT_PER_IP):
            self.assertEqual(self.register(i).status_code, 302)
        self.assertEqual(self.register(99).status_code, 429)
        self.assertEqual(get_user_model().objects.count(), throttle.REGISTER_LIMIT_PER_IP)


class ClientIpTests(TestCase):
    def request(self):
        return RequestFactory().get("/", HTTP_X_FORWARDED_FOR="203.0.113.7", REMOTE_ADDR="10.0.0.1")

    @override_settings(TRUST_FORWARDED_FOR=False)
    def test_header_ignored_without_proxy(self):
        self.assertEqual(throttle.client_ip(self.request()), "10.0.0.1")

    @override_settings(TRUST_FORWARDED_FOR=True)
    def test_header_used_behind_proxy(self):
        self.assertEqual(throttle.client_ip(self.request()), "203.0.113.7")

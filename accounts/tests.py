from django.test import TestCase
from django.urls import reverse

from .models import User

PASSWORD = "cok-gizli-parola-42"


def register_data(**overrides):
    data = {"username": "Deneme_1", "email": "deneme@example.com", "password1": PASSWORD, "password2": PASSWORD}
    return {**data, **overrides}


class RegisterTests(TestCase):
    url = reverse("accounts:register")

    def setUp(self):
        User.objects.create_user("KullaniciAdi", "var@example.com", PASSWORD)

    def assertRejected(self, field, **data):
        response = self.client.post(self.url, register_data(**data))
        self.assertEqual(response.status_code, 200)
        self.assertIn(field, response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_success_logs_in_and_welcomes_without_exposing_email(self):
        response = self.client.post(self.url, register_data(), follow=True)
        self.assertRedirects(response, "/")
        self.assertContains(response, "Hoş geldin, @Deneme_1")
        self.assertNotContains(response, "deneme@example.com")
        self.assertIn("_auth_user_id", self.client.session)

    def test_duplicate_email_rejected(self):
        self.assertRejected("email", email="VAR@example.com")

    def test_username_is_unique_case_insensitively(self):
        self.assertRejected("username", username="kullaniciadi")

    def test_invalid_characters_rejected(self):
        self.assertRejected("username", username="ayşe!")

    def test_reserved_username_rejected(self):
        self.assertRejected("username", username="Admin")

    def test_weak_password_rejected(self):
        self.assertRejected("password2", password1="123", password2="123")


class LoginLogoutTests(TestCase):
    def setUp(self):
        User.objects.create_user("KullaniciAdi", "var@example.com", PASSWORD)

    def test_login_is_case_insensitive_and_honours_next(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "kullaniciadi", "password": PASSWORD, "next": "/anket/olustur/"},
        )
        self.assertRedirects(response, "/anket/olustur/", fetch_redirect_response=False)

    def test_external_next_is_ignored(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "KullaniciAdi", "password": PASSWORD, "next": "https://evil.example/"},
        )
        self.assertRedirects(response, "/")

    def test_create_notice_shown(self):
        response = self.client.get(reverse("accounts:login"), {"next": "/anket/olustur/"})
        self.assertContains(response, "Anket oluşturmak için giriş yapman gerekiyor")
        self.assertContains(response, "Kullanıcı adı")

    def test_logout_requires_post(self):
        self.client.login(username="KullaniciAdi", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), "/")
        self.assertNotIn("_auth_user_id", self.client.session)

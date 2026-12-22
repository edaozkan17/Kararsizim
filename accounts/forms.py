from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm

from .models import User

RESERVED_USERNAMES = {"admin", "root", "api", "static", "anket", "giris", "kayit", "cikis", "kullanici", "hakkinda"}


class RegisterForm(BaseUserCreationForm):
    class Meta:
        model = User
        fields = ("username", "email")
        labels = {"username": "Kullanıcı adı", "email": "E-posta"}
        help_texts = {"username": "3–20 karakter: harf, rakam ve alt çizgi.", "email": "Kimseye gösterilmez."}

    def clean_username(self):
        username = self.cleaned_data["username"]
        if username.lower() in RESERVED_USERNAMES:
            raise forms.ValidationError("Bu kullanıcı adı ayrılmış. Başka bir ad seç.")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Bu kullanıcı adı alınmış. Başka bir ad seç.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Bu e-posta ile zaten bir hesap var. Giriş yapmayı dene.")
        return email


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Kullanıcı adı veya parola hatalı.",
    }

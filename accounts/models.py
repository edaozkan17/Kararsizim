from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

username_validator = RegexValidator(
    regex=r"^[a-zA-Z0-9_]{3,20}$",
    message="Kullanıcı adı 3–20 karakter olmalı; sadece harf, rakam ve alt çizgi içerebilir.",
)


class UserManager(DjangoUserManager):
    # Kullanıcı adları büyük/küçük harf duyarsız benzersiz olduğu için girişte de öyle aranır.
    def get_by_natural_key(self, username):
        return self.get(username__iexact=username)


class User(AbstractUser):
    username = models.CharField("kullanıcı adı", max_length=20, unique=True, validators=[username_validator])
    email = models.EmailField(unique=True)

    objects = UserManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("username"), name="uniq_username_ci"),
            models.UniqueConstraint(Lower("email"), name="uniq_email_ci"),
        ]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

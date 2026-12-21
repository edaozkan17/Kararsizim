from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

username_validator = RegexValidator(
    regex=r"^[a-zA-Z0-9_]{3,20}$",
    message="Kullanıcı adı 3–20 karakter olmalı; sadece harf, rakam ve alt çizgi içerebilir.",
)


class User(AbstractUser):
    username = models.CharField(max_length=20, unique=True, validators=[username_validator])
    email = models.EmailField(unique=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("username"), name="uniq_username_ci"),
            models.UniqueConstraint(Lower("email"), name="uniq_email_ci"),
        ]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

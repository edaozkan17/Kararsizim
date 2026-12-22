from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth.views import LoginView, LogoutView
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse

from . import throttle
from .forms import LoginForm, RegisterForm


def register(request):
    if request.user.is_authenticated:
        return redirect("polls:index")

    form = RegisterForm(request.POST or None)
    ip_key = throttle.hashed(throttle.client_ip(request))
    if request.method == "POST" and form.is_valid():
        if throttle.count("register", ip_key, throttle.HOUR) >= throttle.REGISTER_LIMIT_PER_IP:
            form.add_error(None, "Bu ağdan çok fazla hesap açıldı. Bir saat sonra tekrar dene.")
            return render(request, "accounts/register.html", {"form": form}, status=429)
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            # Aynı anda gelen iki kayıt form kontrolünü birlikte geçebilir.
            form.add_error(None, "Bu kullanıcı adı veya e-posta az önce alındı. Tekrar dene.")
        else:
            throttle.record("register", ip_key)
            auth_login(request, user)
            messages.success(request, f"Hoş geldin, @{user.username}")
            return redirect("polls:index")

    return render(request, "accounts/register.html", {"form": form})


class Login(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["from_create"] = self.get_redirect_url() == "/anket/olustur/"
        return context


logout = LogoutView.as_view()
login = Login.as_view()

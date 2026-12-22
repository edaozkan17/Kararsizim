import hashlib
import hmac
from datetime import timedelta

from django.conf import settings
from django.contrib.sessions.models import Session
from django.utils import timezone

from .models import RateEvent

LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_LIMIT_PER_ACCOUNT = 10
LOGIN_LIMIT_PER_IP = 50

HOUR = timedelta(hours=1)
REGISTER_LIMIT_PER_IP = 5
ANON_VOTE_LIMIT_PER_POLL = 5
ANON_VOTE_LIMIT_PER_IP = 60

KEEP = timedelta(days=2)


def client_ip(request):
    # Vercel bu başlığı kendisi yazar; yerelde istemci istediğini gönderebileceği için güvenilmez.
    if settings.TRUST_FORWARDED_FOR:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return request.META.get("REMOTE_ADDR", "")


def hashed(*parts):
    # Ham IP ve kullanıcı adı saklanmaz.
    message = "\n".join(str(part) for part in parts).encode("utf-8", "surrogatepass")
    return hmac.new(settings.VOTER_KEY_SALT.encode(), message, hashlib.sha256).hexdigest()


def count(scope, key, window):
    return RateEvent.objects.filter(scope=scope, key=key, created_at__gte=timezone.now() - window).count()


def record(scope, key):
    return RateEvent.objects.create(scope=scope, key=key)


def prune():
    RateEvent.objects.filter(created_at__lt=timezone.now() - KEEP).delete()
    # Cron olmadığı için süresi dolmuş oturumlar da burada temizlenir.
    Session.objects.filter(expire_date__lt=timezone.now()).delete()


def _login_keys(request, username):
    ip = client_ip(request)
    return hashed(username.lower(), ip), hashed(ip)


def login_blocked(request, username):
    account_key, ip_key = _login_keys(request, username)
    return (
        count("login", account_key, LOGIN_WINDOW) >= LOGIN_LIMIT_PER_ACCOUNT
        or count("login_ip", ip_key, LOGIN_WINDOW) >= LOGIN_LIMIT_PER_IP
    )


def record_login_attempt(request, username):
    """Parola denenmeden önce yazılır; başarılı girişte clear_login_attempts geri alır."""
    prune()
    account_key, ip_key = _login_keys(request, username)
    record("login", account_key)
    return record("login_ip", ip_key)


def clear_login_attempts(request, username, ip_event):
    account_key, _ = _login_keys(request, username)
    RateEvent.objects.filter(scope="login", key=account_key).delete()
    ip_event.delete()

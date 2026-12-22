from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from . import throttle


class ThrottledModelBackend(ModelBackend):
    """Sınır burada olduğu için hem /giris/ hem /admin/login/ korunur."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if request is None or username is None or password is None:
            return super().authenticate(request, username=username, password=password, **kwargs)
        if throttle.login_blocked(request, username):
            raise PermissionDenied
        ip_event = throttle.record_login_attempt(request, username)
        user = super().authenticate(request, username=username, password=password, **kwargs)
        if user:
            throttle.clear_login_attempts(request, username, ip_event)
        return user

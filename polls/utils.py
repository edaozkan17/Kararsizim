import hashlib
import secrets
import string

from django.conf import settings

_ALPHABET = string.ascii_letters + string.digits


def generate_public_id(length=10):
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def voter_key_for(session_key):
    return hashlib.sha256((session_key + settings.VOTER_KEY_SALT).encode()).hexdigest()


def ensure_voter_key(request):
    if not request.session.session_key:
        request.session.save()
    return voter_key_for(request.session.session_key)

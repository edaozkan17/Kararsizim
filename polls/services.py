from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .models import Option, Poll

DAILY_POLL_LIMIT = 10


class DailyLimitReached(Exception):
    pass


@transaction.atomic
def create_poll(*, author, question, description, options):
    # Kullanıcı satırı kilitlenir ki eşzamanlı istekler günlük sınırı birlikte aşamasın.
    get_user_model().objects.select_for_update().get(pk=author.pk)

    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    if Poll.objects.filter(author=author, created_at__gte=today).count() >= DAILY_POLL_LIMIT:
        raise DailyLimitReached

    poll = Poll.objects.create(author=author, question=question, description=description)
    Option.objects.bulk_create(Option(poll=poll, text=text, position=i) for i, text in enumerate(options))
    return poll

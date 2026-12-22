from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from accounts import throttle

from .models import Option, Poll, Vote

DAILY_POLL_LIMIT = 10


class DailyLimitReached(Exception):
    pass


@transaction.atomic
def create_poll(*, author, question, description, options):
    # Kullanıcı satırı kilitlenir ki eşzamanlı istekler günlük sınırı birlikte aşamasın.
    get_user_model().objects.select_for_update().get(pk=author.pk)

    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    # Silinen anketler de sayılsın diye oluşturma olayları ayrıca tutulur.
    key = throttle.hashed("poll", author.pk)
    created = max(
        Poll.objects.filter(author=author, created_at__gte=today).count(),
        throttle.RateEvent.objects.filter(scope="poll", key=key, created_at__gte=today).count(),
    )
    if created >= DAILY_POLL_LIMIT:
        raise DailyLimitReached
    throttle.record("poll", key)

    poll = Poll.objects.create(author=author, question=question, description=description)
    Option.objects.bulk_create(Option(poll=poll, text=text, position=i) for i, text in enumerate(options))
    return poll


class PollClosed(Exception):
    pass


class InvalidOption(Exception):
    pass


class AlreadyVoted(Exception):
    pass


class TooManyVotes(Exception):
    pass


def _anonymous_limits(poll, ip):
    return (
        ("vote_poll", throttle.hashed(ip, poll.pk), throttle.ANON_VOTE_LIMIT_PER_POLL),
        ("vote_ip", throttle.hashed(ip), throttle.ANON_VOTE_LIMIT_PER_IP),
    )


def _check_anonymous_limit(poll, ip):
    if any(throttle.count(scope, key, throttle.HOUR) >= limit for scope, key, limit in _anonymous_limits(poll, ip)):
        raise TooManyVotes


def _count_anonymous_vote(poll, ip):
    _check_anonymous_limit(poll, ip)
    for scope, key, _ in _anonymous_limits(poll, ip):
        throttle.record(scope, key)


def _option_of(poll, option_id):
    if not str(option_id).isdecimal():
        raise InvalidOption
    option = Option.objects.filter(poll=poll, pk=option_id).first()
    if option is None:
        raise InvalidOption
    return option


def cast_vote(*, poll, option_id, user, get_voter_key, ip, new_visitor=False, seen_in_session=False):
    user = user if user.is_authenticated else None
    # get_voter_key oturum satırı yazar; geçersiz ya da sınıra takılan istekler için çağrılmaz.
    if not poll.is_open:
        raise PollClosed
    option = _option_of(poll, option_id)
    if user is None and new_visitor:
        _check_anonymous_limit(poll, ip)
    voter_key = get_voter_key()
    identity = {"user": user} if user else {"voter_key": voter_key}
    try:
        with transaction.atomic():
            # Kilit, oylama sırasında anketin kapanmasını ve aynı kişinin yarışan isteklerini sıraya sokar.
            locked = Poll.objects.select_for_update().get(pk=poll.pk)
            if not locked.is_open:
                raise PollClosed
            # seen_in_session: anonim oy verip sonra giriş yapan kişi ikinci kez oy veremez.
            if seen_in_session or Vote.objects.filter(poll=locked, **identity).exists():
                raise AlreadyVoted
            if user is None:
                _count_anonymous_vote(locked, ip)
            Vote.objects.create(poll=locked, option=option, user=user, voter_key=voter_key)
            Option.objects.filter(pk=option.pk).update(vote_count=F("vote_count") + 1)
            Poll.objects.filter(pk=locked.pk).update(total_votes=F("total_votes") + 1)
    except IntegrityError as error:
        raise AlreadyVoted from error


def close_poll(poll):
    Poll.objects.filter(pk=poll.pk).update(status=Poll.Status.CLOSED)

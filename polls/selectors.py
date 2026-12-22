from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import Poll, Vote
from .utils import voter_key_for

TABS = {"yeni": "Yeni", "populer": "Popüler", "kapananlar": "Kapananlar"}


def _base():
    return Poll.objects.select_related("author").prefetch_related("options")


def feed(tab):
    now = timezone.now()
    if tab == "populer":
        recent = Count("votes", filter=Q(votes__created_at__gte=now - timedelta(days=7)))
        return _base().annotate(recent_votes=recent).order_by("-recent_votes", "-created_at")
    if tab == "kapananlar":
        return _base().filter(Q(status=Poll.Status.CLOSED) | Q(closes_at__lte=now)).order_by("-created_at")
    return _base().order_by("-created_at")


def poll_by_public_id():
    return _base()


def polls_of(user):
    return _base().filter(author=user).order_by("-created_at")


def totals_of(user):
    totals = Poll.objects.filter(author=user).aggregate(polls=Count("pk"), votes=Sum("total_votes"))
    return {"polls": totals["polls"], "votes": totals["votes"] or 0}


def voted_poll_ids(request, polls):
    voted = set(request.session.get("voted_polls", []))
    if request.user.is_authenticated:
        voted.update(Vote.objects.filter(user=request.user, poll__in=polls).values_list("poll_id", flat=True))
    return voted


def voted_option_id(request, poll):
    identity = Q()
    if request.user.is_authenticated:
        identity |= Q(user=request.user)
    if request.session.session_key:
        identity |= Q(user__isnull=True, voter_key=voter_key_for(request.session.session_key))
    if not identity:
        return None
    return Vote.objects.filter(identity, poll=poll).values_list("option_id", flat=True).first()

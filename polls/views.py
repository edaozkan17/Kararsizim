from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.throttle import client_ip

from . import selectors, services
from .forms import PollForm
from .models import Poll
from .results import attach_results
from .utils import ensure_voter_key

PAGE_SIZE = 20


def _page(request, queryset):
    page = Paginator(queryset, PAGE_SIZE).get_page(request.GET.get("page"))
    page.object_list = list(page.object_list)
    voted = selectors.voted_poll_ids(request, page.object_list)
    attach_results(page.object_list, request.user, voted)
    return page


def index(request):
    tab = request.GET.get("tab")
    if tab not in selectors.TABS:
        tab = "yeni"
    return render(
        request,
        "polls/index.html",
        {"tab": tab, "tabs": selectors.TABS.items(), "page": _page(request, selectors.feed(tab))},
    )


def _load(request, public_id):
    poll = get_object_or_404(selectors.poll_by_public_id(), public_id=public_id)
    poll.voted_option_id = selectors.voted_option_id(request, poll)
    voted = selectors.voted_poll_ids(request, [poll])
    if poll.voted_option_id:
        voted.add(poll.pk)
    attach_results([poll], request.user, voted)
    return poll


def _results_data(poll):
    return {
        "total": poll.total,
        "options": [{key: row[key] for key in ("id", "text", "count", "percent")} for row in poll.rows],
        "voted_option_id": poll.voted_option_id,
        "is_open": poll.is_open,
        "badge": poll.badge,
    }


def detail(request, public_id):
    return render(request, "polls/detail.html", {"poll": _load(request, public_id)})


@require_GET
def results(request, public_id):
    return JsonResponse(_results_data(_load(request, public_id)))


@require_POST
def vote(request, public_id):
    poll = get_object_or_404(Poll, public_id=public_id)
    wants_json = "application/json" in request.headers.get("Accept", "") or "X-Requested-With" in request.headers
    status, message = 200, "Oyun kaydedildi."

    try:
        services.cast_vote(
            poll=poll,
            option_id=request.POST.get("option_id", ""),
            user=request.user,
            get_voter_key=lambda: ensure_voter_key(request),
            ip=client_ip(request),
            new_visitor=not request.session.session_key,
            seen_in_session=poll.pk in request.session.get("voted_polls", []),
        )
    except services.PollClosed:
        status, message = 403, "Bu anket kapandı."
    except services.InvalidOption:
        error = "Bu seçenek bu ankete ait değil."
        return JsonResponse({"error": error}, status=400) if wants_json else HttpResponseBadRequest(error)
    except services.TooManyVotes:
        error = "Bu ağdan çok fazla oy geldi. Biraz sonra tekrar dene."
        if wants_json:
            return JsonResponse({"error": error}, status=429)
        messages.info(request, error)
        return redirect(poll)
    except services.AlreadyVoted:
        status, message = 409, "Bu ankete zaten oy verdin."

    if status != 403:
        voted = request.session.get("voted_polls", [])
        if poll.pk not in voted:
            request.session["voted_polls"] = [*voted, poll.pk]

    if not wants_json:
        messages.info(request, message)
        return redirect(poll)
    return JsonResponse({**_results_data(_load(request, public_id)), "message": message}, status=status)


def _own_poll(request, public_id):
    poll = get_object_or_404(Poll, public_id=public_id)
    if poll.author_id != request.user.pk:
        raise PermissionDenied
    return poll


@login_required
@require_POST
def close(request, public_id):
    poll = _own_poll(request, public_id)
    services.close_poll(poll)
    messages.success(request, "Anket kapatıldı.")
    return redirect(poll)


@login_required
@require_http_methods(["GET", "POST"])
def delete(request, public_id):
    poll = _own_poll(request, public_id)
    if request.method == "POST":
        poll.delete()
        messages.success(request, "Anket silindi.")
        return redirect("polls:index")
    return render(request, "polls/delete.html", {"poll": poll})


@login_required
def create(request):
    form = PollForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            poll = services.create_poll(author=request.user, **form.cleaned_data)
        except services.DailyLimitReached:
            form.add_error(None, "Bugünlük 10 anket sınırına ulaştın. Yarın tekrar dene.")
        else:
            messages.success(request, "Anketin yayında.")
            return redirect(poll)
    return render(request, "polls/create.html", {"form": form})


def profile(request, username):
    author = get_object_or_404(get_user_model(), username__iexact=username)
    return render(
        request,
        "polls/profile.html",
        {"author": author, "totals": selectors.totals_of(author), "page": _page(request, selectors.polls_of(author))},
    )

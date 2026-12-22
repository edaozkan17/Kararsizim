from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from . import selectors, services
from .forms import PollForm
from .results import attach_results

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


def detail(request, public_id):
    poll = get_object_or_404(selectors.poll_by_public_id(), public_id=public_id)
    attach_results([poll], request.user, selectors.voted_poll_ids(request, [poll]))
    return render(request, "polls/detail.html", {"poll": poll})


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

from django.contrib import admin

from .models import Option, Poll, Vote


class OptionInline(admin.TabularInline):
    model = Option
    extra = 0
    readonly_fields = ("vote_count",)


@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ("question", "author", "status", "total_votes", "created_at")
    list_filter = ("status",)
    search_fields = ("question", "public_id")
    inlines = [OptionInline]
    readonly_fields = ("total_votes",)


@admin.register(Option)
class OptionAdmin(admin.ModelAdmin):
    list_display = ("text", "poll", "position", "vote_count")
    readonly_fields = ("vote_count",)


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("poll", "option", "user", "created_at")

    # Sayaçlar yalnızca oy verilirken güncellendiği için oylar elle değiştirilmez.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        # Anket silinirken oylarının da silinebilmesi için yalnızca oy sayfalarında kapalı.
        if request.resolver_match and request.resolver_match.url_name.startswith("polls_vote_"):
            return False
        return super().has_delete_permission(request, obj)

from django.contrib import admin
from .models import TrophyAward


@admin.register(TrophyAward)
class TrophyAwardAdmin(admin.ModelAdmin):
    list_display = ["user", "trophy_key", "earned_at"]
    list_filter = ["trophy_key", "earned_at"]
    search_fields = ["user__username", "trophy_key"]
    readonly_fields = ["earned_at"]

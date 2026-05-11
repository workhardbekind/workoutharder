from django.contrib import admin
from .models import Challenge, ChallengeParticipant


class ChallengeParticipantInline(admin.TabularInline):
    model = ChallengeParticipant
    extra = 0
    readonly_fields = ["current_value", "activity_count", "joined_at"]


@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    list_display = ["title", "metric", "activity_type", "start_date", "end_date", "is_active", "participant_count"]
    list_filter = ["metric", "activity_type", "is_active", "is_public"]
    search_fields = ["title"]
    readonly_fields = ["invite_code", "created_at"]
    inlines = [ChallengeParticipantInline]

from django.contrib import admin
from .models import Challenge, ChallengeMessage, ChallengeParticipant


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


@admin.register(ChallengeMessage)
class ChallengeMessageAdmin(admin.ModelAdmin):
    list_display = ["challenge", "user", "content_preview", "created_at"]
    list_filter = ["created_at"]
    search_fields = ["content", "user__username", "challenge__title"]
    readonly_fields = ["created_at"]

    def content_preview(self, obj):
        return obj.content[:80]
    content_preview.short_description = "Content"

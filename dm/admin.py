from django.contrib import admin
from .models import Conversation, DirectMessage


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ["user_a", "user_b", "last_message_at"]
    search_fields = ["user_a__username", "user_b__username"]


@admin.register(DirectMessage)
class DirectMessageAdmin(admin.ModelAdmin):
    list_display = ["sender", "conversation", "content_preview", "created_at", "read_at"]
    list_filter = ["created_at"]
    search_fields = ["content", "sender__username"]
    readonly_fields = ["created_at"]

    def content_preview(self, obj):
        return obj.content[:80]
    content_preview.short_description = "Content"

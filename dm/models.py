from django.conf import settings
from django.db import models
from django.utils import timezone


class Conversation(models.Model):
    """A 1-on-1 conversation. Always store the lower user_id as user_a for canonical lookup."""
    user_a = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+",
    )
    user_b = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+",
    )
    last_message_at = models.DateTimeField(default=timezone.now, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["user_a", "user_b"]
        ordering = ["-last_message_at"]

    def __str__(self):
        return f"{self.user_a.username} ↔ {self.user_b.username}"

    @classmethod
    def get_or_create_for(cls, u1, u2):
        if u1.id == u2.id:
            raise ValueError("Cannot start a conversation with yourself")
        ua, ub = (u1, u2) if u1.id < u2.id else (u2, u1)
        conv, _ = cls.objects.get_or_create(user_a=ua, user_b=ub)
        return conv

    def other(self, user):
        return self.user_b if self.user_a_id == user.id else self.user_a


class DirectMessage(models.Model):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_dms"
    )
    content = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["conversation", "-created_at"]),
            models.Index(fields=["sender", "read_at"]),
        ]

    def __str__(self):
        return f"{self.sender.username}: {self.content[:50]}"

    def save(self, *args, **kwargs):
        creating = self.pk is None
        super().save(*args, **kwargs)
        if creating:
            Conversation.objects.filter(pk=self.conversation_id).update(
                last_message_at=self.created_at or timezone.now()
            )

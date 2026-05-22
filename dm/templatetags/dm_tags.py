from django import template
from django.db.models import Q

from dm.models import Conversation, DirectMessage

register = template.Library()


@register.simple_tag
def unread_dm_count(user):
    if not user.is_authenticated:
        return 0
    return DirectMessage.objects.filter(
        conversation__in=Conversation.objects.filter(Q(user_a=user) | Q(user_b=user)),
        read_at__isnull=True,
    ).exclude(sender=user).count()

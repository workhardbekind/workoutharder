from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q, Max, Count
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import Conversation, DirectMessage


def _conversations_for(user):
    """All conversations involving this user, with last message and unread count."""
    convs = Conversation.objects.filter(
        Q(user_a=user) | Q(user_b=user)
    ).select_related("user_a", "user_a__profile", "user_b", "user_b__profile").order_by("-last_message_at")
    out = []
    for c in convs:
        other = c.other(user)
        last = c.messages.order_by("-created_at").first()
        unread = c.messages.filter(read_at__isnull=True).exclude(sender=user).count()
        out.append({
            "conversation": c,
            "other": other,
            "last_message": last,
            "unread": unread,
        })
    return out


@login_required
def inbox(request):
    return render(request, "dm/inbox.html", {
        "conversations": _conversations_for(request.user),
    })


@login_required
def conversation_view(request, username):
    other = get_object_or_404(User, username=username)
    if other.id == request.user.id:
        messages.error(request, "You can't message yourself.")
        return redirect("dm:inbox")

    conv = Conversation.get_or_create_for(request.user, other)

    if request.method == "POST":
        content = (request.POST.get("content") or "").strip()
        if content:
            DirectMessage.objects.create(
                conversation=conv,
                sender=request.user,
                content=content[:2000],
            )
        return _render_messages_partial(request, conv, other)

    # Mark anything sent by `other` as read
    DirectMessage.objects.filter(
        conversation=conv, sender=other, read_at__isnull=True
    ).update(read_at=timezone.now())

    return render(request, "dm/conversation.html", {
        "conversation": conv,
        "other": other,
        "dm_messages": list(conv.messages.order_by("created_at")[:200]),
    })


@login_required
def poll_messages(request, username):
    """HTMX poll endpoint — returns the message list partial."""
    other = get_object_or_404(User, username=username)
    if other.id == request.user.id:
        return HttpResponseForbidden()
    conv = Conversation.get_or_create_for(request.user, other)
    DirectMessage.objects.filter(
        conversation=conv, sender=other, read_at__isnull=True
    ).update(read_at=timezone.now())
    return _render_messages_partial(request, conv, other)


def _render_messages_partial(request, conv, other):
    return render(request, "dm/_messages.html", {
        "conversation": conv,
        "other": other,
        "dm_messages": list(conv.messages.order_by("created_at")[:200]),
    })


@login_required
def unread_count_api(request):
    n = DirectMessage.objects.filter(
        conversation__in=Conversation.objects.filter(Q(user_a=request.user) | Q(user_b=request.user)),
        read_at__isnull=True,
    ).exclude(sender=request.user).count()
    return JsonResponse({"unread": n})

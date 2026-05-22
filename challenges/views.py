from collections import defaultdict
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import Challenge, ChallengeMessage, ChallengeParticipant


def _build_personal_chart(user):
    """Weekly distance for the last 8 weeks, with family average for comparison."""
    from activities.models import Activity
    from families.models import FamilyMembership

    profile = getattr(user, "profile", None)
    imperial = profile is not None and profile.unit_system == "imperial"
    factor = 0.621371 if imperial else 1.0
    unit = "mi" if imperial else "km"

    today = timezone.now().astimezone().date()
    weeks_back = 8
    # Compute weeks starting Monday
    start_of_this_week = today - timedelta(days=today.weekday())
    week_starts = [start_of_this_week - timedelta(weeks=i) for i in range(weeks_back - 1, -1, -1)]
    week_labels = [w.strftime("%b ") + str(w.day) for w in week_starts]

    family_member_ids = set(
        FamilyMembership.objects.filter(
            family__memberships__user=user
        ).exclude(user=user).values_list("user_id", flat=True)
    )

    earliest = week_starts[0]
    my_acts = Activity.objects.filter(user=user, started_at__date__gte=earliest)
    family_acts = Activity.objects.filter(user_id__in=family_member_ids, started_at__date__gte=earliest)

    my_weekly = [0.0] * weeks_back
    fam_weekly = [0.0] * weeks_back

    for act in my_acts:
        d = act.started_at.astimezone().date()
        wk = d - timedelta(days=d.weekday())
        if wk in week_starts:
            my_weekly[week_starts.index(wk)] += act.distance_km * factor

    fam_count = len(family_member_ids)
    if fam_count:
        for act in family_acts:
            d = act.started_at.astimezone().date()
            wk = d - timedelta(days=d.weekday())
            if wk in week_starts:
                fam_weekly[week_starts.index(wk)] += act.distance_km * factor
        fam_avg = [round(v / fam_count, 1) for v in fam_weekly]
    else:
        fam_avg = None

    has_data = any(v > 0 for v in my_weekly) or (fam_avg and any(v > 0 for v in fam_avg))

    return {
        "unit": unit,
        "labels": week_labels,
        "my_data": [round(v, 1) for v in my_weekly],
        "family_avg": fam_avg,
        "has_data": has_data,
    }


def home(request):
    if not request.user.is_authenticated:
        return render(request, "home.html")

    my_participations = ChallengeParticipant.objects.filter(
        user=request.user
    ).select_related("challenge").order_by("-challenge__start_date")

    active_challenges = [p for p in my_participations if p.challenge.status == "active"]
    upcoming_challenges = [p for p in my_participations if p.challenge.status == "upcoming"]
    past_challenges = [p for p in my_participations if p.challenge.status == "completed"][:5]

    public_challenges = Challenge.objects.filter(
        is_public=True, end_date__gte=timezone.now().date()
    ).exclude(
        participants__user=request.user
    ).order_by("-start_date")[:5]

    from families.models import FamilyMembership
    family_memberships = FamilyMembership.objects.filter(
        user=request.user
    ).select_related("family")

    profile = getattr(request.user, "profile", None)
    personal_chart = _build_personal_chart(request.user)

    # Surface trophies earned in the last 24h as a celebratory banner
    from datetime import timedelta
    from trophies.models import TrophyAward
    recent_awards = list(
        TrophyAward.objects.filter(
            user=request.user,
            earned_at__gte=timezone.now() - timedelta(hours=24),
        )
    )
    recent_trophies = [a.definition for a in recent_awards if a.definition]

    return render(request, "dashboard.html", {
        "active_challenges": active_challenges,
        "upcoming_challenges": upcoming_challenges,
        "past_challenges": past_challenges,
        "public_challenges": public_challenges,
        "family_memberships": family_memberships,
        "profile": profile,
        "personal_chart": personal_chart,
        "recent_trophies": recent_trophies,
    })


@login_required
def challenge_list(request):
    my_participations = ChallengeParticipant.objects.filter(
        user=request.user
    ).select_related("challenge").order_by("-challenge__start_date")

    public_challenges = Challenge.objects.filter(
        is_public=True, end_date__gte=timezone.now().date()
    ).exclude(
        participants__user=request.user
    ).order_by("-start_date")[:20]

    return render(request, "challenges/list.html", {
        "participations": my_participations,
        "public_challenges": public_challenges,
    })


@login_required
def challenge_detail(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    leaderboard = challenge.get_leaderboard()
    is_participant = challenge.participants.filter(user=request.user).exists()

    user_participation = None
    if is_participant:
        user_participation = challenge.participants.get(user=request.user)

    from activities.models import Activity
    recent_activities = Activity.objects.filter(
        user__in=challenge.participants.values_list("user", flat=True),
        started_at__date__gte=challenge.start_date,
        started_at__date__lte=challenge.end_date,
    ).select_related("user")
    if challenge.activity_type != "all":
        recent_activities = recent_activities.filter(activity_type=challenge.activity_type)
    recent_activities = recent_activities[:20]

    chat_messages = challenge.messages.select_related("user", "user__profile").order_by("-created_at")[:100]
    chat_messages = list(reversed(list(chat_messages)))

    return render(request, "challenges/detail.html", {
        "challenge": challenge,
        "leaderboard": leaderboard,
        "is_participant": is_participant,
        "user_participation": user_participation,
        "recent_activities": recent_activities,
        "chat_messages": chat_messages,
    })


@login_required
def challenge_post_message(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    if not challenge.participants.filter(user=request.user).exists():
        return render(request, "challenges/_chat.html", {
            "challenge": challenge,
            "chat_messages": [],
            "chat_error": "Join the challenge to post.",
        }, status=403)

    content = (request.POST.get("content") or "").strip()
    if content:
        ChallengeMessage.objects.create(
            challenge=challenge,
            user=request.user,
            content=content[:2000],
        )

    chat_messages = challenge.messages.select_related("user", "user__profile").order_by("-created_at")[:100]
    chat_messages = list(reversed(list(chat_messages)))
    return render(request, "challenges/_chat.html", {
        "challenge": challenge,
        "chat_messages": chat_messages,
    })


@login_required
def challenge_chat_poll(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    chat_messages = challenge.messages.select_related("user", "user__profile").order_by("-created_at")[:100]
    chat_messages = list(reversed(list(chat_messages)))
    return render(request, "challenges/_chat.html", {
        "challenge": challenge,
        "chat_messages": chat_messages,
    })


@login_required
def challenge_create(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        metric = request.POST.get("metric", "distance")
        activity_type = request.POST.get("activity_type", "all")
        goal_value = request.POST.get("goal_value", "").strip()
        start_date = request.POST.get("start_date", "")
        end_date = request.POST.get("end_date", "")
        is_public = request.POST.get("is_public") == "on"

        if not title or not start_date or not end_date:
            messages.error(request, "Please fill in all required fields.")
            return render(request, "challenges/create.html")

        try:
            start = date.fromisoformat(start_date)
            end = date.fromisoformat(end_date)
        except ValueError:
            messages.error(request, "Invalid date format.")
            return render(request, "challenges/create.html")

        if end <= start:
            messages.error(request, "End date must be after start date.")
            return render(request, "challenges/create.html")

        goal = float(goal_value) if goal_value else None
        if goal is not None:
            profile = getattr(request.user, "profile", None)
            if profile and profile.unit_system == "imperial":
                if metric == "distance":
                    goal = goal / 0.621371
                elif metric == "elevation":
                    goal = goal / 3.28084

        challenge = Challenge.objects.create(
            title=title,
            description=description,
            created_by=request.user,
            metric=metric,
            activity_type=activity_type,
            goal_value=goal,
            start_date=start,
            end_date=end,
            is_public=is_public,
        )
        ChallengeParticipant.objects.create(challenge=challenge, user=request.user)

        from families.models import FamilyMembership
        family_ids = FamilyMembership.objects.filter(
            user=request.user
        ).values_list("family_id", flat=True)
        family_member_ids = set(
            FamilyMembership.objects.filter(family_id__in=family_ids)
            .exclude(user=request.user)
            .values_list("user_id", flat=True)
        )
        new_participants = 0
        for uid in family_member_ids:
            _, created = ChallengeParticipant.objects.get_or_create(
                challenge=challenge, user_id=uid
            )
            if created:
                new_participants += 1

        challenge.recalculate_leaderboard()

        msg = f"Challenge '{challenge.title}' created!"
        if new_participants:
            msg += f" Added {new_participants} family member{'s' if new_participants != 1 else ''} automatically."
        messages.success(request, msg)
        return redirect("challenges:detail", pk=challenge.pk)

    today = timezone.now().date()
    return render(request, "challenges/create.html", {
        "today": today.isoformat(),
        "default_end": (today + timedelta(days=30)).isoformat(),
    })


@login_required
def challenge_edit(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    if challenge.created_by_id != request.user.id and not request.user.is_staff:
        messages.error(request, "Only the challenge creator can edit this challenge.")
        return redirect("challenges:detail", pk=challenge.pk)

    profile = getattr(request.user, "profile", None)
    imperial = profile is not None and profile.unit_system == "imperial"

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        metric = request.POST.get("metric", challenge.metric)
        activity_type = request.POST.get("activity_type", challenge.activity_type)
        goal_value_raw = request.POST.get("goal_value", "").strip()
        start_date = request.POST.get("start_date", "")
        end_date = request.POST.get("end_date", "")
        is_public = request.POST.get("is_public") == "on"

        if not title:
            messages.error(request, "Title is required.")
            return redirect("challenges:edit", pk=challenge.pk)

        try:
            start = date.fromisoformat(start_date) if start_date else challenge.start_date
            end = date.fromisoformat(end_date) if end_date else challenge.end_date
        except ValueError:
            messages.error(request, "Invalid date.")
            return redirect("challenges:edit", pk=challenge.pk)

        if end < start:
            messages.error(request, "End date must be on or after the start date.")
            return redirect("challenges:edit", pk=challenge.pk)

        goal = float(goal_value_raw) if goal_value_raw else None
        if goal is not None and imperial:
            if metric == "distance":
                goal = goal / 0.621371
            elif metric == "elevation":
                goal = goal / 3.28084

        prev_metric = challenge.metric
        prev_activity = challenge.activity_type
        prev_start = challenge.start_date
        prev_end = challenge.end_date

        challenge.title = title
        challenge.description = description
        challenge.metric = metric
        challenge.activity_type = activity_type
        challenge.goal_value = goal
        challenge.start_date = start
        challenge.end_date = end
        challenge.is_public = is_public
        challenge.save()
        challenge.recalculate_leaderboard()

        changes = []
        if metric != prev_metric:
            changes.append("metric")
        if activity_type != prev_activity:
            changes.append("activity type")
        if start != prev_start:
            changes.append("start date")
        if end != prev_end:
            changes.append("end date")

        if changes:
            messages.success(
                request,
                f"Challenge updated and leaderboard recalculated ({', '.join(changes)} changed)."
            )
        else:
            messages.success(request, "Challenge updated.")
        return redirect("challenges:detail", pk=challenge.pk)

    # Pre-fill goal in viewer's units
    displayed_goal = ""
    if challenge.goal_value is not None:
        g = challenge.goal_value
        if imperial:
            if challenge.metric == "distance":
                g = g * 0.621371
            elif challenge.metric == "elevation":
                g = g * 3.28084
        displayed_goal = f"{g:g}"

    return render(request, "challenges/edit.html", {
        "challenge": challenge,
        "displayed_goal": displayed_goal,
    })


@login_required
def challenge_join(request):
    if request.method == "POST":
        code = request.POST.get("invite_code", "").strip()
        if not code:
            messages.error(request, "Please enter an invite code.")
            return render(request, "challenges/join.html")

        try:
            challenge = Challenge.objects.get(invite_code=code)
        except Challenge.DoesNotExist:
            messages.error(request, "Invalid invite code.")
            return render(request, "challenges/join.html")

        if ChallengeParticipant.objects.filter(challenge=challenge, user=request.user).exists():
            messages.info(request, f"You're already in '{challenge.title}'.")
            return redirect("challenges:detail", pk=challenge.pk)

        ChallengeParticipant.objects.create(challenge=challenge, user=request.user)
        challenge.recalculate_leaderboard()
        messages.success(request, f"You joined '{challenge.title}'!")
        return redirect("challenges:detail", pk=challenge.pk)

    return render(request, "challenges/join.html")


@login_required
def challenge_join_direct(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    if not challenge.is_public:
        messages.error(request, "This challenge requires an invite code.")
        return redirect("challenges:list")

    if ChallengeParticipant.objects.filter(challenge=challenge, user=request.user).exists():
        messages.info(request, f"You're already in '{challenge.title}'.")
    else:
        ChallengeParticipant.objects.create(challenge=challenge, user=request.user)
        challenge.recalculate_leaderboard()
        messages.success(request, f"You joined '{challenge.title}'!")

    return redirect("challenges:detail", pk=challenge.pk)


@login_required
def challenge_leave(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    if request.method == "POST":
        ChallengeParticipant.objects.filter(challenge=challenge, user=request.user).delete()
        messages.success(request, f"You left '{challenge.title}'.")
    return redirect("challenges:list")


@login_required
def challenge_refresh(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    if request.method == "POST":
        challenge.recalculate_leaderboard()
        messages.success(request, "Leaderboard updated.")
    return redirect("challenges:detail", pk=challenge.pk)

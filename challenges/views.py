from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import Challenge, ChallengeParticipant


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

    return render(request, "dashboard.html", {
        "active_challenges": active_challenges,
        "upcoming_challenges": upcoming_challenges,
        "past_challenges": past_challenges,
        "public_challenges": public_challenges,
        "family_memberships": family_memberships,
        "profile": profile,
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

    return render(request, "challenges/detail.html", {
        "challenge": challenge,
        "leaderboard": leaderboard,
        "is_participant": is_participant,
        "user_participation": user_participation,
        "recent_activities": recent_activities,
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

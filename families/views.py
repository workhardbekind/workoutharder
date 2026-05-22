from collections import defaultdict
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import UserProfile
from activities.models import Activity
from challenges.models import Challenge, ChallengeParticipant

from .models import Family, FamilyMembership


CHART_COLORS = [
    "#9333ea",  # brand purple
    "#ec4899",  # pink
    "#f59e0b",  # amber
    "#10b981",  # emerald
    "#3b82f6",  # blue
    "#ef4444",  # red
    "#14b8a6",  # teal
    "#8b5cf6",  # violet
    "#f97316",  # orange
    "#06b6d4",  # cyan
]

ACTIVITY_COLORS = {
    # Cardio
    "Run": "#9333ea",
    "Ride": "#ec4899",
    "Swim": "#3b82f6",
    "Walk": "#10b981",
    "Hike": "#14b8a6",
    "Rowing": "#f97316",
    "Elliptical": "#a855f7",
    "StairStepper": "#d946ef",
    # Strength / Studio
    "WeightTraining": "#f59e0b",
    "CrossFit": "#ef4444",
    "Yoga": "#8b5cf6",
    "Pilates": "#a78bfa",
    "HIIT": "#dc2626",
    "Workout": "#06b6d4",
    "Gymnastics": "#84cc16",
    # Snow
    "AlpineSki": "#0ea5e9",
    "BackcountrySki": "#0284c7",
    "NordicSki": "#0369a1",
    "Snowboard": "#6366f1",
    "Snowshoe": "#475569",
    "IceSkate": "#7dd3fc",
    # Water
    "Kayaking": "#0891b2",
    "Canoeing": "#06b6d4",
    "StandUpPaddling": "#22d3ee",
    "Surfing": "#0e7490",
    "Sail": "#155e75",
    "Kitesurf": "#67e8f9",
    "Windsurf": "#22d3ee",
    # Wheels
    "Skateboard": "#fbbf24",
    "InlineSkate": "#f97316",
    "Handcycle": "#a3e635",
    "Wheelchair": "#65a30d",
    # Climbing
    "RockClimbing": "#854d0e",
    # Court / Field
    "Soccer": "#16a34a",
    "Tennis": "#84cc16",
    "Pickleball": "#bef264",
    "Squash": "#fde047",
    "TableTennis": "#facc15",
    "Badminton": "#eab308",
    "Golf": "#15803d",
    # Fallback
    "Other": "#78716c",
}


def _build_chart_data(family, viewer, days=30):
    now = timezone.now().astimezone()
    start_date = (now - timedelta(days=days - 1)).date()
    today = now.date()

    memberships = family.memberships.select_related("user", "user__profile")
    members = [(m.user, m.user.profile) for m in memberships]

    viewer_profile = getattr(viewer, "profile", None)
    imperial = viewer_profile is not None and viewer_profile.unit_system == "imperial"
    factor = 0.621371 if imperial else 1.0
    unit = "mi" if imperial else "km"

    member_user_ids = [u.id for u, _ in members]
    activities = list(Activity.objects.filter(
        user_id__in=member_user_ids,
        started_at__date__gte=start_date,
        started_at__date__lte=today,
    ).only("user_id", "distance_km", "activity_type", "started_at"))

    date_labels = []
    cursor = start_date
    while cursor <= today:
        date_labels.append(cursor)
        cursor += timedelta(days=1)
    date_index = {d: i for i, d in enumerate(date_labels)}

    progress_datasets = []
    share_data = []
    share_labels = []
    share_colors = []
    activity_types_in_use = set()
    per_member_per_type = defaultdict(lambda: defaultdict(float))

    for idx, (user, profile) in enumerate(members):
        color = CHART_COLORS[idx % len(CHART_COLORS)]
        daily = [0.0] * len(date_labels)
        total = 0.0
        for act in activities:
            if act.user_id != user.id:
                continue
            d = act.started_at.astimezone().date()
            if d in date_index:
                daily[date_index[d]] += act.distance_km * factor
            total += act.distance_km * factor
            per_member_per_type[profile.name][act.activity_type] += act.distance_km * factor
            activity_types_in_use.add(act.activity_type)

        progress_datasets.append({
            "label": profile.name,
            "data": [round(v, 2) for v in daily],
            "borderColor": color,
            "backgroundColor": color + "33",
            "tension": 0.3,
            "fill": False,
            "pointRadius": 2,
            "pointHoverRadius": 5,
        })

        if total > 0:
            share_labels.append(profile.name)
            share_data.append(round(total, 1))
            share_colors.append(color)

    mix_labels = [p.name for _, p in members]
    mix_datasets = []
    sorted_types = sorted(activity_types_in_use, key=lambda t: -sum(
        per_member_per_type[name].get(t, 0) for name in mix_labels
    ))
    for activity_type in sorted_types:
        from activities.models import ACTIVITY_TYPES
        display_map = dict(ACTIVITY_TYPES)
        mix_datasets.append({
            "label": display_map.get(activity_type, activity_type),
            "data": [round(per_member_per_type[name].get(activity_type, 0), 1) for name in mix_labels],
            "backgroundColor": ACTIVITY_COLORS.get(activity_type, "#78716c"),
            "borderWidth": 0,
        })

    return {
        "unit": unit,
        "days": days,
        "progress": {
            "labels": [f"{d.strftime('%b')} {d.day}" for d in date_labels],
            "datasets": progress_datasets,
        },
        "share": {
            "labels": share_labels,
            "datasets": [{
                "data": share_data,
                "backgroundColor": share_colors,
                "borderWidth": 0,
            }],
        },
        "mix": {
            "labels": mix_labels,
            "datasets": mix_datasets,
        },
        "has_data": any(d > 0 for d in share_data) or any(mix_datasets),
    }




@login_required
def family_list(request):
    memberships = FamilyMembership.objects.filter(user=request.user).select_related("family")
    families = [m.family for m in memberships]
    return render(request, "families/list.html", {"families": families})


@login_required
def family_detail(request, pk):
    family = get_object_or_404(Family, pk=pk)
    if not FamilyMembership.objects.filter(family=family, user=request.user).exists():
        messages.error(request, "You are not a member of this group.")
        return redirect("families:list")

    memberships = family.memberships.select_related("user", "user__profile").order_by("joined_at")
    leaderboard = family.get_leaderboard()
    recent_activities = family.get_recent_activities(limit=15)
    user_membership = FamilyMembership.objects.get(family=family, user=request.user)

    member_ids = family.memberships.values_list("user", flat=True)
    family_challenges = Challenge.objects.filter(
        participants__user__in=member_ids
    ).distinct().order_by("-start_date")[:10]

    chart_data = _build_chart_data(family, request.user, days=30)

    return render(request, "families/detail.html", {
        "family": family,
        "memberships": memberships,
        "leaderboard": leaderboard,
        "recent_activities": recent_activities,
        "family_challenges": family_challenges,
        "user_membership": user_membership,
        "chart_data": chart_data,
    })


@login_required
def family_create(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        description = request.POST.get("description", "").strip()
        if not name:
            messages.error(request, "Please enter a group name.")
            return render(request, "families/create.html")

        family = Family.objects.create(name=name, description=description, created_by=request.user)
        FamilyMembership.objects.create(family=family, user=request.user, role="admin")
        messages.success(request, f"'{family.name}' created! Share the invite code with your family.")
        return redirect("families:detail", pk=family.pk)

    return render(request, "families/create.html")


def family_invite_join(request, code):
    try:
        family = Family.objects.get(invite_code=code)
    except Family.DoesNotExist:
        messages.error(request, "This invite link is invalid or expired.")
        if request.user.is_authenticated:
            return redirect("families:list")
        return redirect("accounts:login")

    if not request.user.is_authenticated:
        request.session["pending_family_invite"] = code
        messages.info(request, f"Sign in to join '{family.name}'.")
        return redirect("accounts:login")

    if FamilyMembership.objects.filter(family=family, user=request.user).exists():
        messages.info(request, f"You're already a member of '{family.name}'.")
        return redirect("families:detail", pk=family.pk)

    FamilyMembership.objects.create(family=family, user=request.user)
    messages.success(request, f"Welcome to '{family.name}'!")
    return redirect("families:detail", pk=family.pk)


@login_required
def family_join(request):
    if request.method == "POST":
        code = request.POST.get("invite_code", "").strip()
        if not code:
            messages.error(request, "Please enter an invite code.")
            return render(request, "families/join.html")

        try:
            family = Family.objects.get(invite_code=code)
        except Family.DoesNotExist:
            messages.error(request, "Invalid invite code.")
            return render(request, "families/join.html")

        if FamilyMembership.objects.filter(family=family, user=request.user).exists():
            messages.info(request, f"You're already a member of '{family.name}'.")
            return redirect("families:detail", pk=family.pk)

        FamilyMembership.objects.create(family=family, user=request.user)
        messages.success(request, f"Welcome to '{family.name}'!")
        return redirect("families:detail", pk=family.pk)

    return render(request, "families/join.html")


@login_required
def family_leave(request, pk):
    family = get_object_or_404(Family, pk=pk)
    membership = FamilyMembership.objects.filter(family=family, user=request.user).first()
    if not membership:
        return redirect("families:list")

    if request.method == "POST":
        if membership.role == "admin" and family.memberships.filter(role="admin").count() <= 1:
            if family.member_count > 1:
                messages.error(request, "You must promote another member to admin before leaving.")
                return redirect("families:detail", pk=family.pk)
            else:
                family.delete()
                messages.success(request, f"'{family.name}' has been deleted.")
                return redirect("families:list")

        membership.delete()
        messages.success(request, f"You left '{family.name}'.")
        return redirect("families:list")

    return redirect("families:detail", pk=family.pk)


@login_required
def family_settings(request, pk):
    family = get_object_or_404(Family, pk=pk)
    membership = get_object_or_404(FamilyMembership, family=family, user=request.user, role="admin")

    if request.method == "POST":
        family.name = request.POST.get("name", family.name).strip()
        family.description = request.POST.get("description", "").strip()
        family.save(update_fields=["name", "description"])
        messages.success(request, "Group settings updated.")
        return redirect("families:detail", pk=family.pk)

    return render(request, "families/settings.html", {"family": family})


@login_required
def family_remove_member(request, pk, user_id):
    family = get_object_or_404(Family, pk=pk)
    admin_membership = get_object_or_404(FamilyMembership, family=family, user=request.user, role="admin")

    if request.method == "POST" and user_id != request.user.id:
        FamilyMembership.objects.filter(family=family, user_id=user_id).delete()
        messages.success(request, "Member removed.")

    return redirect("families:detail", pk=family.pk)

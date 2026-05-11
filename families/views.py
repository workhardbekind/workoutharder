from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import UserProfile
from activities.models import Activity
from challenges.models import Challenge, ChallengeParticipant

from .models import Family, FamilyMembership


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

    return render(request, "families/detail.html", {
        "family": family,
        "memberships": memberships,
        "leaderboard": leaderboard,
        "recent_activities": recent_activities,
        "family_challenges": family_challenges,
        "user_membership": user_membership,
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

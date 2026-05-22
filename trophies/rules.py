"""Check trophy rules against a user and create awards for any newly-met conditions."""
from django.db.models import Max

from .definitions import TROPHIES
from .models import TrophyAward


def _check_rule(user, profile, rule):
    """Return (matched: bool, context: dict)."""
    kind = rule["kind"]

    if kind == "total_points":
        return (profile.total_points >= rule["threshold"], {"value": profile.total_points})

    if kind == "total_distance_km":
        return (profile.total_distance_km >= rule["threshold"], {"value": profile.total_distance_km})

    if kind == "total_activities":
        return (profile.total_activities >= rule["threshold"], {"value": profile.total_activities})

    if kind == "total_duration_hours":
        hours = profile.total_duration_seconds / 3600
        return (hours >= rule["threshold"], {"value": round(hours, 1)})

    if kind == "total_elevation_m":
        return (profile.total_elevation_m >= rule["threshold"], {"value": profile.total_elevation_m})

    if kind == "longest_streak_days":
        return (profile.longest_streak_days >= rule["threshold"], {"value": profile.longest_streak_days})

    if kind == "distinct_activity_types":
        from activities.models import Activity
        n = Activity.objects.filter(user=user).values("activity_type").distinct().count()
        return (n >= rule["threshold"], {"value": n})

    if kind == "single_activity":
        from activities.models import Activity
        qs = Activity.objects.filter(user=user)
        if "activity_type" in rule:
            qs = qs.filter(activity_type=rule["activity_type"])
        if "distance_km_min" in rule:
            qs = qs.filter(distance_km__gte=rule["distance_km_min"])
        if "elevation_m_min" in rule:
            qs = qs.filter(elevation_m__gte=rule["elevation_m_min"])
        best = qs.first()
        if best:
            return (True, {"activity_id": best.id, "name": best.name})
        return (False, {})

    if kind == "first_challenge":
        from challenges.models import ChallengeParticipant
        cp = ChallengeParticipant.objects.filter(user=user).first()
        return (cp is not None, {"challenge_id": cp.challenge_id} if cp else {})

    if kind == "first_family":
        from families.models import FamilyMembership
        m = FamilyMembership.objects.filter(user=user).first()
        return (m is not None, {"family_id": m.family_id} if m else {})

    if kind == "challenge_win":
        from challenges.models import ChallengeParticipant
        from django.utils import timezone
        today = timezone.now().date()
        won = ChallengeParticipant.objects.filter(
            user=user,
            challenge__end_date__lt=today,
            current_value__gt=0,
        )
        for cp in won:
            if cp.rank == 1:
                return (True, {"challenge_id": cp.challenge_id})
        return (False, {})

    if kind == "challenge_top_n":
        from challenges.models import ChallengeParticipant
        from django.utils import timezone
        today = timezone.now().date()
        n = rule.get("n", 3)
        for cp in ChallengeParticipant.objects.filter(
            user=user, challenge__end_date__lt=today, current_value__gt=0
        ):
            if cp.rank <= n:
                return (True, {"challenge_id": cp.challenge_id, "rank": cp.rank})
        return (False, {})

    return (False, {})


def check_and_award(user):
    """Check all trophy definitions for this user. Returns list of newly awarded definitions."""
    profile = getattr(user, "profile", None)
    if profile is None:
        return []

    already_earned = set(TrophyAward.objects.filter(user=user).values_list("trophy_key", flat=True))
    newly_awarded = []

    for trophy in TROPHIES:
        if trophy["key"] in already_earned:
            continue
        matched, context = _check_rule(user, profile, trophy["rule"])
        if matched:
            TrophyAward.objects.create(
                user=user,
                trophy_key=trophy["key"],
                context=context,
            )
            newly_awarded.append(trophy)

    return newly_awarded

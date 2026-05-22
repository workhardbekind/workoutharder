import requests
from datetime import datetime, timedelta
from django.utils import timezone

from .models import Activity


# Full mapping of Strava sport_type → our canonical activity_type.
# Strava reference: https://developers.strava.com/docs/reference/#api-models-SportType
STRAVA_TYPE_MAP = {
    # Running family
    "Run": "Run",
    "TrailRun": "Run",
    "VirtualRun": "Run",
    # Cycling family (all variants roll up to Ride)
    "Ride": "Ride",
    "MountainBikeRide": "Ride",
    "GravelRide": "Ride",
    "EBikeRide": "Ride",
    "EMountainBikeRide": "Ride",
    "Velomobile": "Ride",
    "VirtualRide": "Ride",
    # Walking / Hiking
    "Walk": "Walk",
    "Hike": "Hike",
    # Swimming
    "Swim": "Swim",
    # Indoor / Gym
    "WeightTraining": "WeightTraining",
    "Workout": "Workout",
    "Crossfit": "CrossFit",
    "CrossFit": "CrossFit",
    "Rowing": "Rowing",
    "VirtualRow": "Rowing",
    "Elliptical": "Elliptical",
    "StairStepper": "StairStepper",
    "Yoga": "Yoga",
    "Pilates": "Pilates",
    "HighIntensityIntervalTraining": "HIIT",
    "HIIT": "HIIT",
    "Cardio": "Workout",
    "Gymnastics": "Gymnastics",
    # Snow
    "AlpineSki": "AlpineSki",
    "BackcountrySki": "BackcountrySki",
    "NordicSki": "NordicSki",
    "RollerSki": "NordicSki",
    "Snowboard": "Snowboard",
    "Snowshoe": "Snowshoe",
    "IceSkate": "IceSkate",
    # Water
    "Kayaking": "Kayaking",
    "Canoeing": "Canoeing",
    "StandUpPaddling": "StandUpPaddling",
    "Surfing": "Surfing",
    "Sail": "Sail",
    "Kitesurf": "Kitesurf",
    "Windsurf": "Windsurf",
    # Wheels
    "Skateboard": "Skateboard",
    "InlineSkate": "InlineSkate",
    "Handcycle": "Handcycle",
    "Wheelchair": "Wheelchair",
    # Climbing
    "RockClimbing": "RockClimbing",
    # Court / Field
    "Soccer": "Soccer",
    "Tennis": "Tennis",
    "Pickleball": "Pickleball",
    "Squash": "Squash",
    "Racquetball": "Squash",
    "TableTennis": "TableTennis",
    "Badminton": "Badminton",
    "Golf": "Golf",
}


def _classify(act):
    """Strava prefers `sport_type` (granular) over the legacy `type`."""
    raw = act.get("sport_type") or act.get("type", "")
    return STRAVA_TYPE_MAP.get(raw, "Other")


def _build_fields(act):
    started = datetime.fromisoformat(act["start_date"].replace("Z", "+00:00"))
    return {
        "name": act.get("name", "Activity"),
        "activity_type": _classify(act),
        "distance_km": round(act.get("distance", 0) / 1000, 2),
        "duration_seconds": act.get("moving_time", 0),
        "elevation_m": round(act.get("total_elevation_gain", 0), 1),
        "calories": act.get("calories", 0),
        "average_heartrate": act.get("average_heartrate"),
        "max_heartrate": act.get("max_heartrate"),
        "started_at": started,
        "polyline": act.get("map", {}).get("summary_polyline", ""),
        "is_manual": act.get("manual", False),
    }


def sync_recent_activities(user, days=30, force_update=False, prune_stale=False):
    """Fetch Strava activities for the last `days` days.

    force_update=True will update activity_type/name/etc on existing local records
    instead of skipping them — useful after expanding the sport_type mapping.

    prune_stale=True will, after syncing, delete any local Strava-sourced activities
    whose strava_id wasn't returned by Strava in this sync. Useful when an activity
    was deleted in Strava (e.g. Slopes app re-pushed and Strava issued a new ID,
    leaving the old one orphaned). Only safe when `days` covers all your history.
    """
    profile = user.profile
    token = profile.refresh_strava_token()
    if not token:
        return {"synced": 0, "pruned": 0}

    after = int((timezone.now() - timedelta(days=days)).timestamp())
    page = 1
    synced = 0
    seen_ids = set()

    while True:
        resp = requests.get(
            "https://www.strava.com/api/v3/athlete/activities",
            headers={"Authorization": f"Bearer {token}"},
            params={"after": after, "page": page, "per_page": 100},
            timeout=30,
        )
        if resp.status_code != 200:
            break

        activities = resp.json()
        if not activities:
            break

        for act in activities:
            strava_id = act["id"]
            seen_ids.add(strava_id)
            fields = _build_fields(act)
            existing = Activity.objects.filter(strava_id=strava_id).first()
            if existing:
                if not force_update:
                    continue
                for k, v in fields.items():
                    setattr(existing, k, v)
                existing.source = "strava"
                existing.external_id = str(strava_id)
                existing.save()
            else:
                Activity.objects.create(
                    user=user,
                    strava_id=strava_id,
                    source="strava",
                    external_id=str(strava_id),
                    **fields,
                )
            synced += 1

        page += 1

    pruned = 0
    if prune_stale and seen_ids:
        # Anything from Strava that we have locally but didn't see in this sync.
        # Restrict to activities whose start_date falls within our sync window
        # to avoid deleting older records we didn't request.
        window_start = timezone.now() - timedelta(days=days)
        stale = Activity.objects.filter(
            user=user,
            source="strava",
            started_at__gte=window_start,
        ).exclude(strava_id__in=seen_ids)
        pruned = stale.count()
        stale.delete()

    profile.recalculate_stats()
    return {"synced": synced, "pruned": pruned}


def sync_single_activity(user, strava_activity_id):
    profile = user.profile
    token = profile.refresh_strava_token()
    if not token:
        return None

    resp = requests.get(
        f"https://www.strava.com/api/v3/activities/{strava_activity_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    if resp.status_code != 200:
        return None

    act = resp.json()
    fields = _build_fields(act)

    existing = Activity.objects.filter(strava_id=strava_activity_id).first()
    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        existing.source = "strava"
        existing.external_id = str(strava_activity_id)
        existing.save()
        activity = existing
    else:
        activity = Activity.objects.create(
            user=user,
            strava_id=strava_activity_id,
            source="strava",
            external_id=str(strava_activity_id),
            **fields,
        )

    profile.recalculate_stats()
    return activity

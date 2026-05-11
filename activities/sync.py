import requests
from datetime import datetime, timedelta
from django.utils import timezone

from .models import Activity


STRAVA_TYPE_MAP = {
    "Run": "Run",
    "Ride": "Ride",
    "Swim": "Swim",
    "Walk": "Walk",
    "Hike": "Hike",
    "WeightTraining": "WeightTraining",
    "Yoga": "Yoga",
    "Workout": "Workout",
    "Crossfit": "CrossFit",
    "Rowing": "Rowing",
    "Elliptical": "Elliptical",
    "StairStepper": "StairStepper",
}


def sync_recent_activities(user, days=30):
    profile = user.profile
    token = profile.refresh_strava_token()
    if not token:
        return 0

    after = int((timezone.now() - timedelta(days=days)).timestamp())
    page = 1
    synced = 0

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
            if Activity.objects.filter(strava_id=strava_id).exists():
                continue

            activity_type = STRAVA_TYPE_MAP.get(act.get("type", ""), "Other")
            started = datetime.fromisoformat(act["start_date"].replace("Z", "+00:00"))

            Activity.objects.create(
                user=user,
                strava_id=strava_id,
                name=act.get("name", "Activity"),
                activity_type=activity_type,
                distance_km=round(act.get("distance", 0) / 1000, 2),
                duration_seconds=act.get("moving_time", 0),
                elevation_m=round(act.get("total_elevation_gain", 0), 1),
                calories=act.get("calories", 0),
                average_heartrate=act.get("average_heartrate"),
                max_heartrate=act.get("max_heartrate"),
                started_at=started,
                polyline=act.get("map", {}).get("summary_polyline", ""),
                is_manual=act.get("manual", False),
            )
            synced += 1

        page += 1

    profile.recalculate_stats()
    return synced


def sync_single_activity(user, strava_activity_id):
    profile = user.profile
    token = profile.refresh_strava_token()
    if not token:
        return None

    if Activity.objects.filter(strava_id=strava_activity_id).exists():
        return Activity.objects.get(strava_id=strava_activity_id)

    resp = requests.get(
        f"https://www.strava.com/api/v3/activities/{strava_activity_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    if resp.status_code != 200:
        return None

    act = resp.json()
    activity_type = STRAVA_TYPE_MAP.get(act.get("type", ""), "Other")
    started = datetime.fromisoformat(act["start_date"].replace("Z", "+00:00"))

    activity = Activity.objects.create(
        user=user,
        strava_id=strava_activity_id,
        name=act.get("name", "Activity"),
        activity_type=activity_type,
        distance_km=round(act.get("distance", 0) / 1000, 2),
        duration_seconds=act.get("moving_time", 0),
        elevation_m=round(act.get("total_elevation_gain", 0), 1),
        calories=act.get("calories", 0),
        average_heartrate=act.get("average_heartrate"),
        max_heartrate=act.get("max_heartrate"),
        started_at=started,
        polyline=act.get("map", {}).get("summary_polyline", ""),
        is_manual=act.get("manual", False),
    )

    profile.recalculate_stats()
    return activity

"""Lightweight JSON API for ingesting activities from HealthKit, Health Connect, or any client.

POST /api/v1/activities/
Authorization: Bearer <whk_...>
Content-Type: application/json

{
  "external_id": "hk-UUID-or-hash",      # required for dedup
  "source": "healthkit",                  # healthkit | health_connect | api (optional, default: api)
  "name": "Morning Run",
  "activity_type": "Run",                 # or HK / GHC type (auto-mapped)
  "distance_km": 5.2,                     # or distance_m / distance_mi (auto-converted)
  "duration_seconds": 1800,
  "elevation_m": 45,
  "calories": 320,
  "avg_heart_rate": 145,
  "started_at": "2026-05-11T07:30:00Z"
}
"""
import json
from datetime import datetime

from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from accounts.models import UserProfile
from .models import Activity


# HealthKit workout type → our standardized activity_type
HEALTHKIT_MAP = {
    "HKWorkoutActivityTypeRunning": "Run",
    "HKWorkoutActivityTypeWalking": "Walk",
    "HKWorkoutActivityTypeCycling": "Ride",
    "HKWorkoutActivityTypeSwimming": "Swim",
    "HKWorkoutActivityTypeHiking": "Hike",
    "HKWorkoutActivityTypeYoga": "Yoga",
    "HKWorkoutActivityTypePilates": "Pilates",
    "HKWorkoutActivityTypeFunctionalStrengthTraining": "WeightTraining",
    "HKWorkoutActivityTypeTraditionalStrengthTraining": "WeightTraining",
    "HKWorkoutActivityTypeCrossTraining": "CrossFit",
    "HKWorkoutActivityTypeRowing": "Rowing",
    "HKWorkoutActivityTypeElliptical": "Elliptical",
    "HKWorkoutActivityTypeStairClimbing": "StairStepper",
    "HKWorkoutActivityTypeStepTraining": "StairStepper",
    "HKWorkoutActivityTypeHighIntensityIntervalTraining": "HIIT",
    "HKWorkoutActivityTypeDownhillSkiing": "AlpineSki",
    "HKWorkoutActivityTypeCrossCountrySkiing": "NordicSki",
    "HKWorkoutActivityTypeSnowboarding": "Snowboard",
    "HKWorkoutActivityTypeSnowSports": "AlpineSki",
    "HKWorkoutActivityTypeSkatingSports": "IceSkate",
    "HKWorkoutActivityTypeClimbing": "RockClimbing",
    "HKWorkoutActivityTypeSurfingSports": "Surfing",
    "HKWorkoutActivityTypePaddleSports": "StandUpPaddling",
    "HKWorkoutActivityTypeSailing": "Sail",
    "HKWorkoutActivityTypeGolf": "Golf",
    "HKWorkoutActivityTypeTennis": "Tennis",
    "HKWorkoutActivityTypePickleball": "Pickleball",
    "HKWorkoutActivityTypeSquash": "Squash",
    "HKWorkoutActivityTypeTableTennis": "TableTennis",
    "HKWorkoutActivityTypeBadminton": "Badminton",
    "HKWorkoutActivityTypeSoccer": "Soccer",
    "HKWorkoutActivityTypeGymnastics": "Gymnastics",
    "HKWorkoutActivityTypeWheelchairWalkPace": "Wheelchair",
    "HKWorkoutActivityTypeWheelchairRunPace": "Wheelchair",
    "HKWorkoutActivityTypeHandCycling": "Handcycle",
    "HKWorkoutActivityTypeSkatingSports": "InlineSkate",
    # Short-name fallbacks
    "Running": "Run",
    "Walking": "Walk",
    "Cycling": "Ride",
    "Swimming": "Swim",
    "Hiking": "Hike",
    "DownhillSkiing": "AlpineSki",
    "CrossCountrySkiing": "NordicSki",
    "Snowboarding": "Snowboard",
}

# Google Health Connect exercise type → our standardized activity_type
HEALTH_CONNECT_MAP = {
    "RUNNING": "Run",
    "RUNNING_TREADMILL": "Run",
    "WALKING": "Walk",
    "BIKING": "Ride",
    "BIKING_STATIONARY": "Ride",
    "SWIMMING_POOL": "Swim",
    "SWIMMING_OPEN_WATER": "Swim",
    "HIKING": "Hike",
    "YOGA": "Yoga",
    "PILATES": "Pilates",
    "STRENGTH_TRAINING": "WeightTraining",
    "WEIGHTLIFTING": "WeightTraining",
    "CROSSFIT": "CrossFit",
    "ROWING": "Rowing",
    "ROWING_MACHINE": "Rowing",
    "ELLIPTICAL": "Elliptical",
    "STAIR_CLIMBING": "StairStepper",
    "STAIR_CLIMBING_MACHINE": "StairStepper",
    "HIGH_INTENSITY_INTERVAL_TRAINING": "HIIT",
    "BOOT_CAMP": "HIIT",
    # Snow
    "SKIING": "AlpineSki",
    "SNOWBOARDING": "Snowboard",
    "SNOWSHOEING": "Snowshoe",
    "ICE_SKATING": "IceSkate",
    # Water
    "PADDLING": "Kayaking",
    "ROCK_CLIMBING": "RockClimbing",
    "SURFING": "Surfing",
    "SAILING": "Sail",
    # Court / Field
    "GOLF": "Golf",
    "TENNIS": "Tennis",
    "PICKLEBALL": "Pickleball",
    "SQUASH": "Squash",
    "RACQUETBALL": "Squash",
    "TABLE_TENNIS": "TableTennis",
    "BADMINTON": "Badminton",
    "SOCCER": "Soccer",
    "FOOTBALL_AMERICAN": "Soccer",
    "GYMNASTICS": "Gymnastics",
    # Wheels
    "SKATING": "InlineSkate",
    "SKATEBOARDING": "Skateboard",
    "WHEELCHAIR": "Wheelchair",
}


def _normalize_activity_type(raw, source):
    if not raw:
        return "Other"
    if source == "healthkit" and raw in HEALTHKIT_MAP:
        return HEALTHKIT_MAP[raw]
    if source == "health_connect" and raw in HEALTH_CONNECT_MAP:
        return HEALTH_CONNECT_MAP[raw]
    # Try both maps as a fallback
    if raw in HEALTHKIT_MAP:
        return HEALTHKIT_MAP[raw]
    if raw in HEALTH_CONNECT_MAP:
        return HEALTH_CONNECT_MAP[raw]
    # Already in our format?
    from .models import ACTIVITY_TYPES
    valid = {t[0] for t in ACTIVITY_TYPES}
    if raw in valid:
        return raw
    return "Other"


def _normalize_distance(payload):
    if "distance_km" in payload:
        return float(payload["distance_km"] or 0)
    if "distance_m" in payload or "distance_meters" in payload:
        return float(payload.get("distance_m") or payload.get("distance_meters") or 0) / 1000
    if "distance_mi" in payload or "distance_miles" in payload:
        return float(payload.get("distance_mi") or payload.get("distance_miles") or 0) / 0.621371
    return 0


def _normalize_elevation(payload):
    if "elevation_m" in payload or "elevation_meters" in payload:
        return float(payload.get("elevation_m") or payload.get("elevation_meters") or 0)
    if "elevation_ft" in payload or "elevation_feet" in payload:
        return float(payload.get("elevation_ft") or payload.get("elevation_feet") or 0) / 3.28084
    return 0


def _normalize_duration(payload):
    if "duration_seconds" in payload:
        return int(float(payload["duration_seconds"] or 0))
    if "duration_minutes" in payload:
        return int(float(payload["duration_minutes"] or 0) * 60)
    if "duration_ms" in payload or "duration_millis" in payload:
        return int(float(payload.get("duration_ms") or payload.get("duration_millis") or 0) / 1000)
    return 0


def _authenticate(request):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:].strip()
    if not token:
        return None
    try:
        profile = UserProfile.objects.select_related("user").get(api_token=token)
    except UserProfile.DoesNotExist:
        return None
    return profile.user


@csrf_exempt
@require_http_methods(["POST"])
def ingest_activity(request):
    user = _authenticate(request)
    if not user:
        return JsonResponse({"error": "invalid_token"}, status=401)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"error": "invalid_json"}, status=400)

    external_id = str(payload.get("external_id") or "").strip()
    if not external_id:
        return JsonResponse({"error": "external_id_required"}, status=400)

    source = payload.get("source") or "api"
    if source not in ("healthkit", "health_connect", "api", "manual"):
        source = "api"

    started_at_raw = payload.get("started_at") or payload.get("start_time")
    if not started_at_raw:
        return JsonResponse({"error": "started_at_required"}, status=400)
    started_at = parse_datetime(started_at_raw)
    if not started_at:
        try:
            started_at = datetime.fromisoformat(started_at_raw.replace("Z", "+00:00"))
        except Exception:
            return JsonResponse({"error": "invalid_started_at"}, status=400)

    activity_type = _normalize_activity_type(payload.get("activity_type"), source)
    distance_km = _normalize_distance(payload)
    elevation_m = _normalize_elevation(payload)
    duration_seconds = _normalize_duration(payload)
    name = str(payload.get("name") or activity_type).strip()[:255]

    defaults = {
        "name": name,
        "activity_type": activity_type,
        "distance_km": distance_km,
        "duration_seconds": duration_seconds,
        "elevation_m": elevation_m,
        "calories": int(payload.get("calories") or 0),
        "started_at": started_at,
    }
    avg_hr = payload.get("avg_heart_rate") or payload.get("average_heartrate")
    if avg_hr:
        defaults["average_heartrate"] = float(avg_hr)
    max_hr = payload.get("max_heart_rate") or payload.get("max_heartrate")
    if max_hr:
        defaults["max_heartrate"] = float(max_hr)

    activity, created = Activity.objects.update_or_create(
        user=user,
        source=source,
        external_id=external_id,
        defaults=defaults,
    )

    # Recalculate downstream stats
    try:
        user.profile.recalculate_stats()
    except Exception:
        pass
    from challenges.models import ChallengeParticipant
    for cp in ChallengeParticipant.objects.filter(user=user, challenge__is_active=True):
        cp.challenge.recalculate_leaderboard()

    return JsonResponse({
        "id": activity.id,
        "created": created,
        "activity_type": activity.activity_type,
        "distance_km": round(activity.distance_km, 3),
        "duration_seconds": activity.duration_seconds,
    }, status=201 if created else 200)


@csrf_exempt
@require_http_methods(["GET"])
def whoami(request):
    user = _authenticate(request)
    if not user:
        return JsonResponse({"error": "invalid_token"}, status=401)
    return JsonResponse({
        "user_id": user.id,
        "username": user.username,
        "email": user.email,
        "display_name": user.profile.name,
    })

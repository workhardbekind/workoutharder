"""Cross-activity points scoring.

Formula:
    points = round(MET × duration_minutes × hr_multiplier) + elevation_bonus

MET values are from the Compendium of Physical Activities (Ainsworth et al.),
the de-facto reference for comparing energy cost across exercise types.

The heart-rate multiplier is a small adjustment (0.85 — 1.30) that boosts
high-intensity sessions and discounts very low-effort ones. It only applies
when we have an average heart rate from the device.

Elevation gain is rewarded for outdoor cardio (running, hiking, cycling, etc.)
at 0.1 points per meter of climb.
"""

# Compendium-derived METs for our canonical activity types.
# When unsure, picked the most common "moderate effort" row.
MET_VALUES = {
    # Cardio
    "Run": 9.8,           # ~10 min/mi pace
    "Ride": 7.5,          # 12-14 mph leisure/commute
    "Swim": 6.0,          # moderate freestyle
    "Walk": 3.8,          # brisk walking, ~3.5 mph
    "Hike": 5.3,          # cross country, no pack
    "Rowing": 7.0,        # moderate stationary
    "Elliptical": 5.0,
    "StairStepper": 8.8,

    # Strength / Studio
    "WeightTraining": 3.5,
    "CrossFit": 8.0,
    "Yoga": 2.5,
    "Pilates": 3.0,
    "HIIT": 8.0,
    "Workout": 5.0,       # generic — somewhere between yoga and HIIT
    "Gymnastics": 4.0,

    # Snow
    "AlpineSki": 5.3,
    "BackcountrySki": 8.0,
    "NordicSki": 7.5,
    "Snowboard": 5.3,
    "Snowshoe": 5.5,
    "IceSkate": 7.0,

    # Water
    "Kayaking": 5.0,
    "Canoeing": 3.5,
    "StandUpPaddling": 4.0,
    "Surfing": 3.0,
    "Sail": 3.0,
    "Kitesurf": 5.0,
    "Windsurf": 4.5,

    # Wheels
    "Skateboard": 5.0,
    "InlineSkate": 7.5,
    "Handcycle": 5.0,
    "Wheelchair": 4.0,

    # Climbing
    "RockClimbing": 8.0,

    # Court / Field
    "Soccer": 7.0,
    "Tennis": 7.3,        # singles
    "Pickleball": 4.5,
    "Squash": 12.0,
    "TableTennis": 4.0,
    "Badminton": 5.5,
    "Golf": 4.3,          # walking, carrying clubs

    # Fallback
    "Other": 4.0,
}

# Activity types that earn elevation bonuses (the ones where vertical gain
# is meaningful effort beyond what's already captured in duration).
ELEVATION_BONUS_TYPES = {
    "Run", "Walk", "Hike", "Ride",
    "AlpineSki", "BackcountrySki", "NordicSki", "Snowboard", "Snowshoe",
    "RockClimbing",
}

ELEVATION_POINTS_PER_METER = 0.1


def heart_rate_multiplier(avg_hr):
    """Scale 0.85 — 1.30 based on average heart rate.

    Resting (~60bpm) → 0.85 (low effort, slight penalty)
    Easy (~110bpm)   → 1.00 (baseline)
    Threshold (~155bpm) → 1.15
    All-out (~180+bpm)  → 1.30
    """
    if not avg_hr or avg_hr < 50:
        return 1.0  # no data or weird reading
    # Linear interp between 60 → 0.85 and 180 → 1.30
    if avg_hr <= 60:
        return 0.85
    if avg_hr >= 180:
        return 1.30
    return round(0.85 + (avg_hr - 60) / 120 * 0.45, 3)


def points_breakdown(activity):
    """Return the full breakdown dict — used for transparency in tooltips/UI."""
    met = MET_VALUES.get(activity.activity_type, MET_VALUES["Other"])
    minutes = (activity.duration_seconds or 0) / 60
    hr_mult = heart_rate_multiplier(activity.average_heartrate)
    base = met * minutes * hr_mult

    elev_bonus = 0
    if activity.activity_type in ELEVATION_BONUS_TYPES and activity.elevation_m:
        elev_bonus = activity.elevation_m * ELEVATION_POINTS_PER_METER

    total = max(0, round(base + elev_bonus))
    return {
        "met": met,
        "minutes": round(minutes, 1),
        "hr_multiplier": hr_mult,
        "base_points": round(base),
        "elevation_bonus": round(elev_bonus),
        "total": total,
    }


def calculate_points(activity):
    """Return the total points for an activity (the value stored in the DB)."""
    return points_breakdown(activity)["total"]

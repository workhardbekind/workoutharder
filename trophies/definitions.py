"""All earnable trophies, defined in code so we can deploy new ones via a release."""

TIERS = {
    "bronze":   {"label": "Bronze",   "color": "#d97706", "bg": "#fef3c7", "ring": "#fbbf24"},
    "silver":   {"label": "Silver",   "color": "#475569", "bg": "#f1f5f9", "ring": "#94a3b8"},
    "gold":     {"label": "Gold",     "color": "#a16207", "bg": "#fef9c3", "ring": "#facc15"},
    "platinum": {"label": "Platinum", "color": "#6d28d9", "bg": "#f5f3ff", "ring": "#a78bfa"},
    "diamond":  {"label": "Diamond",  "color": "#0e7490", "bg": "#cffafe", "ring": "#22d3ee"},
}

CATEGORY_LABELS = {
    "points":    "Points",
    "distance":  "Distance",
    "duration":  "Time",
    "elevation": "Elevation",
    "count":     "Volume",
    "streak":    "Consistency",
    "diversity": "Variety",
    "social":    "Social",
    "feat":      "Single-Activity Feats",
    "first":     "Firsts",
}

# Each trophy:
#   key           — unique identifier, used to record awards
#   name          — short title shown in UI
#   description   — what you did to earn it
#   icon          — Lucide-style SVG identifier (see icon_for_trophy in template tag)
#   category      — bucket for grouping
#   tier          — bronze/silver/gold/platinum/diamond
#   rule          — kwargs the matcher uses; "kind" is required
TROPHIES = [
    # ─── POINTS ─────────────────────────────────────────
    {"key": "points_1k",   "name": "Getting Started",  "description": "Earn 1,000 lifetime points.",   "icon": "spark",  "category": "points", "tier": "bronze",   "rule": {"kind": "total_points", "threshold": 1000}},
    {"key": "points_10k",  "name": "Ten Grand",        "description": "Earn 10,000 lifetime points.",  "icon": "spark",  "category": "points", "tier": "silver",   "rule": {"kind": "total_points", "threshold": 10000}},
    {"key": "points_50k",  "name": "Half Century",     "description": "Earn 50,000 lifetime points.",  "icon": "spark",  "category": "points", "tier": "gold",     "rule": {"kind": "total_points", "threshold": 50000}},
    {"key": "points_100k", "name": "Six Figures",      "description": "Earn 100,000 lifetime points.", "icon": "spark",  "category": "points", "tier": "platinum", "rule": {"kind": "total_points", "threshold": 100000}},
    {"key": "points_500k", "name": "Legend",           "description": "Earn 500,000 lifetime points.", "icon": "spark",  "category": "points", "tier": "diamond",  "rule": {"kind": "total_points", "threshold": 500000}},

    # ─── DISTANCE (km, internal unit) ──────────────────
    {"key": "distance_50",    "name": "Marathon Distance",  "description": "Cover 50 km lifetime.",      "icon": "route", "category": "distance", "tier": "bronze",   "rule": {"kind": "total_distance_km", "threshold": 50}},
    {"key": "distance_500",   "name": "Long Hauler",        "description": "Cover 500 km lifetime.",     "icon": "route", "category": "distance", "tier": "silver",   "rule": {"kind": "total_distance_km", "threshold": 500}},
    {"key": "distance_1000",  "name": "Four-Digit Club",    "description": "Cover 1,000 km lifetime.",   "icon": "route", "category": "distance", "tier": "gold",     "rule": {"kind": "total_distance_km", "threshold": 1000}},
    {"key": "distance_5000",  "name": "Globe Trotter",      "description": "Cover 5,000 km lifetime.",   "icon": "route", "category": "distance", "tier": "platinum", "rule": {"kind": "total_distance_km", "threshold": 5000}},
    {"key": "distance_10000", "name": "Continental",        "description": "Cover 10,000 km lifetime.",  "icon": "route", "category": "distance", "tier": "diamond",  "rule": {"kind": "total_distance_km", "threshold": 10000}},

    # ─── VOLUME (activity count) ───────────────────────
    {"key": "count_10",   "name": "Just Getting Started", "description": "Complete 10 activities.",     "icon": "stack", "category": "count", "tier": "bronze",   "rule": {"kind": "total_activities", "threshold": 10}},
    {"key": "count_50",   "name": "Showing Up",           "description": "Complete 50 activities.",     "icon": "stack", "category": "count", "tier": "silver",   "rule": {"kind": "total_activities", "threshold": 50}},
    {"key": "count_100",  "name": "Century Club",         "description": "Complete 100 activities.",    "icon": "stack", "category": "count", "tier": "gold",     "rule": {"kind": "total_activities", "threshold": 100}},
    {"key": "count_500",  "name": "Workout Warrior",      "description": "Complete 500 activities.",    "icon": "stack", "category": "count", "tier": "platinum", "rule": {"kind": "total_activities", "threshold": 500}},
    {"key": "count_1000", "name": "Iron Will",            "description": "Complete 1,000 activities.",  "icon": "stack", "category": "count", "tier": "diamond",  "rule": {"kind": "total_activities", "threshold": 1000}},

    # ─── TIME (hours) ──────────────────────────────────
    {"key": "duration_10",   "name": "Sweat Equity",     "description": "Spend 10 hours moving.",   "icon": "clock", "category": "duration", "tier": "bronze",   "rule": {"kind": "total_duration_hours", "threshold": 10}},
    {"key": "duration_100",  "name": "Triple Digits",    "description": "Spend 100 hours moving.",  "icon": "clock", "category": "duration", "tier": "silver",   "rule": {"kind": "total_duration_hours", "threshold": 100}},
    {"key": "duration_500",  "name": "Time Well Spent",  "description": "Spend 500 hours moving.",  "icon": "clock", "category": "duration", "tier": "gold",     "rule": {"kind": "total_duration_hours", "threshold": 500}},
    {"key": "duration_1000", "name": "Lifetime",         "description": "Spend 1,000 hours moving.", "icon": "clock","category": "duration", "tier": "platinum", "rule": {"kind": "total_duration_hours", "threshold": 1000}},

    # ─── ELEVATION (meters, internal) ───────────────────
    {"key": "elev_1000",  "name": "Cloud Walker",   "description": "Climb 1,000 m total.",                   "icon": "peak", "category": "elevation", "tier": "bronze",   "rule": {"kind": "total_elevation_m", "threshold": 1000}},
    {"key": "elev_8848",  "name": "Everest",        "description": "Climb 8,848 m total — taller than Everest.", "icon": "peak", "category": "elevation", "tier": "gold",     "rule": {"kind": "total_elevation_m", "threshold": 8848}},
    {"key": "elev_50000", "name": "Skyward",        "description": "Climb 50,000 m total.",                  "icon": "peak", "category": "elevation", "tier": "platinum", "rule": {"kind": "total_elevation_m", "threshold": 50000}},

    # ─── STREAKS (consecutive days with activity) ───────
    {"key": "streak_3",   "name": "Three in a Row",   "description": "Active 3 days in a row.",   "icon": "flame", "category": "streak", "tier": "bronze",   "rule": {"kind": "longest_streak_days", "threshold": 3}},
    {"key": "streak_7",   "name": "Week Warrior",     "description": "Active 7 days in a row.",   "icon": "flame", "category": "streak", "tier": "silver",   "rule": {"kind": "longest_streak_days", "threshold": 7}},
    {"key": "streak_30",  "name": "Monthly Beast",    "description": "Active 30 days in a row.",  "icon": "flame", "category": "streak", "tier": "gold",     "rule": {"kind": "longest_streak_days", "threshold": 30}},
    {"key": "streak_100", "name": "Centurion",        "description": "Active 100 days in a row.", "icon": "flame", "category": "streak", "tier": "platinum", "rule": {"kind": "longest_streak_days", "threshold": 100}},

    # ─── VARIETY ────────────────────────────────────────
    {"key": "diversity_5",  "name": "Cross-Trainer",      "description": "Log activities in 5 different sports.",  "icon": "compass", "category": "diversity", "tier": "silver", "rule": {"kind": "distinct_activity_types", "threshold": 5}},
    {"key": "diversity_10", "name": "Renaissance Athlete", "description": "Log activities in 10 different sports.", "icon": "compass", "category": "diversity", "tier": "gold",   "rule": {"kind": "distinct_activity_types", "threshold": 10}},

    # ─── SINGLE-ACTIVITY FEATS ──────────────────────────
    {"key": "feat_marathon",     "name": "Marathon Finisher", "description": "Complete a single run of 42.2 km or more.", "icon": "trophy", "category": "feat", "tier": "gold", "rule": {"kind": "single_activity", "activity_type": "Run",       "distance_km_min": 42.2}},
    {"key": "feat_half_marathon","name": "Half Marathon",     "description": "Complete a single run of 21.1 km or more.", "icon": "trophy", "category": "feat", "tier": "silver","rule": {"kind": "single_activity", "activity_type": "Run",       "distance_km_min": 21.1}},
    {"key": "feat_century_ride", "name": "Century Ride",      "description": "Complete a 100 km bike ride.",              "icon": "trophy", "category": "feat", "tier": "gold", "rule": {"kind": "single_activity", "activity_type": "Ride",      "distance_km_min": 100}},
    {"key": "feat_epic_ski",     "name": "Epic Ski Day",      "description": "Ski 50 km in a single day.",                "icon": "trophy", "category": "feat", "tier": "gold", "rule": {"kind": "single_activity", "activity_type": "AlpineSki", "distance_km_min": 50}},
    {"key": "feat_big_climb",    "name": "Vertical Mile",     "description": "Climb 1,600 m in a single activity.",       "icon": "trophy", "category": "feat", "tier": "gold", "rule": {"kind": "single_activity", "elevation_m_min": 1600}},

    # ─── SOCIAL ─────────────────────────────────────────
    {"key": "social_first_challenge", "name": "Joining In",       "description": "Join your first challenge.",        "icon": "users",  "category": "social", "tier": "bronze", "rule": {"kind": "first_challenge"}},
    {"key": "social_first_family",    "name": "Team Player",      "description": "Join your first family group.",     "icon": "users",  "category": "social", "tier": "bronze", "rule": {"kind": "first_family"}},
    {"key": "social_challenge_win",   "name": "Champion",         "description": "Finish a challenge in 1st place.",  "icon": "crown",  "category": "social", "tier": "gold",   "rule": {"kind": "challenge_win"}},
    {"key": "social_challenge_top3",  "name": "Podium",           "description": "Finish a challenge in the top 3.",  "icon": "crown",  "category": "social", "tier": "silver", "rule": {"kind": "challenge_top_n", "n": 3}},
]


TROPHIES_BY_KEY = {t["key"]: t for t in TROPHIES}


def get_trophy(key):
    return TROPHIES_BY_KEY.get(key)

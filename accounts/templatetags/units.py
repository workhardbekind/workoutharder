from django import template

register = template.Library()

KM_TO_MI = 0.621371
M_TO_FT = 3.28084


def _is_imperial(context):
    request = context.get("request")
    if not request or not request.user.is_authenticated:
        return False
    profile = getattr(request.user, "profile", None)
    return profile is not None and profile.unit_system == "imperial"


@register.simple_tag(takes_context=True)
def distance(context, km, decimals=1):
    km = km or 0
    if _is_imperial(context):
        return f"{km * KM_TO_MI:.{decimals}f} mi"
    return f"{km:.{decimals}f} km"


@register.simple_tag(takes_context=True)
def distance_value(context, km, decimals=1):
    km = km or 0
    if _is_imperial(context):
        return f"{km * KM_TO_MI:.{decimals}f}"
    return f"{km:.{decimals}f}"


@register.simple_tag(takes_context=True)
def distance_unit(context):
    return "mi" if _is_imperial(context) else "km"


@register.simple_tag(takes_context=True)
def elevation(context, m):
    m = m or 0
    if _is_imperial(context):
        return f"{m * M_TO_FT:.0f} ft"
    return f"{m:.0f} m"


@register.simple_tag(takes_context=True)
def elevation_value(context, m):
    m = m or 0
    if _is_imperial(context):
        return f"{m * M_TO_FT:.0f}"
    return f"{m:.0f}"


@register.simple_tag(takes_context=True)
def elevation_unit(context):
    return "ft" if _is_imperial(context) else "m"


@register.simple_tag(takes_context=True)
def pace(context, distance_km, duration_seconds):
    if not distance_km or distance_km <= 0:
        return "--"
    is_imp = _is_imperial(context)
    factor = (1 / KM_TO_MI) if is_imp else 1.0
    pace_min = (duration_seconds / 60) / distance_km * factor
    mins = int(pace_min)
    secs = int((pace_min - mins) * 60)
    suffix = "/mi" if is_imp else "/km"
    return f"{mins}:{secs:02d} {suffix}"


@register.simple_tag(takes_context=True)
def challenge_value(context, value, metric, decimals=1):
    value = value or 0
    if metric == "distance":
        if _is_imperial(context):
            return f"{value * KM_TO_MI:.{decimals}f}"
        return f"{value:.{decimals}f}"
    if metric == "elevation":
        if _is_imperial(context):
            return f"{value * M_TO_FT:.0f}"
        return f"{value:.0f}"
    if metric == "duration":
        return f"{value:.{decimals}f}"
    if metric == "points":
        return f"{value:,.0f}"
    return f"{value:.0f}"


@register.simple_tag(takes_context=True)
def challenge_unit(context, metric):
    is_imp = _is_imperial(context)
    return {
        "distance": "mi" if is_imp else "km",
        "duration": "hrs",
        "elevation": "ft" if is_imp else "m",
        "activities": "",
        "calories": "cal",
        "points": "pts",
    }.get(metric, "")


@register.simple_tag(takes_context=True)
def challenge_metric_label(context, metric):
    is_imp = _is_imperial(context)
    return {
        "distance": "Total Distance (mi)" if is_imp else "Total Distance (km)",
        "duration": "Total Duration (hours)",
        "elevation": "Total Elevation (ft)" if is_imp else "Total Elevation (m)",
        "activities": "Number of Activities",
        "calories": "Total Calories",
        "points": "Total Points (all activities)",
    }.get(metric, metric)

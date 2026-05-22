from django import template
from django.utils.safestring import mark_safe

from trophies.definitions import TIERS, TROPHIES, CATEGORY_LABELS
from trophies.models import TrophyAward

register = template.Library()


ICON_SVGS = {
    "spark":   '<path d="M13 2L3 14h7l-1 8 10-12h-7l1-8z"/>',
    "route":   '<path d="M9 18l-6-3v-3l6 3 6-3 6 3v3l-6 3-6-3z"/><circle cx="6" cy="6" r="3"/><circle cx="18" cy="18" r="3"/>',
    "stack":   '<path d="M2 12l10 5 10-5"/><path d="M2 17l10 5 10-5"/><path d="M12 2L2 7l10 5 10-5-10-5z"/>',
    "clock":   '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "peak":    '<path d="M3 19l6-12 4 7 3-5 5 10z"/>',
    "flame":   '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    "compass": '<circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>',
    "trophy":  '<path d="M6 9H4a2 2 0 0 1-2-2V5h4"/><path d="M18 9h2a2 2 0 0 0 2-2V5h-4"/><path d="M6 3h12v6a6 6 0 0 1-12 0z"/><path d="M8 21h8"/><path d="M12 17v4"/>',
    "users":   '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "crown":   '<path d="M2 8l4 8 6-12 6 12 4-8v12H2z"/>',
}


@register.inclusion_tag("trophies/_badge.html")
def trophy_badge(trophy, earned=True, size="md", earned_at=None):
    """Render a single trophy badge. `trophy` is a dict from TROPHIES."""
    tier = TIERS.get(trophy["tier"], TIERS["bronze"])
    svg_inner = ICON_SVGS.get(trophy.get("icon", "trophy"), ICON_SVGS["trophy"])
    sizes = {
        "sm": {"box": "w-10 h-10", "icon": "w-5 h-5"},
        "md": {"box": "w-14 h-14", "icon": "w-7 h-7"},
        "lg": {"box": "w-20 h-20", "icon": "w-10 h-10"},
    }
    return {
        "trophy": trophy,
        "tier": tier,
        "svg_inner": mark_safe(svg_inner),
        "earned": earned,
        "earned_at": earned_at,
        "box_class": sizes.get(size, sizes["md"])["box"],
        "icon_class": sizes.get(size, sizes["md"])["icon"],
    }


@register.inclusion_tag("trophies/_showcase.html", takes_context=True)
def trophy_showcase(context, user, limit=None):
    """Render the user's full trophy grid grouped by category."""
    earned_map = {
        a.trophy_key: a
        for a in TrophyAward.objects.filter(user=user)
    }
    groups = {}
    for trophy in TROPHIES:
        groups.setdefault(trophy["category"], []).append({
            "trophy": trophy,
            "earned": trophy["key"] in earned_map,
            "earned_at": earned_map[trophy["key"]].earned_at if trophy["key"] in earned_map else None,
        })
    earned_count = sum(1 for v in earned_map.values())
    total_count = len(TROPHIES)
    return {
        "groups": [(cat, CATEGORY_LABELS.get(cat, cat), items) for cat, items in groups.items()],
        "earned_count": earned_count,
        "total_count": total_count,
        "viewer_user": user,
    }


@register.simple_tag
def trophy_count(user):
    return TrophyAward.objects.filter(user=user).count()

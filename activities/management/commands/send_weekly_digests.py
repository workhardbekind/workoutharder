from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.management.base import BaseCommand
from django.db.models import Sum, Count
from django.template.loader import render_to_string
from django.utils import timezone

from activities.models import Activity
from challenges.models import Challenge, ChallengeParticipant
from families.models import Family


KM_TO_MI = 0.621371
M_TO_FT = 3.28084


def fmt_distance(km, imperial):
    if not km:
        km = 0
    if imperial:
        return f"{km * KM_TO_MI:.1f} mi"
    return f"{km:.1f} km"


def fmt_elevation(m, imperial):
    if not m:
        m = 0
    if imperial:
        return f"{m * M_TO_FT:.0f} ft"
    return f"{m:.0f} m"


def fmt_duration(seconds):
    if not seconds:
        return "0h"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    if h:
        return f"{h}h {m}m" if m else f"{h}h"
    return f"{m}m"


class Command(BaseCommand):
    help = "Send weekly family digest emails to each member"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Print emails instead of sending")
        parser.add_argument("--family-id", type=int, help="Only send for one family (for testing)")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        now = timezone.now()
        week_ago = now - timedelta(days=7)
        base_url = f"https://{settings.MAIN_HOST}"

        families = Family.objects.all()
        if options.get("family_id"):
            families = families.filter(pk=options["family_id"])

        total_sent = 0

        for family in families:
            memberships = family.memberships.select_related("user", "user__profile")
            member_user_ids = [m.user_id for m in memberships]

            week_activities = Activity.objects.filter(
                user_id__in=member_user_ids,
                started_at__gte=week_ago,
                started_at__lte=now,
            )

            family_totals = week_activities.aggregate(
                total_distance=Sum("distance_km"),
                total_duration=Sum("duration_seconds"),
                total_elevation=Sum("elevation_m"),
                total_count=Count("id"),
            )

            member_stats = []
            for m in memberships:
                user_acts = week_activities.filter(user=m.user)
                stats = user_acts.aggregate(
                    distance=Sum("distance_km"),
                    duration=Sum("duration_seconds"),
                    elevation=Sum("elevation_m"),
                    count=Count("id"),
                )
                member_stats.append({
                    "user": m.user,
                    "profile": m.user.profile,
                    "distance_km": stats["distance"] or 0,
                    "duration_seconds": stats["duration"] or 0,
                    "elevation_m": stats["elevation"] or 0,
                    "count": stats["count"] or 0,
                })

            member_stats.sort(key=lambda s: s["distance_km"], reverse=True)
            top_athlete = member_stats[0] if member_stats and member_stats[0]["distance_km"] > 0 else None

            active_challenges = Challenge.objects.filter(
                participants__user_id__in=member_user_ids,
                is_active=True,
            ).distinct()

            for m in memberships:
                user = m.user
                profile = user.profile

                if not user.email or not profile.email_weekly_digest:
                    continue

                imperial = profile.unit_system == "imperial"

                my_stats = next((s for s in member_stats if s["user"] == user), None)
                my_rank = next((i + 1 for i, s in enumerate(member_stats) if s["user"] == user), None)

                challenge_progress = []
                for c in active_challenges:
                    try:
                        cp = c.participants.get(user=user)
                    except ChallengeParticipant.DoesNotExist:
                        continue
                    if c.metric == "distance":
                        val = fmt_distance(cp.current_value, imperial)
                    elif c.metric == "elevation":
                        val = fmt_elevation(cp.current_value, imperial)
                    elif c.metric == "duration":
                        val = f"{cp.current_value:.1f} hrs"
                    else:
                        val = f"{cp.current_value:.0f}"
                    challenge_progress.append({
                        "title": c.title,
                        "value": val,
                        "rank": cp.rank,
                        "days_left": c.days_remaining,
                        "url": f"{base_url}/challenges/{c.pk}/",
                    })

                leaderboard = []
                for s in member_stats[:5]:
                    leaderboard.append({
                        "name": s["profile"].name,
                        "is_recipient": s["user"] == user,
                        "distance": fmt_distance(s["distance_km"], imperial),
                        "duration": fmt_duration(s["duration_seconds"]),
                        "count": s["count"],
                    })

                ctx = {
                    "recipient": user,
                    "recipient_name": profile.name,
                    "family": family,
                    "family_url": f"{base_url}/families/{family.pk}/",
                    "profile_url": f"{base_url}/accounts/profile/edit/",
                    "dashboard_url": base_url,
                    "my_distance": fmt_distance(my_stats["distance_km"] if my_stats else 0, imperial),
                    "my_duration": fmt_duration(my_stats["duration_seconds"] if my_stats else 0),
                    "my_elevation": fmt_elevation(my_stats["elevation_m"] if my_stats else 0, imperial),
                    "my_count": my_stats["count"] if my_stats else 0,
                    "my_rank": my_rank,
                    "leaderboard": leaderboard,
                    "challenge_progress": challenge_progress,
                    "top_athlete": top_athlete,
                    "top_athlete_distance": fmt_distance(top_athlete["distance_km"], imperial) if top_athlete else None,
                    "family_total_distance": fmt_distance(family_totals["total_distance"], imperial),
                    "family_total_duration": fmt_duration(family_totals["total_duration"]),
                    "family_total_count": family_totals["total_count"] or 0,
                    "week_start": week_ago.date(),
                    "week_end": now.date(),
                }

                subject = f"Weekly recap from {family.name}"
                text_body = render_to_string("emails/weekly_digest.txt", ctx)
                html_body = render_to_string("emails/weekly_digest.html", ctx)

                if dry_run:
                    self.stdout.write(f"\n--- {user.email} ({family.name}) ---")
                    self.stdout.write(f"Subject: {subject}")
                    self.stdout.write(text_body)
                else:
                    msg = EmailMultiAlternatives(
                        subject=subject,
                        body=text_body,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        to=[user.email],
                        reply_to=[settings.DEFAULT_FROM_EMAIL],
                    )
                    msg.attach_alternative(html_body, "text/html")
                    try:
                        msg.send()
                        total_sent += 1
                    except Exception as e:
                        self.stderr.write(f"Failed to send to {user.email}: {e}")

        if dry_run:
            self.stdout.write(self.style.SUCCESS("Dry run complete"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Sent {total_sent} digest emails"))

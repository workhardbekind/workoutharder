from datetime import datetime, timezone as dt_timezone

from django.db import models
from django.conf import settings
from django.utils import timezone


class UserProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    display_name = models.CharField(max_length=100, blank=True)
    avatar_url = models.URLField(blank=True)
    bio = models.CharField(max_length=300, blank=True)

    # Strava
    strava_id = models.BigIntegerField(null=True, blank=True, unique=True)
    strava_access_token = models.TextField(blank=True)
    strava_refresh_token = models.TextField(blank=True)
    strava_token_expires_at = models.DateTimeField(null=True, blank=True)
    strava_connected = models.BooleanField(default=False)

    # PocketID
    pocketid_sub = models.CharField(max_length=255, blank=True, unique=True, null=True)

    UNIT_CHOICES = [
        ("metric", "Metric (km, m)"),
        ("imperial", "Imperial (mi, ft)"),
    ]
    unit_system = models.CharField(max_length=10, choices=UNIT_CHOICES, default="metric")

    email_weekly_digest = models.BooleanField(default=True)

    api_token = models.CharField(max_length=64, blank=True, db_index=True)

    def ensure_api_token(self):
        if not self.api_token:
            import secrets
            self.api_token = "whk_" + secrets.token_urlsafe(36)
            self.save(update_fields=["api_token"])
        return self.api_token

    def rotate_api_token(self):
        import secrets
        self.api_token = "whk_" + secrets.token_urlsafe(36)
        self.save(update_fields=["api_token"])
        return self.api_token

    # Stats cache
    total_distance_km = models.FloatField(default=0)
    total_duration_seconds = models.IntegerField(default=0)
    total_elevation_m = models.FloatField(default=0)
    total_activities = models.IntegerField(default=0)
    total_points = models.IntegerField(default=0)
    longest_streak_days = models.IntegerField(default=0)
    current_streak_days = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or self.user.get_full_name() or self.user.username

    @property
    def name(self):
        return self.display_name or self.user.get_full_name() or self.user.username

    @property
    def total_duration_hours(self):
        return round(self.total_duration_seconds / 3600, 1)

    def strava_token_valid(self):
        if not self.strava_access_token or not self.strava_token_expires_at:
            return False
        return timezone.now() < self.strava_token_expires_at

    def refresh_strava_token(self):
        if self.strava_token_valid():
            return self.strava_access_token

        import requests
        resp = requests.post("https://www.strava.com/oauth/token", data={
            "client_id": settings.STRAVA_CLIENT_ID,
            "client_secret": settings.STRAVA_CLIENT_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": self.strava_refresh_token,
        }, timeout=15)
        if resp.status_code != 200:
            self.strava_connected = False
            self.save(update_fields=["strava_connected"])
            return None

        data = resp.json()
        self.strava_access_token = data["access_token"]
        self.strava_refresh_token = data["refresh_token"]
        self.strava_token_expires_at = datetime.fromtimestamp(
            data["expires_at"], tz=dt_timezone.utc
        )
        self.save(update_fields=[
            "strava_access_token", "strava_refresh_token", "strava_token_expires_at"
        ])
        return self.strava_access_token

    def recalculate_stats(self):
        from activities.models import Activity
        from django.db.models import Sum, Count
        from datetime import timedelta
        from django.utils import timezone

        agg = Activity.objects.filter(user=self.user).aggregate(
            total_dist=Sum("distance_km"),
            total_dur=Sum("duration_seconds"),
            total_elev=Sum("elevation_m"),
            total_pts=Sum("points"),
            count=Count("id"),
        )
        self.total_distance_km = agg["total_dist"] or 0
        self.total_duration_seconds = agg["total_dur"] or 0
        self.total_elevation_m = agg["total_elev"] or 0
        self.total_points = agg["total_pts"] or 0
        self.total_activities = agg["count"] or 0

        # Compute streaks from distinct active days
        active_days = sorted(set(
            Activity.objects.filter(user=self.user)
            .values_list("started_at__date", flat=True)
        ))
        longest = 0
        current = 0
        if active_days:
            run = 1
            longest = 1
            for i in range(1, len(active_days)):
                if (active_days[i] - active_days[i - 1]).days == 1:
                    run += 1
                    longest = max(longest, run)
                else:
                    run = 1
            today = timezone.now().date()
            last = active_days[-1]
            if last == today or last == today - timedelta(days=1):
                # walk backward from last to count current streak
                current = 1
                for i in range(len(active_days) - 1, 0, -1):
                    if (active_days[i] - active_days[i - 1]).days == 1:
                        current += 1
                    else:
                        break
        self.longest_streak_days = longest
        self.current_streak_days = current

        self.save(update_fields=[
            "total_distance_km", "total_duration_seconds",
            "total_elevation_m", "total_points", "total_activities",
            "longest_streak_days", "current_streak_days",
        ])

        # Award any newly-earned trophies (non-fatal if it fails)
        try:
            from trophies.rules import check_and_award
            return check_and_award(self.user)
        except Exception:
            return []

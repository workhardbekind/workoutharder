import secrets
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.db.models import Sum, Count, F


METRIC_CHOICES = [
    ("distance", "Total Distance (km)"),
    ("duration", "Total Duration (hours)"),
    ("elevation", "Total Elevation (m)"),
    ("activities", "Number of Activities"),
    ("calories", "Total Calories"),
    ("points", "Total Points"),
]

ACTIVITY_TYPE_CHOICES = [
    ("all", "All Activities"),
    ("Run", "Running"),
    ("Ride", "Cycling"),
    ("Swim", "Swimming"),
    ("Walk", "Walking"),
    ("Hike", "Hiking"),
    ("WeightTraining", "Weight Training"),
    ("Yoga", "Yoga"),
    ("Workout", "Any Workout"),
]


class Challenge(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="created_challenges"
    )
    invite_code = models.CharField(max_length=12, unique=True, editable=False)

    metric = models.CharField(max_length=20, choices=METRIC_CHOICES, default="distance")
    activity_type = models.CharField(max_length=30, choices=ACTIVITY_TYPE_CHOICES, default="all")
    goal_value = models.FloatField(null=True, blank=True, help_text="Optional goal target")

    start_date = models.DateField()
    end_date = models.DateField()

    is_active = models.BooleanField(default=True)
    is_public = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.invite_code:
            self.invite_code = secrets.token_urlsafe(8)[:12]
        now = timezone.now().date()
        self.is_active = self.start_date <= now <= self.end_date
        super().save(*args, **kwargs)

    @property
    def status(self):
        now = timezone.now().date()
        if now < self.start_date:
            return "upcoming"
        if now > self.end_date:
            return "completed"
        return "active"

    @property
    def days_remaining(self):
        now = timezone.now().date()
        if now > self.end_date:
            return 0
        return (self.end_date - now).days

    @property
    def progress_percent(self):
        total = (self.end_date - self.start_date).days
        if total <= 0:
            return 100
        elapsed = (timezone.now().date() - self.start_date).days
        return min(100, max(0, int(elapsed / total * 100)))

    @property
    def metric_unit(self):
        units = {
            "distance": "km",
            "duration": "hrs",
            "elevation": "m",
            "activities": "",
            "calories": "cal",
            "points": "pts",
        }
        return units.get(self.metric, "")

    @property
    def participant_count(self):
        return self.participants.count()

    def recalculate_leaderboard(self):
        from activities.models import Activity
        for participant in self.participants.select_related("user"):
            qs = Activity.objects.filter(
                user=participant.user,
                started_at__date__gte=self.start_date,
                started_at__date__lte=self.end_date,
            )
            if self.activity_type != "all":
                qs = qs.filter(activity_type=self.activity_type)

            if self.metric == "distance":
                val = qs.aggregate(v=Sum("distance_km"))["v"] or 0
            elif self.metric == "duration":
                secs = qs.aggregate(v=Sum("duration_seconds"))["v"] or 0
                val = round(secs / 3600, 2)
            elif self.metric == "elevation":
                val = qs.aggregate(v=Sum("elevation_m"))["v"] or 0
            elif self.metric == "activities":
                val = qs.count()
            elif self.metric == "calories":
                val = qs.aggregate(v=Sum("calories"))["v"] or 0
            elif self.metric == "points":
                val = qs.aggregate(v=Sum("points"))["v"] or 0
            else:
                val = 0

            participant.current_value = round(val, 2)
            participant.activity_count = qs.count()
            participant.save(update_fields=["current_value", "activity_count"])

    def get_leaderboard(self):
        return self.participants.select_related(
            "user", "user__profile"
        ).order_by("-current_value")


class ChallengeParticipant(models.Model):
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="challenge_participations")
    current_value = models.FloatField(default=0)
    activity_count = models.IntegerField(default=0)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["challenge", "user"]
        ordering = ["-current_value"]

    def __str__(self):
        return f"{self.user} in {self.challenge}"

    @property
    def goal_progress(self):
        if not self.challenge.goal_value:
            return None
        return min(100, int(self.current_value / self.challenge.goal_value * 100))

    @property
    def rank(self):
        return ChallengeParticipant.objects.filter(
            challenge=self.challenge, current_value__gt=self.current_value
        ).count() + 1


class ChallengeMessage(models.Model):
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name="messages")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="challenge_messages")
    content = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["challenge", "-created_at"])]

    def __str__(self):
        return f"{self.user} on {self.challenge}: {self.content[:50]}"

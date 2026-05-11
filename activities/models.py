from django.db import models
from django.conf import settings


ACTIVITY_TYPES = [
    ("Run", "Run"),
    ("Ride", "Ride"),
    ("Swim", "Swim"),
    ("Walk", "Walk"),
    ("Hike", "Hike"),
    ("WeightTraining", "Weight Training"),
    ("Yoga", "Yoga"),
    ("Workout", "Workout"),
    ("CrossFit", "CrossFit"),
    ("Rowing", "Rowing"),
    ("Elliptical", "Elliptical"),
    ("StairStepper", "Stair Stepper"),
    ("Other", "Other"),
]


class Activity(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="activities")
    strava_id = models.BigIntegerField(unique=True, null=True, blank=True)
    name = models.CharField(max_length=255)
    activity_type = models.CharField(max_length=50, choices=ACTIVITY_TYPES, default="Other")
    distance_km = models.FloatField(default=0)
    duration_seconds = models.IntegerField(default=0)
    elevation_m = models.FloatField(default=0)
    calories = models.IntegerField(default=0)
    average_heartrate = models.FloatField(null=True, blank=True)
    max_heartrate = models.FloatField(null=True, blank=True)
    started_at = models.DateTimeField()
    polyline = models.TextField(blank=True)
    is_manual = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]
        verbose_name_plural = "activities"

    def __str__(self):
        return f"{self.name} - {self.user.username}"

    @property
    def duration_display(self):
        h = self.duration_seconds // 3600
        m = (self.duration_seconds % 3600) // 60
        if h > 0:
            return f"{h}h {m}m"
        return f"{m}m"

    @property
    def distance_display(self):
        if self.distance_km >= 1:
            return f"{self.distance_km:.1f} km"
        return f"{self.distance_km * 1000:.0f} m"

    @property
    def pace_display(self):
        if self.distance_km <= 0:
            return "--"
        pace_min = (self.duration_seconds / 60) / self.distance_km
        mins = int(pace_min)
        secs = int((pace_min - mins) * 60)
        return f"{mins}:{secs:02d} /km"

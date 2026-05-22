from django.conf import settings
from django.db import models


class TrophyAward(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="trophies"
    )
    trophy_key = models.CharField(max_length=64, db_index=True)
    earned_at = models.DateTimeField(auto_now_add=True)
    context = models.JSONField(default=dict, blank=True)
    # ^^ optional payload describing what triggered it, e.g.
    #    {"challenge_id": 5} for a challenge win, or {"distance_km": 42.5}

    class Meta:
        unique_together = ["user", "trophy_key"]
        ordering = ["-earned_at"]

    def __str__(self):
        return f"{self.user.username} → {self.trophy_key}"

    @property
    def definition(self):
        from .definitions import get_trophy
        return get_trophy(self.trophy_key)

from django.db import models
from django.conf import settings
from django.utils.text import slugify


class Family(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    invite_code = models.CharField(max_length=80, unique=True, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="created_families"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "families"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def _generate_slug(self):
        base = slugify(self.name)[:60] or "family"
        if self.invite_code == base or (self.invite_code or "").startswith(base + "-"):
            existing = type(self).objects.filter(invite_code=self.invite_code).exclude(pk=self.pk or 0)
            if not existing.exists():
                return self.invite_code
        slug = base
        counter = 2
        while type(self).objects.filter(invite_code=slug).exclude(pk=self.pk or 0).exists():
            slug = f"{base}-{counter}"
            counter += 1
        return slug

    def save(self, *args, **kwargs):
        self.invite_code = self._generate_slug()
        super().save(*args, **kwargs)

    @property
    def member_count(self):
        return self.memberships.count()

    def members(self):
        return [m.user for m in self.memberships.select_related("user")]

    def get_leaderboard(self):
        from accounts.models import UserProfile
        member_users = self.memberships.values_list("user", flat=True)
        profiles = UserProfile.objects.filter(user__in=member_users).select_related("user")
        return profiles.order_by("-total_distance_km")

    def get_recent_activities(self, limit=20):
        from activities.models import Activity
        member_users = self.memberships.values_list("user", flat=True)
        return Activity.objects.filter(user__in=member_users).select_related("user")[:limit]


class FamilyMembership(models.Model):
    ROLE_CHOICES = [
        ("admin", "Admin"),
        ("member", "Member"),
    ]

    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="family_memberships")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="member")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["family", "user"]

    def __str__(self):
        return f"{self.user} in {self.family}"

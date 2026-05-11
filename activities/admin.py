from django.contrib import admin
from .models import Activity


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "activity_type", "distance_km", "duration_seconds", "started_at"]
    list_filter = ["activity_type", "is_manual"]
    search_fields = ["name", "user__username"]
    date_hierarchy = "started_at"

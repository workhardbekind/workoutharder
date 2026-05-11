from django.contrib import admin
from .models import Family, FamilyMembership


class FamilyMembershipInline(admin.TabularInline):
    model = FamilyMembership
    extra = 0


@admin.register(Family)
class FamilyAdmin(admin.ModelAdmin):
    list_display = ["name", "invite_code", "member_count", "created_at"]
    search_fields = ["name"]
    readonly_fields = ["invite_code", "created_at"]
    inlines = [FamilyMembershipInline]

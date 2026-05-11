from django.core.management.base import BaseCommand
from accounts.models import UserProfile
from activities.sync import sync_recent_activities
from challenges.models import Challenge


class Command(BaseCommand):
    help = "Sync recent Strava activities for all connected users and recalculate leaderboards"

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=30, help="Number of days to sync (default: 30)")

    def handle(self, *args, **options):
        days = options["days"]
        profiles = UserProfile.objects.filter(strava_connected=True)
        total = 0

        for profile in profiles:
            self.stdout.write(f"Syncing {profile.name}...")
            try:
                count = sync_recent_activities(profile.user, days=days)
                total += count
                self.stdout.write(f"  -> {count} new activities")
            except Exception as e:
                self.stderr.write(f"  -> Error: {e}")

        for challenge in Challenge.objects.filter(is_active=True):
            challenge.recalculate_leaderboard()

        self.stdout.write(self.style.SUCCESS(f"Done. Synced {total} new activities."))

from django.core.management.base import BaseCommand
from accounts.models import UserProfile
from activities.sync import sync_recent_activities
from challenges.models import Challenge


class Command(BaseCommand):
    help = "Sync recent Strava activities for all connected users and recalculate leaderboards"

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=30, help="Number of days to sync (default: 30)")
        parser.add_argument(
            "--force-update",
            action="store_true",
            help="Re-apply activity_type/name from Strava for activities that already exist locally. "
                 "Use after expanding the sport_type mapping or if you've renamed activities in Strava.",
        )
        parser.add_argument(
            "--prune-stale",
            action="store_true",
            help="After syncing, delete local Strava activities whose Strava ID wasn't returned. "
                 "Useful when third-party apps (Slopes, etc.) replace activities with new IDs.",
        )
        parser.add_argument("--username", help="Sync only a specific user")

    def handle(self, *args, **options):
        days = options["days"]
        force = options["force_update"]
        prune = options["prune_stale"]
        profiles = UserProfile.objects.filter(strava_connected=True)
        if options.get("username"):
            profiles = profiles.filter(user__username=options["username"])
        total_synced = 0
        total_pruned = 0

        for profile in profiles:
            self.stdout.write(f"Syncing {profile.name} ({days} days, force_update={force}, prune_stale={prune})...")
            try:
                result = sync_recent_activities(
                    profile.user, days=days, force_update=force, prune_stale=prune
                )
                total_synced += result["synced"]
                total_pruned += result["pruned"]
                action = "touched" if force else "new"
                msg = f"  -> {result['synced']} {action} activities"
                if result["pruned"]:
                    msg += f", {result['pruned']} stale removed"
                self.stdout.write(msg)
            except Exception as e:
                self.stderr.write(f"  -> Error: {e}")

        for challenge in Challenge.objects.filter(is_active=True):
            challenge.recalculate_leaderboard()

        verb = "Touched" if force else "Synced"
        summary = f"Done. {verb} {total_synced} activities"
        if total_pruned:
            summary += f", pruned {total_pruned} stale"
        self.stdout.write(self.style.SUCCESS(summary + "."))

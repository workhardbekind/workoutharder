from django.core.management.base import BaseCommand
from django.db.models import Sum

from accounts.models import UserProfile
from activities.models import Activity
from activities.points import calculate_points
from challenges.models import Challenge


class Command(BaseCommand):
    help = (
        "Recalculate the `points` value on every Activity using the current formula. "
        "Run after changing MET values, the multiplier, or after a fresh deploy."
    )

    def add_arguments(self, parser):
        parser.add_argument("--username", help="Only recalculate for a single user")

    def handle(self, *args, **options):
        qs = Activity.objects.all()
        if options.get("username"):
            qs = qs.filter(user__username=options["username"])

        total = qs.count()
        self.stdout.write(f"Recalculating points for {total} activities...")

        updated = []
        for act in qs.iterator(chunk_size=500):
            new_pts = calculate_points(act)
            if new_pts != act.points:
                act.points = new_pts
                updated.append(act)

        if updated:
            Activity.objects.bulk_update(updated, ["points"], batch_size=500)

        self.stdout.write(self.style.SUCCESS(f"Updated {len(updated)} of {total} activities."))

        # Refresh profile caches and any active challenges that use the points metric
        self.stdout.write("Refreshing profile totals...")
        for profile in UserProfile.objects.all():
            profile.recalculate_stats()

        points_challenges = Challenge.objects.filter(metric="points", is_active=True)
        if points_challenges.exists():
            self.stdout.write(f"Recalculating leaderboards for {points_challenges.count()} active points challenges...")
            for c in points_challenges:
                c.recalculate_leaderboard()

        self.stdout.write(self.style.SUCCESS("Done."))

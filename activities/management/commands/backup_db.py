from django.core.management.base import BaseCommand
import subprocess


class Command(BaseCommand):
    help = "Create a timestamped, compressed backup of the SQLite DB in ./backups/"

    def handle(self, *args, **options):
        result = subprocess.run(["python", "backup_db.py"], capture_output=True, text=True)
        if result.stdout:
            self.stdout.write(result.stdout.strip())
        if result.stderr:
            self.stderr.write(result.stderr.strip())
        if result.returncode != 0:
            self.stderr.write(self.style.ERROR("Backup failed"))

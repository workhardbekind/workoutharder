import gzip
import shutil
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError


BACKUP_DIR = Path(__file__).resolve().parents[3] / "backups"
DB_PATH = Path(__file__).resolve().parents[3] / "data" / "db.sqlite3"


class Command(BaseCommand):
    help = "Restore the SQLite DB from a backup. List available backups with --list."

    def add_arguments(self, parser):
        parser.add_argument("backup", nargs="?", help="Backup filename (e.g. db_20260511_120000.sqlite3.gz) or 'latest'")
        parser.add_argument("--list", action="store_true", help="List available backups")
        parser.add_argument("--yes", action="store_true", help="Skip confirmation")

    def handle(self, *args, **options):
        backups = sorted(BACKUP_DIR.glob("db_*.sqlite3.gz"), key=lambda p: p.stat().st_mtime, reverse=True)

        if options["list"] or not options["backup"]:
            if not backups:
                self.stdout.write("No backups found in ./backups/")
                return
            self.stdout.write(f"Available backups in {BACKUP_DIR}:")
            for b in backups:
                size_kb = b.stat().st_size / 1024
                self.stdout.write(f"  {b.name}  ({size_kb:.1f} KB)")
            return

        if options["backup"] == "latest":
            if not backups:
                raise CommandError("No backups available")
            source = backups[0]
        else:
            source = BACKUP_DIR / options["backup"]
            if not source.exists():
                raise CommandError(f"Backup not found: {source}")

        if not options["yes"]:
            confirm = input(f"This will overwrite {DB_PATH} with {source.name}. Type YES to proceed: ")
            if confirm != "YES":
                self.stdout.write("Aborted")
                return

        # Backup current DB before restoring (safety net for the safety net)
        if DB_PATH.exists():
            from datetime import datetime
            pre_restore = BACKUP_DIR / f"db_pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sqlite3"
            shutil.copy2(DB_PATH, pre_restore)
            self.stdout.write(f"Saved current DB to {pre_restore.name}")

        with gzip.open(source, "rb") as f_in, open(DB_PATH, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)

        self.stdout.write(self.style.SUCCESS(f"Restored from {source.name}"))
        self.stdout.write("Restart the web container for changes to take effect: docker compose restart web")

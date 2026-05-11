"""Safe online backup of the SQLite DB with rotation."""
import gzip
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "db.sqlite3"
BACKUP_DIR = BASE_DIR / "backups"
RETENTION_DAYS = 30
KEEP_AT_LEAST = 10


def log(msg):
    print(f"[backup] {datetime.now().isoformat()} {msg}", flush=True)


def backup():
    if not DB_PATH.exists():
        log(f"DB not found at {DB_PATH}, skipping")
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = BACKUP_DIR / f"db_{timestamp}.sqlite3.gz"

    with sqlite3.connect(str(DB_PATH)) as src:
        tmp_path = BACKUP_DIR / f"db_{timestamp}.sqlite3.tmp"
        with sqlite3.connect(str(tmp_path)) as dst:
            src.backup(dst)

    with open(tmp_path, "rb") as f_in, gzip.open(target, "wb", compresslevel=6) as f_out:
        shutil.copyfileobj(f_in, f_out)
    tmp_path.unlink()

    size_kb = target.stat().st_size / 1024
    log(f"Created {target.name} ({size_kb:.1f} KB)")
    return target


def rotate():
    if not BACKUP_DIR.exists():
        return
    cutoff = datetime.now() - timedelta(days=RETENTION_DAYS)
    backups = sorted(BACKUP_DIR.glob("db_*.sqlite3.gz"), key=lambda p: p.stat().st_mtime)

    if len(backups) <= KEEP_AT_LEAST:
        return

    deleted = 0
    for b in backups[:-KEEP_AT_LEAST]:
        mtime = datetime.fromtimestamp(b.stat().st_mtime)
        if mtime < cutoff:
            b.unlink()
            deleted += 1
    if deleted:
        log(f"Rotated {deleted} backup(s) older than {RETENTION_DAYS} days")


def main():
    backup()
    rotate()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"ERROR: {e}")
        sys.exit(1)

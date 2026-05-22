"""Runs scheduled tasks for Workout Harder.

Tasks:
- Hourly Strava sync (top of every hour)
- Daily DB backup at 03:00 local
- Weekly digest email at Sunday 12:00 local
"""
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ_NAME = os.environ.get("TIME_ZONE", "America/New_York")
TZ = ZoneInfo(TZ_NAME)


def log(msg):
    print(f"[scheduler] {datetime.now(TZ).isoformat()} {msg}", flush=True)


def run_cmd(args, name):
    log(f"Running {name}")
    result = subprocess.run(args, capture_output=True, text=True)
    if result.stdout:
        for line in result.stdout.strip().splitlines():
            log(f"  {line}")
    if result.stderr:
        log(f"stderr: {result.stderr.strip()}")
    log(f"{name} exit: {result.returncode}")


def next_hourly_sync(from_dt):
    target = from_dt.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    return target


def next_daily_backup(from_dt):
    target = from_dt.replace(hour=3, minute=0, second=0, microsecond=0)
    if target <= from_dt:
        target += timedelta(days=1)
    return target


def next_weekly_digest(from_dt):
    days_ahead = (6 - from_dt.weekday()) % 7
    target = from_dt.replace(hour=12, minute=0, second=0, microsecond=0) + timedelta(days=days_ahead)
    if target <= from_dt:
        target += timedelta(days=7)
    return target


# Each task: (display name, next-run-calculator, subprocess args)
TASKS = [
    ("hourly Strava sync", next_hourly_sync, ["python", "manage.py", "sync_strava", "--days", "2"]),
    ("daily backup", next_daily_backup, ["python", "backup_db.py"]),
    ("weekly digest", next_weekly_digest, ["python", "manage.py", "send_weekly_digests"]),
]


def main():
    log(f"Scheduler started, TZ={TZ_NAME}")
    run_cmd(["python", "backup_db.py"], "startup backup")

    while True:
        now = datetime.now(TZ)
        upcoming = sorted(
            ((name, next_fn(now), args) for name, next_fn, args in TASKS),
            key=lambda t: t[1],
        )
        name, target, args = upcoming[0]
        sleep_seconds = max(1, (target - now).total_seconds())
        log(f"Next: {name} at {target.isoformat()} (sleep {sleep_seconds:.0f}s)")

        while sleep_seconds > 0:
            chunk = min(sleep_seconds, 3600)
            time.sleep(chunk)
            sleep_seconds -= chunk

        try:
            run_cmd(args, name)
        except Exception as e:
            log(f"Error running {name}: {e}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)

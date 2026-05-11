"""Runs scheduled tasks for Workout Harder.

- Daily DB backup at 03:00 local time
- Weekly digest email at Sunday 12:00 local time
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
        log(result.stdout.strip())
    if result.stderr:
        log(f"stderr: {result.stderr.strip()}")
    log(f"{name} exit: {result.returncode}")


def next_weekly_digest(from_dt):
    days_ahead = (6 - from_dt.weekday()) % 7
    target = from_dt.replace(hour=12, minute=0, second=0, microsecond=0) + timedelta(days=days_ahead)
    if target <= from_dt:
        target += timedelta(days=7)
    return target


def next_daily_backup(from_dt):
    target = from_dt.replace(hour=3, minute=0, second=0, microsecond=0)
    if target <= from_dt:
        target += timedelta(days=1)
    return target


def main():
    log(f"Scheduler started, TZ={TZ_NAME}")
    run_cmd(["python", "backup_db.py"], "startup backup")

    while True:
        now = datetime.now(TZ)
        next_backup = next_daily_backup(now)
        next_digest = next_weekly_digest(now)

        if next_backup <= next_digest:
            target, task_name, task_args = next_backup, "daily backup", ["python", "backup_db.py"]
        else:
            target, task_name, task_args = next_digest, "weekly digest", ["python", "manage.py", "send_weekly_digests"]

        sleep_seconds = max(1, (target - now).total_seconds())
        log(f"Next: {task_name} at {target.isoformat()} (sleep {sleep_seconds:.0f}s)")

        while sleep_seconds > 0:
            chunk = min(sleep_seconds, 3600)
            time.sleep(chunk)
            sleep_seconds -= chunk

        run_cmd(task_args, task_name)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)

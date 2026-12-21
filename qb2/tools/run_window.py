"""Heavy research waits for the scheduled daily run (QT-27, box rule 0.3; one run a day since QT-38, P26).

QB2-Recorder starts once, 10:20 UK, Mon-Fri (run_times.RUN_AT), and Windows starts a missed run late, when
the PC is next turned on. Heavy work -- a trial, a fold batch, a test suite -- never STARTS:

* in the LEAD minutes before 10:20 on a weekday;
* while any run started in the last STALE_HOURS has no finish line (a late start after switch-on
  included); an older unfinished log is a killed run and blocks nothing;
* in the first GRACE after 10:20 when today's run has not started yet.

With a ``margin`` (QT-29 F: ``capped --clear-of-schedule``, research only, default OFF) it also waits
while the scheduled start is due within it.

Reads the run logs only (record_now.RunLog's first and finish lines); never writes, never locks.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from qb2.tools import run_times

REPO_ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = REPO_ROOT / "logs" / "recorder"              # record_now.LOG_DIR, without its imports
UK = run_times.UK
LEAD = timedelta(minutes=3)
GRACE = timedelta(minutes=15)
STALE_HOURS = 3
POLL_SECONDS = 30.0
FINISHED = ("==== run finished", "==== recorder run finished")
MARGIN = timedelta(minutes=15)             # QT-29 F: the lead kept clear before every scheduled start


def _runs(log_dir: Path, now: datetime) -> list[tuple[datetime, bool]]:
    """(start in UK time, finished?) of every run started in the last STALE_HOURS."""
    today = now.astimezone(UK).date()
    names = {f"run-{d.isoformat()}T*.log" for d in (today, today - timedelta(days=1))}
    out = []
    for pattern in sorted(names):
        for path in sorted(log_dir.glob(pattern)):
            body = path.read_text(encoding="utf-8", errors="replace")
            head = body.splitlines()[:1]
            if not head or not head[0].startswith("==== run started "):
                continue
            start = datetime.fromisoformat(head[0].split()[-1]).astimezone(UK)
            if now - timedelta(hours=STALE_HOURS) <= start <= now:
                out.append((start, any(mark in body for mark in FINISHED)))
    return sorted(out)


def starts(day: date) -> list[datetime]:
    """Every scheduled QuantBot start that day, UK: the one daily run, on weekdays."""
    return [datetime.combine(day, run_times.RUN_AT, UK)] if day.weekday() < 5 else []


def busy(now: datetime, log_dir: Path = LOG_DIR, margin: timedelta = timedelta(0)) -> str | None:
    """Why heavy work must not start now, or None when it may."""
    uk = now.astimezone(UK)
    runs = _runs(log_dir, now)
    going = [s for s, done in runs if not done]
    if going:
        return f"the daily run started {going[-1]:%H:%M} UK has not logged 'finished' yet"
    if margin and (soon := [s for d in (uk.date(), uk.date() + timedelta(days=1)) for s in starts(d)
                            if uk <= s <= uk + margin]):
        return f"{soon[0]:%H:%M} UK: a scheduled run starts within {margin.seconds // 60} minutes"
    for due in starts(uk.date()):
        if due - LEAD <= uk < due:
            return f"the {due:%H:%M} UK daily run is due"
        if due <= uk < due + GRACE and not any(s >= due - LEAD for s, _ in runs):
            return f"the {due:%H:%M} UK daily run has not started yet"
    return None


def wait_clear(*, say: Callable[[str], None] = print, log_dir: Path = LOG_DIR,
               now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
               sleep: Callable[[float], None] = time.sleep, poll: float = POLL_SECONDS,
               margin: timedelta = timedelta(0)) -> float:
    """Block until heavy work may start; the seconds waited (0 when clear at once)."""
    waited, last = 0.0, None
    while (why := busy(now(), log_dir, margin)) is not None:
        if why != last:
            say(f"  waiting: {why}")
            last = why
        sleep(poll)
        waited += poll
    return waited


if __name__ == "__main__":
    print(busy(datetime.now(timezone.utc)) or "clear: heavy work may start")

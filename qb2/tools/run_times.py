"""Did today's daily run start? (PLAN_V3 P26.3, QT-38; before it, QT-13b's hourly triggers.)

QB2-Recorder has ONE start: 10:20 UK, Mon-Fri; Windows makes up a missed one when the PC is next turned on,
so any start time is right. A weekday with none yet is said, never RED: the dead-man switch (deadman.py) is
what judges a missed day, once it is over. The status push is the run's own last step.

QT-25 C: :func:`catchup_due` -- when a session's 5-minute bars were due from the hourly recorder. Only
record_now's by-hand path (clean_step) still asks; nothing scheduled does.

Reads the run logs' first lines only. Never writes, never takes a lock.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import exchange_calendars as xcals  # type: ignore[import-untyped]
import pandas as pd

UK = ZoneInfo("Europe/London")
RUN_AT = time(10, 20)                      # QB2-Recorder's one weekday trigger, UK wall clock
LAST_HOUR = 20                             # record_now's by-hand evening rule (LAST_RUN_HOUR_LOCAL)


def catchup_due(day: date) -> datetime:
    """When ``day``'s 5m catch-up runs (UK): at LAST_HOUR or on any run once both markets have shut,
    whichever is first -- each close on its exchange's own clock, so a clock change on one side moves it."""
    stamp = pd.Timestamp(day)
    closes = [c.session_close(stamp) for c in map(xcals.get_calendar, ("XLON", "XNYS"))
              if c.is_session(stamp)]
    last = datetime.combine(day, time(LAST_HOUR), UK)
    return (min(last, max(closes).to_pydatetime()) if closes else last).astimezone(UK)


def starts_today(log_dir: Path, now: datetime) -> list[datetime]:
    """Today's run start times (UK), from each log's first line."""
    today = now.astimezone(UK).date()
    starts = []
    for path in sorted(log_dir.glob(f"run-{today.isoformat()}T*.log")):
        head = path.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
        if head and head[0].startswith("==== run started "):
            starts.append(datetime.fromisoformat(head[0].split()[-1]).astimezone(UK))
    return starts


def judge(starts: Sequence[datetime], now: datetime) -> str:
    """The status page's one line about today's run."""
    line = "- Daily runs today (UK): "
    if starts:
        return line + ", ".join(f"{s:%H:%M}" for s in starts)
    local = now.astimezone(UK)
    due = local.weekday() < 5 and local.time() < RUN_AT
    return line + ("none yet (due 10:20)" if due else "none yet (it runs when the PC is next turned on)"
                   if local.weekday() < 5 else "none (weekend)")

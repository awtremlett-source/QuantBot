"""P25 (QT-37): the dead-man switch. Built now, DISARMED; armed only at switch-on (qb2/tools/switch_on.py).

Agreed Fri 4 Dec 2026, 23:31-23:32 UK: one WHOLE weekday 07:00-20:00 UK with no successful recorder run
(weekends and UK/US market holidays excluded) = an as-if exit of the whole advisor pot to cash at the
next CONFIRMED close (P22's price check), reason "dead-man: missed <date>". Buy-back by the normal rule
(R6) unless HOLD-CASH is set (engine.issue refuses it then).
* A successful run: a recorder log (logs/recorder/run-*.log, record_now.RunLog) that STARTED in the
  07:00-20:59 UK hour band of that day (its 20:00 trigger included) and FINISHED with exit=0.
* Counted only for days after the arming AND after the position's buy filled, and only within the last
  LOOKBACK_DAYS -- far inside the logs' 30-day rotation, so a deleted old log never reads as missed.
* The exit goes through cash.exit_at_close, which never rewrites a recorded day. Paper only.
data/qb2/advisor/deadman.json: absent = disarmed. :func:`arm` is its only writer.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from qb2.advisor import cash, scorecard, state
from qb2.research import fills as exchange

UK = ZoneInfo("Europe/London")
RUNS = state.REPO_ROOT / "logs" / "recorder"              # record_now.LOG_DIR (tested equal)
FIRST_HOUR, LAST_HOUR = 7, 20                             # the recorder's hourly triggers, UK
LOOKBACK_DAYS = 14                                        # < record_now.LOG_KEEP_DAYS (30)
STARTED = re.compile(r"^==== run started (\S+)", re.MULTILINE)
FINISHED = re.compile(r"^==== run finished exit=(-?\d+)", re.MULTILINE)


def armed_file(paths: state.Paths) -> Path:
    return paths.root / "deadman.json"


def armed(paths: state.Paths) -> dict[str, Any] | None:
    path = armed_file(paths)
    return dict(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else None


def arm(paths: state.Paths, now: datetime, words: str) -> dict[str, Any]:
    """Arm it (switch_on only). From now on; never back-dated."""
    body = {"armed_at": now.astimezone(timezone.utc).isoformat(timespec="seconds"), "words": words}
    paths.root.mkdir(parents=True, exist_ok=True)
    armed_file(paths).write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    return body


def good_runs(folder: Path) -> set[date]:
    """UK days with a recorder run started 07:00-20:59 UK that finished exit=0."""
    out: set[date] = set()
    for path in sorted(folder.glob("run-*.log")) if folder.is_dir() else []:
        body = path.read_text(encoding="utf-8", errors="replace")
        start, end = STARTED.search(body), FINISHED.search(body)
        if start is None or end is None or int(end.group(1)) != 0:
            continue
        at = datetime.fromisoformat(start.group(1)).astimezone(UK)
        if FIRST_HOUR <= at.hour <= LAST_HOUR:
            out.add(at.date())
    return out


def working_day(day: date) -> bool:
    """A weekday London AND New York both trade: a holiday in either is no working day."""
    import exchange_calendars as xcals  # type: ignore[import-untyped]
    return day.weekday() < 5 and all(xcals.get_calendar(c).is_session(pd.Timestamp(day))
                                     for c in (exchange.CALENDARS["LSE"], exchange.CALENDARS["US"]))


def missed(now: datetime, since: datetime, ran: set[date]) -> list[date]:
    """Whole working days after ``since`` whose 07:00-20:00 UK window is over, with no good run."""
    first = max(since.astimezone(UK).date(), (now - timedelta(days=LOOKBACK_DAYS)).astimezone(UK).date())
    days = [first + timedelta(days=i) for i in range((now.astimezone(UK).date() - first).days + 1)]
    return [d for d in days if datetime.combine(d, time(FIRST_HOUR), UK) >= since
            and datetime.combine(d, time(LAST_HOUR), UK) < now and d not in ran and working_day(d)]


def step(paths: state.Paths, now: datetime, bars: pd.DataFrame, sessions: list[date],
         written: list[dict[str, Any]], *, runs: Path | None = None,
         confirmed: Callable[[date, float], bool] | None = None) -> list[str]:
    """The daily step's call, before it processes any session. Disarmed or in cash: nothing."""
    if (on := armed(paths)) is None:
        return []
    book = scorecard.as_if(cash.book(paths), sessions)
    if not book or book[-1].side != scorecard.BUY:
        return []                                           # already cash: nothing to take out
    since = max(datetime.fromisoformat(str(on["armed_at"])), scorecard.xlon_open(book[-1].session))
    gone = missed(now, since, good_runs(runs or RUNS))
    if not gone:
        return []
    day, through = gone[0], max((date.fromisoformat(str(r["session"])) for r in written), default=None)
    is_confirmed = confirmed or _confirmed(paths)
    for i, s in enumerate(sessions):
        if s > day and (through is None or s > through) and is_confirmed(s, float(bars["close"].iloc[i])):
            cash.exit_at_close(paths, s, kind="dead-man", reason=f"dead-man: missed {day}", now=now,
                               written_through=through)
            return [f"dead-man: missed {day} (no recorder run 07:00-20:00 UK) -- the as-if pot exits to "
                    f"cash at {s}'s close (£{float(bars['close'].iloc[i]):,.2f})"]
    return [f"dead-man: missed {day} -- the as-if exit waits for the next CONFIRMED close"]


def _confirmed(paths: state.Paths) -> Callable[[date, float], bool]:
    from qb2.advisor import engine, price_check
    return lambda s, close: price_check.check_of(paths, engine.TICKER, s, close).status == price_check.CONFIRMED

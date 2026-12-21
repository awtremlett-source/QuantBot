"""P26.5 (QT-38): the dead-man switch, gentler. Disarmed until switch-on (qb2/tools/switch_on.py).

Replaces P25.4's one-day rule. 1 or 2 missed working days in a row = an alert line only; 3 in a row = an
as-if exit of the whole advisor pot into paper money at the next CONFIRMED close (P22's price check). The way
back is buy_back.py: the next London open once QuantBot is running again (never the 10% rule).
* A working day (weekday, London AND New York both trade) counts as RUN if a daily run (daily_run.py's log)
  STARTED at any time that UK day and reached its finish line with DONE_LINE in it, its advisor step's own
  mark. Warnings (exit 1) still count; a crash, or an advisor that stopped, does not.
* A day is judged only once it is over, at midnight UK. A run still going over midnight leaves its own day
  unjudged. A late run after midnight repairs nothing: it breaks the streak for its own day.
* Counted only for whole UK days after the arming AND after the position's buy filled, and only within the
  last LOOKBACK_DAYS -- inside the logs' 30-day rotation, so a deleted old log never reads as missed.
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
OUT_AFTER = 3                                             # P26.5: this many in a row and the pot comes out
LOOKBACK_DAYS = 28                                        # < record_now.LOG_KEEP_DAYS (30)
DONE_LINE = "  advisor step: completed"                   # daily_run writes it once the advisor's job is done
STILL_GOING = timedelta(hours=3)                          # Windows stops the task at 3 h: older = killed
STARTED = re.compile(r"^==== run started (\S+)", re.MULTILINE)
FINISHED = re.compile(r"^==== run finished exit=-?\d+", re.MULTILINE)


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


def good_runs(folder: Path, now: datetime) -> set[date]:
    """UK days with a daily run that finished with its advisor step completed (or is still going)."""
    out: set[date] = set()
    for path in sorted(folder.glob("run-*.log")) if folder.is_dir() else []:
        body = path.read_text(encoding="utf-8", errors="replace")
        if (start := STARTED.search(body)) is None:
            continue
        at = datetime.fromisoformat(start.group(1))
        done = FINISHED.search(body) is not None
        if (done and DONE_LINE in body.splitlines()) or (not done and now - STILL_GOING < at <= now):
            out.add(at.astimezone(UK).date())
    return out


def working_day(day: date) -> bool:
    """A weekday London AND New York both trade: a holiday in either is no working day."""
    import exchange_calendars as xcals  # type: ignore[import-untyped]
    return day.weekday() < 5 and all(xcals.get_calendar(c).is_session(pd.Timestamp(day))
                                     for c in (exchange.CALENDARS["LSE"], exchange.CALENDARS["US"]))


def _judged(now: datetime, since: datetime) -> list[date]:
    """The whole working days after ``since`` that are over at ``now`` (midnight UK), oldest first."""
    today = now.astimezone(UK).date()
    first = max(since.astimezone(UK).date(), today - timedelta(days=LOOKBACK_DAYS))
    days = [first + timedelta(days=i) for i in range((today - first).days)]
    return [d for d in days if datetime.combine(d, time(0), UK) >= since and working_day(d)]


def missed(now: datetime, since: datetime, ran: set[date]) -> list[date]:
    return [d for d in _judged(now, since) if d not in ran]


def streak(gone: list[date], now: datetime, since: datetime) -> list[date]:
    """The first OUT_AFTER missed working days in a row; else the run of misses still open at ``now``."""
    row: list[date] = []
    for d in _judged(now, since):
        row = [*row, d] if d in gone else []
        if len(row) == OUT_AFTER:
            break
    return row


def step(paths: state.Paths, now: datetime, bars: pd.DataFrame, sessions: list[date],
         written: list[dict[str, Any]], *, runs: Path | None = None,
         confirmed: Callable[[date, float], bool] | None = None) -> list[str]:
    """The daily step's call, before it processes any session. Disarmed or out of the market: nothing."""
    if (on := armed(paths)) is None:
        return []
    book = scorecard.as_if(cash.book(paths), sessions)
    if not book or book[-1].side != scorecard.BUY:
        return []                                           # already in paper money: nothing to take out
    since = max(datetime.fromisoformat(str(on["armed_at"])), scorecard.xlon_open(book[-1].session))
    row = streak(missed(now, since, good_runs(runs or RUNS, now)), now, since)
    if not row:
        return []
    said = ", ".join(f"{d:%a %d %b}" for d in row)
    if len(row) < OUT_AFTER:
        return [f"dead-man: {len(row)} working day{'s' if len(row) > 1 else ''} missed ({said}) -- an alert "
                f"only; {OUT_AFTER} in a row take the paper money out"]
    through = max((date.fromisoformat(str(r["session"])) for r in written), default=None)
    is_confirmed = confirmed or _confirmed(paths)
    for i, s in enumerate(sessions):
        if s > row[-1] and (through is None or s > through) and is_confirmed(s, float(bars["close"].iloc[i])):
            cash.exit_at_close(paths, s, kind="dead-man", now=now, written_through=through,
                               reason=f"dead-man: {OUT_AFTER} working days missed in a row, {row[0]} to {row[-1]}")
            return [f"dead-man: {OUT_AFTER} working days missed in a row ({said}) -- the as-if pot goes into "
                    f"paper money at {s}'s close (£{float(bars['close'].iloc[i]):,.2f})"]
    return [f"dead-man: {OUT_AFTER} working days missed in a row ({said}) -- the as-if exit waits for the "
            "next CONFIRMED close"]


def _confirmed(paths: state.Paths) -> Callable[[date, float], bool]:
    from qb2.advisor import engine, price_check
    return lambda s, close: price_check.check_of(paths, engine.TICKER, s, close).status == price_check.CONFIRMED

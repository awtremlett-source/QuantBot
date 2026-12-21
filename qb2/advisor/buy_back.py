"""P26.6 (QT-38): the way back after a switch-off or a dead-man exit -- the next London open. Paper only.

His words (Tue 8 Dec 2026): "alright give me the box to paste". R6 (a close 10% above the lowest close since
the exit) stays the ONLY way back after an URGENT-EXIT: that exit is a market signal. A switch-off and a
dead-man exit are not, so once QuantBot is running again the pot buys back at the first London open AFTER the
suggestion is issued, never back-dated (scorecard.fill_session is the one fill rule).

:func:`step` is daily.run's call after the weekly review. It issues ONE BUY, through engine.issue with every
guard on, kind "switch-on" or "after-dead-man", when all of these hold; else one plain line says what it waits for:
* the latest exit is a switch-off or a dead-man exit, and no BUY has followed it;
* HOLD-CASH is clear; the advisor pot's brake allows a buy;
* every London session since the exit except the newest finished one is in the store (or was passed over for
  good, a SKIPPED row: skips.py);
* no London open is within OPEN_SOON: a BUY stamped just before an open but written after it would be back-dated.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from qb2.advisor import cash, engine, scorecard, skips, state
from qb2.execution.safety import ADVISOR, Blocked
from qb2.guard import brakes
from qb2.research import advisor_book

KINDS = {"switch-off": "switch-on", "dead-man": "after-dead-man"}      # the exit -> its buy-back
WHY = {"switch-off": "a switch-off by your own words", "dead-man": "the dead-man switch"}
OPEN_SOON = timedelta(minutes=15)
UK = ZoneInfo("Europe/London")


def next_open(now: datetime) -> date:
    """The first London session that opens after ``now``: where a BUY issued now fills."""
    day = now.astimezone(UK).date()
    days = pd.DatetimeIndex(advisor_book.sessions("LSE", day, day + timedelta(days=14))).date
    found = scorecard.fill_session(now, list(days), scorecard.xlon_open)
    if found is None:
        raise Blocked("no London session in the next two weeks -- the calendar is wrong")
    return found


def _latest(paths: state.Paths) -> dict[str, Any] | None:
    rows = [r for r in cash.book(paths) if r.get("allowed") and r.get("action") in (scorecard.BUY, scorecard.SELL)]
    return rows[-1] if rows else None


def step(paths: state.Paths, now: datetime, bars: pd.DataFrame, sessions: Sequence[date], finished: Sequence[date],
         unsettled: Callable[[brakes.State | None], bool]) -> list[str]:
    """``sessions``: VWRL's in the store; ``finished``: London's own finished ones, oldest first."""
    if (last := _latest(paths)) is None:
        return []
    if last.get("kind") in KINDS.values():
        when = scorecard.fill_session(datetime.fromisoformat(str(last["at"])), list(sessions), scorecard.xlon_open)
        if when is not None:
            return []                                                   # filled: the ordinary record says so
        return [f"paper buy-back: already issued {_uk(last['at'])}; it fills at {_fills(last['at'])}'s London open"]
    if (kind := str(last.get("kind"))) not in KINDS:
        return []                                                       # an urgent exit: R6 governs, not this
    if (hold := cash.holding(paths)) is not None:
        return [f"paper buy-back waits: {cash.HOLD} is set ({hold['reason']}); only your own words clear it"]
    written = state.rows(paths.log("days"))
    have = {*sessions, *(date.fromisoformat(str(r["session"])) for r in written if skips.is_skip(r))}
    out = date.fromisoformat(str(last["close_of"]))
    if gone := [d for d in finished[:-1] if d >= out and d not in have]:
        return [f"paper buy-back waits: {len(gone)} finished session(s) not in the store yet, from {gone[0]}"]
    brake = brakes.Brakes(paths.brakes).state(ADVISOR)
    try:
        brakes.check_buy(brake, ADVISOR)
    except Blocked as why:
        return [f"paper buy-back waits: {why}"]
    fills = next_open(now)
    if scorecard.xlon_open(fills) - now <= OPEN_SOON:
        return ["paper buy-back waits: London is about to open; the next run issues it"]
    close, uns = float(bars["close"].iloc[-1]), unsettled(brake)
    value = next(float(r["value_1x"]) for r in reversed(written) if not skips.is_skip(r))
    ctx = engine.Context(sessions[-1], close, uns, brake, value, None)
    row = engine.issue(paths, ctx, action=scorecard.BUY, kind=KINDS[kind], now=now, stop=engine.preview(close, uns),
                       reason=(f"Buy {engine.NAME} back with the whole paper pot at the next London open "
                               f"({fills}). It left the market at {out}'s close because of {WHY[kind]}, not a "
                               "market signal, so it does not wait for a 10% rise (P26). The safety stop starts "
                               "at the usual distance below the price paid."))
    if not row["allowed"]:
        return ["paper buy-back REFUSED: " + "; ".join(row["refusals"])]
    return [f"paper buy-back: issued now on {sessions[-1]}'s close; it fills at {fills}'s London open"]


def _uk(at: object) -> str:
    return f"{datetime.fromisoformat(str(at)).astimezone(UK):%a %d %b %H:%M} UK"


def _fills(at: object) -> date:
    return next_open(datetime.fromisoformat(str(at)))

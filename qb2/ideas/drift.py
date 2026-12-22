"""I-02, earnings drift (docs/research/ideas_forward_prereg.md): US shares that jump 4% on their results.

Only the earnings snapshots already in the store, and only an hour that is CLEAR (two snapshots, one from before
the results and the first after them, agree on the date and the side). Each result is judged once and written with
its outcome in signals.jsonl, so every skipped, unclear and late one is counted."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd

from qb2.data import universe
from qb2.ideas import book
from qb2.ingest import earnings

US, NEW_YORK = "US", "America/New_York"
RISE, HOLD = 0.04, 40
SAME = timedelta(days=30)                   # two dates this close are one set of results, moved
BEFORE, AFTER = "before the open", "after the close"
BOUGHT, SMALL, UNCLEAR, LATE = "bought", "under 4%", "unclear timing", "late"
FULL, HAVE = "skipped: slots full", "skipped: already held"
Row = Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class Results:
    symbol: str
    day: date                                # New York's
    side: str                                # BEFORE, AFTER, or UNCLEAR


def side_of(moment: pd.Timestamp) -> str:
    day, cal = moment.tz_convert(NEW_YORK).date(), book.calendar(US)
    if not cal.is_session(pd.Timestamp(day)):
        return UNCLEAR
    if moment < cal.session_open(pd.Timestamp(day)):
        return BEFORE
    return AFTER if moment >= cal.session_close(pd.Timestamp(day)) else UNCLEAR


def published(symbol: str, frame: pd.DataFrame, armed: datetime, now: datetime) -> list[Results]:
    """The results published after the arm time that the store holds a reported figure for."""
    if "eps_reported" not in frame.columns:
        return []
    f = earnings.knowable_at(frame, now)
    f = f.assign(moment=pd.to_datetime(f["earnings_at"], utc=True), seen=pd.to_datetime(f["knowable_time"], utc=True))
    told = f[f["eps_reported"].notna() & (f["moment"] > pd.Timestamp(armed)) & (f["seen"] > f["moment"])]
    out: list[Results] = []
    for _, r in told.sort_values(["seen", "moment"]).iterrows():
        moment, day = r["moment"], r["moment"].tz_convert(NEW_YORK).date()
        if any(abs(day - x.day) < SAME for x in out):
            continue                                              # the same results, seen again
        old = f[(f["seen"] < moment) & ((f["moment"] - moment).abs() < SAME)].sort_values("seen")
        side = side_of(moment)
        agree = len(old) > 0 and side_of(old.iloc[-1]["moment"]) == side \
            and old.iloc[-1]["moment"].tz_convert(NEW_YORK).date() == day
        out.append(Results(symbol, day, side if agree else UNCLEAR))
    return out


def judge(world: book.World, r: Results) -> tuple[str, float | None] | None:
    """(outcome, rise) for one set of results; None while it is too early to say. "" = a signal."""
    if r.side == UNCLEAR:
        return UNCLEAR, None
    cal = book.calendar(US)
    first = r.day if r.side == BEFORE else book.next_session(US, r.day)
    last_before = cal.previous_session(pd.Timestamp(first)).date()
    if first > world.through and book.next_fill(US, world.now) <= book.next_session(US, first):
        return None                                               # its first full session is not final yet
    late = book.next_fill(US, world.now) != book.next_session(US, first)
    n = world.name(r.symbol)
    if first > world.through or first not in n.days or last_before not in n.days \
            or not math.isfinite(n.pound_closes[n.days.index(first)]):       # a missing figure: no paper trade
        return (LATE, None) if late else None                     # the next run may still have it in time
    rise = float(n.closes[n.days.index(first)] / n.closes[n.days.index(last_before)] - 1.0)
    if round(rise, 9) < RISE:
        return SMALL, rise
    return (LATE, rise) if late else ("", rise)


def decide(world: book.World, trades: Sequence[Row], signals: Sequence[Row],
           armed: datetime) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Every new set of results judged: (paper buys, signal rows)."""
    seen = [(str(s["symbol"]), date.fromisoformat(str(s["day"]))) for s in signals]
    rows: list[dict[str, Any]] = []
    wanted: list[tuple[float, Results]] = []

    def write(r: Results, outcome: str, rise: float | None) -> None:
        rows.append({"at": world.now.isoformat(timespec="seconds"), "symbol": r.symbol, "day": r.day.isoformat(),
                     "side": r.side, "outcome": outcome, "rise": None if rise is None else round(rise, 6)})

    for entry in universe.advisor_entries():
        symbol = str(entry["yfinance"])
        if universe.market_of(entry) != US or str(entry["kind"]) != "STOCK":
            continue
        if (frame := earnings.load(symbol, world.clean_root)) is None:
            continue
        for r in published(symbol, frame, armed, world.now):
            if any(s == symbol and abs(d - r.day) < SAME for s, d in seen) or (told := judge(world, r)) is None:
                continue
            if told[0]:
                write(r, *told)
            elif told[1] is not None:
                wanted.append((told[1], r))
    have = {p.slot: p.symbol for p in book.held(trades, book.DRIFT)}
    free = [k for k in range(book.SLOTS[book.DRIFT]) if k not in have]
    buys = []
    for rise, r in sorted(wanted, key=lambda x: (-x[0], x[1].symbol)):
        if r.symbol in have.values() or not free:
            write(r, HAVE if r.symbol in have.values() else FULL, rise)
            continue
        slot = free.pop(0)
        have[slot] = r.symbol
        buys.append(book.trade(world, book.DRIFT, slot, book.BUY, r.symbol, f"{rise:+.1%} on its results of {r.day}"))
        write(r, BOUGHT, rise)
    return buys, rows


def counted(signals: Sequence[Row]) -> str:
    seen = Counter(str(s["outcome"]) for s in signals)
    return ", ".join(f"{n} {k}" for k, n in sorted(seen.items())) or "no results judged yet"

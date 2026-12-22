"""I-01, fund momentum (docs/research/ideas_forward_prereg.md): once a month, hold the one strongest fund.

Reads past closes only to form today's signal; it never scores a past date (the registration's rule)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd

from qb2.advisor import page, scorecard
from qb2.data import behind
from qb2.ideas import book
from qb2.ingest import dividends
from qb2.research import advisor_book

FUNDS = {"VWRL.L": "world", "VUSA.L": "US", "SMEA.L": "Europe", "EMIM.L": "emerging markets", "VUKG.L": "UK"}
FIRST = (2026, 12)               # the first month decided
MONTHS, FEWEST, LATEST = 6, 4, 5
PAID = ("OK", "ACC: N/A")
Row = Mapping[str, Any]


def month_ends(first: date, last: date) -> dict[tuple[int, int], date]:
    """Each calendar month's last London session, from the exchange's own calendar (whole months)."""
    days = pd.DatetimeIndex(advisor_book.sessions("LSE", first.replace(day=1), last + timedelta(days=40))).date
    return {(d.year, d.month): d for d in days}


def earlier(month: tuple[int, int], back: int) -> tuple[int, int]:
    n = month[0] * 12 + month[1] - 1 - back
    return n // 12, n % 12 + 1


def fails(world: book.World, symbol: str, start: date, end: date, payouts: Row) -> str:
    """Why this fund is left out this month; "" when every check passes."""
    n = world.name(symbol)
    lost = [d for d in pd.DatetimeIndex(advisor_book.sessions("LSE", start, end)).date
            if d not in n.days and (d in (start, end) or (symbol, d.isoformat()) not in behind.ACCEPTED)]
    if lost:
        return f"{len(lost)} close{'s' if len(lost) > 1 else ''} missing, first {lost[0]}"
    today = world.now.astimezone(page.UK).date()
    if not payouts or datetime.fromisoformat(str(payouts["at"])).astimezone(page.UK).date() != today:
        return "its payouts were not refreshed today"
    if (status := str(payouts["status"].get(symbol, "MISSING"))) not in PAID:
        return f"its payouts are {status}"
    rows = dividends.load(symbol, world.clean_root)
    if rows is not None and any(start.isoformat() < str(r["ex_date"]) <= end.isoformat() and r["verdict"] != "OK"
                                for _, r in rows.iterrows()):
        return "a payout in the window is not marked OK"
    return ""


def total_return(n: book.Name, start: date, end: date) -> float:
    s, e = n.days.index(start), n.days.index(end)
    return float(n.closes[e] / n.closes[s] * np.prod(1.0 + n.income[s + 1:e + 1]) - 1.0)


def decide(world: book.World, trades: Sequence[Row], decisions: Sequence[Row],
           payouts: Row) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The month's decision, if one is due: (paper trades, decision rows)."""
    ends = month_ends(date(*FIRST, 1), world.through)
    done = {str(d["month"]) for d in decisions}
    due = [(m, e) for m, e in ends.items() if e <= world.through and f"{m[0]}-{m[1]:02d}" not in done]
    rows: list[dict[str, Any]] = []
    for m, end in due:
        row: dict[str, Any] = {"at": world.now.isoformat(timespec="seconds"), "month": f"{m[0]}-{m[1]:02d}",
                               "end": end.isoformat(), "started": False}
        rows.append(row)
        since = [d for d in pd.DatetimeIndex(advisor_book.sessions("LSE", end, end + timedelta(days=30))).date
                 if d > end and scorecard.xlon(d, "close") <= world.now]
        if (m, end) != due[-1] or len(since) > LATEST:
            row["said"] = "MISSED: no run within 5 sessions of the month's end"
            continue
        back = earlier(m, MONTHS)
        start = month_ends(date(*back, 1), date(*back, 1))[back]
        out = {s: why for s in FUNDS if (why := fails(world, s, start, end, payouts))}
        returns = {s: total_return(world.name(s), start, end) for s in FUNDS if s not in out}
        row.update(left_out=out, returns={s: round(r, 6) for s, r in returns.items()})
        if len(returns) < FEWEST:
            row["said"] = f"not started: only {len(returns)} of 5 funds pass the data check"
            continue
        best = max(returns, key=lambda s: returns[s])                # a tie: the first in FUNDS' order
        want = best if returns[best] > 0 else None
        row.update(started=True, hold=want, said=f"hold {want or 'paper money'}: the best 6-month return is "
                                                 f"{best}'s {returns[best]:+.1%}")
        now_held = book.held(trades, book.MOMENTUM)
        if want is not None and [p.symbol for p in now_held] == [want]:
            continue
        sales = [book.trade(world, book.MOMENTUM, 0, book.SELL, p.symbol, f"{row['month']}'s decision") for p in now_held]
        buys = [book.trade(world, book.MOMENTUM, 0, book.BUY, want, str(row["said"]))] if want else []
        return [*sales, *buys], rows
    return [], rows

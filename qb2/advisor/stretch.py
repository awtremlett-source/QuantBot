"""His stretch target (P23 decision 6, QT-36 D3): 2% a month, a DISPLAY LINE ONLY.

It must never change sizing, risk or any rule. Only the page writer (qb2/advisor/weather_page.py) may import
this module: tests/qb2/test_qt36_weather_page.py walks the imports of every sizing, risk, order and advisor
decision module and turns red if any of them can reach it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

STRETCH_MONTHLY = 0.02
SINCE = date(2026, 10, 20)                  # the advisor's arm date: its as-if record starts here
DAYS_PER_MONTH = 365.25 / 12


def line(rows: Sequence[Mapping[str, Any]], start_value: float) -> str:
    """'Stretch target 2.00%/month — actual X.XX% this month, Y.YY% average since 2026-10-20, as of the close
    of <date>', from the advisor's as-if record at 1x costs. This month = from the last row of the month before
    (or the start). The date is said because this block is a separate file from the page's table: on 4 Dec 2026
    it still held 3 Dec's figure (1.71%) beside a table ending on 4 Dec (+0.50%) (QT-38 E2)."""
    kept = [r for r in rows if not r.get("skipped") and r.get("value_1x") is not None]
    head = f"Stretch target {STRETCH_MONTHLY:.2%}/month"
    if not kept:
        return f"{head} — actual: no as-if row yet"
    last = kept[-1]
    day, value = date.fromisoformat(str(last["session"])), float(last["value_1x"])
    before = [r for r in kept if date.fromisoformat(str(r["session"])) < day.replace(day=1)]
    base = float(before[-1]["value_1x"]) if before else start_value
    months = (day - SINCE).days / DAYS_PER_MONTH
    average = (value / start_value) ** (1 / months) - 1 if months > 0 else value / start_value - 1
    return (f"{head} — actual {value / base - 1:.2%} this month, {average:.2%} average since "
            f"{SINCE.isoformat()}, as of the close of {day.isoformat()}")

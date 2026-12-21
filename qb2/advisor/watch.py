"""The page's watch lines beside the core (P26, QT-38 E): fast falls, a stop touched, the core against holding.

DISPLAY AND ALERT ONLY. His words (Tue 8 Dec 2026): "if the market moves too much downwards in a small
timetrame ... we need to avoid and know about this." Nothing here issues a suggestion, moves a stop or feeds a
rule: the moving stop, judged on the close, is unchanged (P26.4). daily.run adds these lines to the run and page.
* a fast fall is RED: VWRL's close 5% or more below the close before it, or 8% or more below the close three
  sessions earlier; said while it is among the newest five sessions, so a run after days off still says it;
* the day's low at or below the stop that was in force, with a close above it: "stop touched in the day, held at
  the close" (a close at or below it is an URGENT-EXIT, daily.py's business);
* the core with the moving stop against simply holding VWRL from the same first paper buy: the one arithmetic
  (scorecard.day), 1x costs, percent.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from qb2.advisor import scorecard
from qb2.execution import costs

ONE_DAY, THREE_DAYS = 0.05, 0.08        # his box's figures (QT-38 E1), STARTING FIGURES
RECENT = 5                              # sessions an alert stays on the page


def _change(closes: np.ndarray, k: int, back: int) -> float | None:
    return round(float(closes[k] / closes[k - back] - 1.0), 9) if k >= back else None


def fast_falls(bars: pd.DataFrame, sessions: Sequence[date]) -> list[str]:
    closes, out = bars["close"].to_numpy(dtype=float), []
    for k in range(max(1, len(closes) - RECENT), len(closes)):
        day, three = _change(closes, k, 1), _change(closes, k, 3)
        why = [f"{-day:.1%} below the close before"] if day is not None and day <= -ONE_DAY else []
        why += [f"{-three:.1%} below the close three sessions earlier"] if three is not None and three <= -THREE_DAYS else []
        if why:
            out.append(f"RED: fast fall: VWRL closed £{closes[k]:,.2f} on {sessions[k]}, {' and '.join(why)} "
                       "(alert only: the moving stop's rule is unchanged)")
    if out or len(closes) < 2:
        return out
    k = len(closes) - 1
    day, three = _change(closes, k, 1), _change(closes, k, 3)
    return [f"fast-fall check: VWRL {day:+.1%} on {sessions[k]}"
            + (f", {three:+.1%} over three sessions" if three is not None else "") + "; no alert"]


def touched(bars: pd.DataFrame, sessions: Sequence[date], written: Sequence[Mapping[str, Any]]) -> list[str]:
    """The stop in force during a session is the one written the session before (a close can only raise it)."""
    out, stop = [], {str(r["session"]): r.get("stop") for r in written}
    lows, closes = bars["low"].to_numpy(dtype=float), bars["close"].to_numpy(dtype=float)
    for k in range(max(1, len(closes) - RECENT), len(closes)):
        level = stop.get(sessions[k - 1].isoformat())
        if level is not None and lows[k] <= float(level) < closes[k]:
            out.append(f"stop touched in the day, held at the close: {sessions[k]} VWRL fell to £{lows[k]:,.2f}, "
                       f"at or below the stop of £{float(level):,.2f}, and closed at £{closes[k]:,.2f}")
    return out


def against_holding(bars: pd.DataFrame, sessions: Sequence[date], fills: Sequence[scorecard.Fill],
                    income: np.ndarray, instrument: costs.Instrument) -> list[str]:
    if not fills:
        return []
    core, hold = (scorecard.day(bars, sessions, book, income, instrument, len(sessions) - 1).pct() * 100
                  for book in (fills, fills[:1]))
    return [f"the core with the moving stop {core:+.2f}% against simply holding VWRL {hold:+.2f}%, both from the "
            f"paper buy suggested on {fills[0].issued[:10]} to {sessions[-1]}'s close, after 1x costs"]


def lines(bars: pd.DataFrame, sessions: Sequence[date], written: Sequence[Mapping[str, Any]],
          fills: Sequence[scorecard.Fill], income: np.ndarray, instrument: costs.Instrument) -> list[str]:
    """Every watch line, for the run and the page."""
    return [*fast_falls(bars, sessions), *touched(bars, sessions, written),
            *against_holding(bars, sessions, fills, income, instrument)]

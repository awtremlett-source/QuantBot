"""The failsafe's day (P23, QT-36): one state machine, run by the S5b replay and the live advisor's as-if pot.

Pre-registered in docs/research/S5b_failsafe_prereg.md. A decision taken on a session's close fills at the
NEXT session's close (the pending order), so nothing acts on the close that decided it.
- Invested: a close at or below the stop -> SELL. The stop sits at the highest close since entry x (1 - f),
  f = 15%, 10% when ``tight`` (OPT-B: VIX over 30 or missing; OPT-C: the gauge UNSETTLED or worse); set at
  entry from the entry price and only ever raised (stops.fall_level, the one copy of the big-fall rule).
- OPT-C also sells after ``STORMY_SESSIONS`` STORMY sessions in a row (Layer 2).
- In cash: OPT-B stays there for good; OPT-C buys back after ``RETURN_SESSIONS`` sessions in a row on which
  ``may_return`` (the close above its 200-day average and the gauge not STORMY) holds (Layer 3).
- The fill session takes no new decision; counting starts on the session after it.
Pure: no I/O, no clock, no broker. Nothing here can place an order.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from qb2.guard import stops

SELL, BUY = "SELL", "BUY"
STORMY_SESSIONS, RETURN_SESSIONS = 3, 5


@dataclass(frozen=True, slots=True)
class State:
    invested: bool = True
    peak: float | None = None
    stop: float | None = None
    stormy_run: int = 0
    return_run: int = 0
    pending: str | None = None


@dataclass(frozen=True, slots=True)
class Day:
    close: float
    tight: bool
    stormy: bool
    may_return: bool


@dataclass(frozen=True, slots=True)
class Rules:
    stormy_exit: bool
    buy_back: bool


OPT_B = Rules(stormy_exit=False, buy_back=False)
OPT_C = Rules(stormy_exit=True, buy_back=True)


def fall(tight: bool) -> float:
    return stops.FALLS[tight]


def enter(price: float, tight: bool) -> State:
    """Invested at ``price``: the stop set from the entry price, the highest close restarted there."""
    return State(invested=True, peak=price, stop=stops.fall_level(price, fall(tight)))


def step(state: State, day: Day, rules: Rules) -> tuple[State, str | None]:
    """One session. Returns the new state and the side that FILLED at this close (or None)."""
    if state.pending == SELL:
        return State(invested=False), SELL
    if state.pending == BUY:
        return enter(day.close, day.tight), BUY
    if state.invested:
        if state.stop is not None and day.close <= state.stop:
            return replace(state, pending=SELL), None
        storms = state.stormy_run + 1 if day.stormy else 0
        if rules.stormy_exit and storms >= STORMY_SESSIONS:
            return replace(state, stormy_run=storms, pending=SELL), None
        peak = max(state.peak if state.peak is not None else day.close, day.close)
        level = stops.fall_level(peak, fall(day.tight))
        stop = level if state.stop is None else max(state.stop, level)
        return replace(state, peak=peak, stop=stop, stormy_run=storms), None
    if not rules.buy_back:
        return state, None
    run = state.return_run + 1 if day.may_return else 0
    return replace(state, return_run=run, pending=BUY if run >= RETURN_SESSIONS else None), None

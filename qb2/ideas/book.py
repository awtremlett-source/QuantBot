"""The ideas' one arithmetic: paper trades in, percent out (QT-38 F5). Forward only; nothing here can trade.

A trade is a row in data/qb2/ideas/trades.jsonl, stamped with the run that wrote it. It fills at the open of the
name's first stored session opening more than OPEN_SOON after that stamp (never back-dated). Worth: simulate.run,
the one trade arithmetic, on the store's final bars through the advisor's door (live.py), in pounds, with
dividends, costs.py at 1x and 2x, marked as if sold at the latest close. The moving stop is the one built
(guard/stops.py): replayed from the fill, judged on closes, only ever raised. A missing figure raises Blocked.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

import exchange_calendars as xcals  # type: ignore[import-untyped]
import numpy as np
import pandas as pd

from qb2.advisor import buy_back, live, scorecard
from qb2.data import universe
from qb2.execution import costs
from qb2.execution.safety import Blocked
from qb2.guard import stops
from qb2.research import advisor_rules, fills, names, pounds, simulate

BUY, SELL = scorecard.BUY, scorecard.SELL
MOMENTUM, DRIFT = "I-01", "I-02"
SLOTS = {MOMENTUM: 1, DRIFT: 5}
Row = Mapping[str, Any]


def calendar(market: str) -> Any:
    return xcals.get_calendar(fills.CALENDARS[market])


def opens(market: str, day: date) -> datetime:
    at: datetime = pd.Timestamp(calendar(market).session_open(pd.Timestamp(day))).to_pydatetime()
    return at


def next_session(market: str, day: date) -> date:
    out: date = calendar(market).next_session(pd.Timestamp(day)).date()
    return out


def next_fill(market: str, now: datetime) -> date:
    """The session whose open a paper trade written now would fill at."""
    day: date = calendar(market).date_to_session(pd.Timestamp(now.date()), direction="next").date()
    while opens(market, day) <= now + buy_back.OPEN_SOON:
        day = next_session(market, day)
    return day


@dataclass(frozen=True, slots=True)
class Name:
    """One name's final bars: its own money for signals and stops, pounds for what a trade is worth."""
    symbol: str
    market: str
    instrument: costs.Instrument
    days: list[date]
    opens: np.ndarray
    closes: np.ndarray
    pound_opens: np.ndarray
    pound_closes: np.ndarray
    income: np.ndarray

    def fill(self, at: str) -> int | None:
        """The bar a trade stamped ``at`` fills at; None until that session is in the store."""
        after = datetime.fromisoformat(at) + buy_back.OPEN_SOON
        day = scorecard.fill_session(after, self.days, lambda d: opens(self.market, d))
        return None if day is None else self.days.index(day)


@dataclass(frozen=True, slots=True)
class Position:
    slot: int
    symbol: str
    buy_at: str
    sell_at: str | None = None


class World:
    """What one run may read: final bars through ``through``, each name loaded once."""

    def __init__(self, now: datetime, through: date, clean_root: Path | None = None) -> None:
        self.now, self.through, self.clean_root = now, through, clean_root
        self._names: dict[str, Name] = {}
        self._jumpy: dict[date, bool] = {}
        self.entries = {str(e["yfinance"]): dict(e) for e in [*universe.bot_entries(), *universe.advisor_entries()]}

    def name(self, symbol: str) -> Name:
        if symbol not in self._names:
            entry = self.entries[symbol]
            market, instrument = universe.market_of(entry), names.instrument_of(entry)
            bars = live.bars(symbol, market, self.through, clean_root=self.clean_root)
            opened, closed = bars["open"].to_numpy(dtype=float), bars["close"].to_numpy(dtype=float)
            pound = (opened, closed)
            if pounds.needs_rate(instrument.currency):
                rates = pounds.align(pd.DatetimeIndex(bars.index), live.fx(self.through, clean_root=self.clean_root), "1d")
                pound = pounds.to_pounds(opened, closed, rates)
            income, _ = advisor_rules.income(symbol, market, bars, self.clean_root)
            self._names[symbol] = Name(symbol, market, instrument, list(live.days_of(bars.index, market)),
                                       opened, closed, *pound, income)
        return self._names[symbol]

    def unsettled(self, day: date) -> bool:
        """The ideas have no brake: ^VIX's close before the day decides (missing counts as unsettled)."""
        if day not in self._jumpy:
            self._jumpy[day] = stops.unsettled(False, live.vix_before(day, self.through, self.clean_root)[0])
        return self._jumpy[day]


def positions(trades: Sequence[Row], idea: str) -> list[Position]:
    """The idea's paper trades, each BUY with the SELL that ended it, in the order written."""
    out: list[Position] = []
    for r in (r for r in trades if r["idea"] == idea):
        if r["side"] == BUY:
            out.append(Position(int(r["slot"]), str(r["symbol"]), str(r["at"])))
            continue
        k = next((i for i in reversed(range(len(out))) if out[i].slot == r["slot"] and out[i].sell_at is None), None)
        if k is None or out[k].symbol != r["symbol"]:
            raise Blocked(f"{idea}: a paper sale of {r['symbol']} with nothing held -- not trusted")
        out[k] = replace(out[k], sell_at=str(r["at"]))
    return out


def held(trades: Sequence[Row], idea: str) -> list[Position]:
    return [p for p in positions(trades, idea) if p.sell_at is None]


def factor(world: World, p: Position, day: date, stress: float) -> float:
    """What the trade turned 1.00 into by ``day``'s close (1.0 before it filled)."""
    n = world.name(p.symbol)
    b = n.fill(p.buy_at)
    last = sum(d <= day for d in n.days) - 1
    if b is None or b > last:
        return 1.0
    s = n.fill(p.sell_at) if p.sell_at else None
    sold = s is not None and s <= last
    cut = slice(b, (s if s is not None and sold else last) + 1)
    o, c = n.pound_opens[cut], n.pound_closes[cut]
    if not (np.isfinite(o).all() and np.isfinite(c).all()):
        raise Blocked(f"{p.symbol}: a price or a pound rate is missing between {n.days[b]} and {day} -- not scored")
    on = np.ones(len(o))
    on[-1] = 0.0 if sold else 1.0
    net = simulate.run(o, c, on, simulate.leg_fractions(n.instrument, stress), 0.0, n.income[cut]).net
    return float(np.prod(1.0 + net))


def pct(world: World, trades: Sequence[Row], idea: str, day: date, stress: float) -> float:
    """The idea's percent by ``day``'s close: equal slots, each compounding on its own; out = 0%."""
    slots = np.ones(SLOTS[idea])
    for p in positions(trades, idea):
        slots[p.slot] *= factor(world, p, day, stress)
    return round((float(slots.mean()) - 1.0) * 100, 4)


def stop(world: World, p: Position) -> tuple[float, date | None, int]:
    """The moving stop now, the first session that closed at or below it, and the sessions held."""
    n = world.name(p.symbol)
    if (b := n.fill(p.buy_at)) is None:
        return 0.0, None, 0
    level = stops.fall_level(float(n.opens[b]), stops.FALLS[world.unsettled(n.days[b])])
    for k in range(b, len(n.days)):
        if n.closes[k] <= level:
            return level, n.days[k], len(n.days) - b
        level = max(level, stops.fall_level(float(n.closes[k]), stops.FALLS[world.unsettled(n.days[k])]))
    return level, None, len(n.days) - b


def trade(world: World, idea: str, slot: int, side: str, symbol: str, why: str) -> dict[str, Any]:
    n = world.name(symbol)
    return {"at": world.now.isoformat(timespec="seconds"), "idea": idea, "slot": slot, "side": side, "symbol": symbol,
            "close_of": n.days[-1].isoformat(), "close": float(n.closes[-1]), "why": why}


def exits(world: World, trades: Sequence[Row], idea: str, longest: int | None = None) -> list[dict[str, Any]]:
    """A paper sale for each holding whose close reached its stop, or that has been held ``longest`` sessions."""
    out = []
    for p in held(trades, idea):
        level, crossed, kept = stop(world, p)
        if crossed is not None:
            out.append(trade(world, idea, p.slot, SELL, p.symbol, f"closed at or below its stop ({level:,.2f}) on {crossed}"))
        elif longest is not None and kept >= longest:
            out.append(trade(world, idea, p.slot, SELL, p.symbol, f"held {kept} sessions"))
    return out

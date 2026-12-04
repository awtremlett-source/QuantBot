"""The S5b safety test's simulator (QT-36 B): OPT-A / OPT-B / OPT-C on one daily path in pounds.

Pre-registered in docs/research/S5b_failsafe_prereg.md. It runs THE live code: qb2/guard/failsafe.step (the
exit and buy-back) on qb2/guard/weather (the gauge). Costs only through qb2/execution/costs.leg_cost, a London
ETF in GBP: the fund is VWRL, cash is CSH2. A decision on a close fills at the next close. The pot starts at
£10,000 and pays one BUY leg on its start day; a sale = the fund's SELL leg + CSH2's BUY leg, a buy-back =
CSH2's SELL leg + the fund's BUY leg. While invested the fund earns the 2.0% a year dividend allowance; cash
earns the Bank Rate (annual %, the last figure known on or before the day), per calendar day / 365.
A safety test under S5, not a trial: nothing is logged in the trial count. Pure: no fetch, no clock.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from qb2.execution import costs
from qb2.guard import failsafe, stops, weather

FUND = costs.Instrument("VWRL", "GBP", "LSE", "ETF")
CASH = costs.Instrument("CSH2", "GBP", "LSE", "ETF")
POT, DIVIDEND = 10_000.0, 0.02
OPTIONS = ("A", "B", "C")
THIRD, MARGIN = 2.0 / 3.0, 0.01


@dataclass(frozen=True, slots=True)
class Run:
    values: pd.Series               # the pot's value at each close, in pounds
    exits: int
    buys: int
    in_cash: int                    # sessions ending in cash
    invested_at_end: bool
    label_days: Mapping[str, int]   # sessions per gauge label (OPT-C's reading)


def _leg(instrument: costs.Instrument, value: float, side: str, stress: float) -> float:
    return costs.leg_cost(instrument, value, side, stress=stress).total_gbp


def vix_tight(vix: pd.Series | None, sessions: pd.DatetimeIndex) -> pd.Series:
    """OPT-B's (and P10's) unsettled: ^VIX's last close before the session above 30, or none in 5 days."""
    if vix is None:
        return pd.Series(True, index=sessions)
    read = weather.as_of(vix, sessions)
    return pd.Series([stops.unsettled(False, None if v != v else float(v)) for v in read], index=sessions)


def days_for(close: pd.Series, option: str, signals: Mapping[str, pd.Series],
             vix: pd.Series | None) -> tuple[list[failsafe.Day], pd.Series]:
    """Each session's inputs to the state machine, and OPT-C's gauge labels."""
    sessions = pd.DatetimeIndex(close.index)
    tab = weather.table({"G2": weather.below_average(close), **signals}, sessions)
    label = weather.labels(tab)
    above = weather.above_average(close)
    if option == "B":
        tight = vix_tight(vix, sessions)
        days = [failsafe.Day(float(c), bool(t), False, False) for c, t in zip(close, tight, strict=True)]
    else:
        days = [failsafe.Day(float(c), lab != weather.CALM, lab == weather.STORMY,
                             bool(up) and lab != weather.STORMY)
                for c, lab, up in zip(close, label, above, strict=True)]
    return days, label


def run_option(close: pd.Series, option: str, *, stress: float, signals: Mapping[str, pd.Series],
               vix: pd.Series | None, cash_rate: pd.Series | None, start: str | None = None) -> Run:
    """One option on one path. ``signals`` are the gauge's inputs on their own dates (G2 defaults to the
    path itself); ``cash_rate`` is the Bank Rate in annual %, or None for 0%. The averages use the whole
    path; the pot starts on the first session on or after ``start`` (default: the first)."""
    if option not in OPTIONS:
        raise ValueError(f"no option {option!r}: three options, no others")
    close = close.dropna().astype(float)
    days, label = days_for(close, option, signals, vix)
    first_k = 0 if start is None else int((close.index < pd.Timestamp(start)).sum())
    days, label, close = days[first_k:], label.iloc[first_k:], close.iloc[first_k:]
    sessions = pd.DatetimeIndex(close.index)
    rate = (pd.Series(0.0, index=sessions) if cash_rate is None
            else cash_rate.sort_index().reindex(sessions, method="ffill").fillna(0.0))
    rules = failsafe.OPT_B if option == "B" else failsafe.OPT_C
    first = days[0]
    units = (POT - _leg(FUND, POT, "BUY", stress)) / first.close
    cash, state = 0.0, failsafe.enter(first.close, first.tight)
    values, exits, buys, in_cash = [units * first.close], 0, 0, 0
    for k in range(1, len(days)):
        day, gap = days[k], (sessions[k] - sessions[k - 1]).days
        units *= 1.0 + DIVIDEND * gap / 365.0
        cash *= 1.0 + float(rate.iloc[k]) / 100.0 * gap / 365.0
        if option != "A":
            state, fill = failsafe.step(state, day, rules)
            if fill == failsafe.SELL:
                proceeds = units * day.close - _leg(FUND, units * day.close, "SELL", stress)
                cash, units, exits = proceeds - _leg(CASH, proceeds, "BUY", stress), 0.0, exits + 1
            elif fill == failsafe.BUY:
                spend = cash - _leg(CASH, cash, "SELL", stress)
                units = (spend - _leg(FUND, spend, "BUY", stress)) / day.close
                cash, buys = 0.0, buys + 1
        in_cash += units == 0.0
        values.append(units * day.close + cash)
    counts = label.value_counts()
    return Run(pd.Series(values, index=sessions), exits, buys, in_cash, units > 0.0,
               {lab: int(counts.get(lab, 0)) for lab in (weather.CALM, weather.UNSETTLED, weather.STORMY)})


def worst_fall(values: pd.Series) -> float:
    """The largest peak-to-trough fall, as a negative fraction."""
    return float((values / values.cummax() - 1.0).min())


def cagr(values: pd.Series) -> float:
    days = (pd.Timestamp(values.index[-1]) - pd.Timestamp(values.index[0])).days
    return float((values.iloc[-1] / POT) ** (365.25 / days) - 1.0)


def passes(*, fall: float, cagr: float, fall_a: float, cagr_a: float) -> bool:
    """The pre-registered PASS: the worst fall at least a third smaller AND at most 1.0pp a year behind."""
    return abs(fall) <= THIRD * abs(fall_a) + 1e-12 and cagr >= cagr_a - MARGIN - 1e-12


def window(values: pd.Series, first: pd.Timestamp, last: pd.Timestamp) -> tuple[float, float]:
    """The pot's return over a window and its worst fall inside it."""
    inside = values[(values.index >= first) & (values.index <= last)]
    if inside.empty:                                  # the path does not reach the window: no figure
        return float("nan"), float("nan")
    before = values[values.index < first]
    start = float(before.iloc[-1]) if len(before) else float(inside.iloc[0])
    return float(inside.iloc[-1] / start - 1.0), worst_fall(pd.concat([pd.Series([start]), inside]))

"""QT-36 B2 and D4: the weather gauge and the failsafe, on planted series (docs/research/S5b_failsafe_prereg.md).

Known answers first: a planted 40% fall that recovers makes OPT-C exit and buy back while OPT-A rides it; a flat
series gives OPT-C no exit; a missing signal never exits by itself; the gauge reads only rows before a session.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from qb2.guard import failsafe, weather
from qb2.research import failsafe_replay as fr


def _days(n: int, start: str = "2010-01-04") -> pd.DatetimeIndex:
    return pd.bdate_range(start, periods=n)


def planted_fall() -> pd.Series:
    """300 rising sessions, a 40% fall over 60, then a recovery to above the old high over 300."""
    up = np.linspace(100.0, 130.0, 300)
    down = np.linspace(130.0, 78.0, 60)
    back = np.linspace(78.0, 150.0, 300)
    values = np.concatenate([up, down[1:], back[1:]])
    return pd.Series(values, index=_days(len(values)))


def flat() -> pd.Series:
    return pd.Series(100.0, index=_days(700))


def run(close: pd.Series, option: str) -> fr.Run:
    """Only the fund itself feeds the gauge (G2); every other signal is missing, as B2 says."""
    return fr.run_option(close, option, stress=2.0, signals={}, vix=None, cash_rate=None)


def test_a_planted_fall_exits_and_buys_back() -> None:
    close = planted_fall()
    c, a = run(close, "C"), run(close, "A")
    assert c.exits >= 1 and c.buys >= 1, (c.exits, c.buys)
    assert c.invested_at_end
    assert a.exits == 0 and a.buys == 0 and a.in_cash == 0
    assert abs(fr.worst_fall(c.values)) < abs(fr.worst_fall(a.values))   # the fall was cut


def test_a_flat_series_gives_no_exits() -> None:
    c = run(flat(), "C")
    assert c.exits == 0 and c.in_cash == 0


def test_opt_b_stays_in_cash_for_good() -> None:
    b = run(planted_fall(), "B")
    assert b.exits == 1 and b.buys == 0 and not b.invested_at_end


def test_the_gauge_labels() -> None:
    assert [weather.label(n) for n in range(6)] == ["CALM", "CALM", "UNSETTLED", "STORMY", "STORMY", "STORMY"]


def test_a_missing_signal_is_never_danger() -> None:
    days = _days(3)
    tab = weather.table({"G1": pd.Series([math.nan] * 3, index=days)}, days + pd.Timedelta(days=1))
    assert list(weather.labels(tab)) == ["CALM", "CALM", "CALM"]
    assert tab.isna().all().all()


def test_a_missing_signal_never_triggers_an_exit_by_itself() -> None:
    """Five missing signals: CALM every day, so a flat-then-gently-falling fund keeps its place."""
    close = pd.Series(np.linspace(100.0, 92.0, 400), index=_days(400))   # an 8% drift: inside the 15% stop
    signals = {g: pd.Series(math.nan, index=close.index) for g in weather.SIGNALS}
    c = fr.run_option(close, "C", stress=2.0, signals=signals, vix=None, cash_rate=None)
    assert c.exits == 0


def test_the_gauge_reads_only_rows_before_the_session() -> None:
    days = _days(5)
    signal = pd.Series([0.0, 0.0, 0.0, 0.0, 1.0], index=days)
    read = weather.as_of(signal, pd.DatetimeIndex(days))
    assert read.iloc[4] == 0.0                       # the same-day danger is not seen on that day
    assert math.isnan(read.iloc[0])                  # nothing before the first day: missing


def test_a_stale_row_reads_missing() -> None:
    signal = pd.Series([1.0], index=pd.DatetimeIndex(["2020-01-01"]))
    read = weather.as_of(signal, pd.DatetimeIndex(["2020-01-03", "2020-01-10"]))
    assert read.iloc[0] == 1.0 and math.isnan(read.iloc[1])


def test_three_stormy_sessions_sell_at_the_next_close() -> None:
    state = failsafe.enter(100.0, tight=False)
    day = failsafe.Day(close=100.0, tight=True, stormy=True, may_return=False)
    for _ in range(2):
        state, fill = failsafe.step(state, day, failsafe.OPT_C)
        assert fill is None and state.pending is None
    state, fill = failsafe.step(state, day, failsafe.OPT_C)
    assert state.pending == failsafe.SELL and fill is None
    state, fill = failsafe.step(state, day, failsafe.OPT_C)
    assert fill == failsafe.SELL and not state.invested


def test_the_stop_only_rises_and_tightens_when_unsettled() -> None:
    state = failsafe.enter(100.0, tight=False)
    assert state.stop == pytest.approx(85.0)
    state, _ = failsafe.step(state, failsafe.Day(120.0, False, False, False), failsafe.OPT_C)
    assert state.stop == pytest.approx(102.0)
    state, _ = failsafe.step(state, failsafe.Day(110.0, True, False, False), failsafe.OPT_C)
    assert state.stop == pytest.approx(108.0)                       # 10% below the highest close
    state, _ = failsafe.step(state, failsafe.Day(115.0, False, False, False), failsafe.OPT_C)
    assert state.stop == pytest.approx(108.0)                       # never lowered when it calms


def test_buy_back_needs_five_qualifying_sessions_in_a_row() -> None:
    state = failsafe.State(invested=False)
    good, bad = failsafe.Day(100.0, False, False, True), failsafe.Day(100.0, False, False, False)
    for day in (good, good, good, good, bad, good, good, good, good):
        state, _ = failsafe.step(state, day, failsafe.OPT_C)
        assert state.pending is None
    state, _ = failsafe.step(state, good, failsafe.OPT_C)
    assert state.pending == failsafe.BUY
    state, fill = failsafe.step(state, failsafe.Day(101.0, False, False, True), failsafe.OPT_C)
    assert fill == failsafe.BUY and state.invested and state.stop == pytest.approx(101.0 * 0.85)


def test_a_sale_pays_both_legs_and_cash_earns_its_rate() -> None:
    close = planted_fall()
    rate = pd.Series(5.0, index=close.index)
    no_rate = fr.run_option(close, "B", stress=1.0, signals={}, vix=None, cash_rate=None)
    with_rate = fr.run_option(close, "B", stress=1.0, signals={}, vix=None, cash_rate=rate)
    assert with_rate.values.iloc[-1] > no_rate.values.iloc[-1]
    twice = fr.run_option(close, "B", stress=2.0, signals={}, vix=None, cash_rate=None)
    assert twice.values.iloc[-1] < no_rate.values.iloc[-1]


def test_the_pass_rule() -> None:
    assert fr.passes(fall=-0.20, cagr=0.06, fall_a=-0.30, cagr_a=0.065)       # 20 <= 2/3 x 30, 0.5pp
    assert not fr.passes(fall=-0.21, cagr=0.06, fall_a=-0.30, cagr_a=0.065)   # not a third smaller
    assert not fr.passes(fall=-0.10, cagr=0.054, fall_a=-0.30, cagr_a=0.065)  # 1.1pp a year dearer


def test_the_pick_needs_two_of_three_paths_and_prefers_b() -> None:
    from qb2.research import failsafe_run as run_

    def paths(b: tuple[bool, ...], c: tuple[bool, ...]) -> dict[str, dict[str, dict[str, bool]]]:
        return {p: {"passes": {"B": x, "C": y}} for p, x, y in zip(run_.JUDGED, b, c, strict=True)}

    assert run_.pick(paths((True, True, False), (True, True, True)))["picked"] == "B"
    assert run_.pick(paths((True, False, False), (True, True, False)))["picked"] == "C"
    assert run_.pick(paths((True, False, False), (False, False, True)))["picked"].startswith("none")


def test_fred_dots_read_missing_not_zero() -> None:
    from qb2.research import failsafe_data

    got = failsafe_data.parse_fred("observation_date,BAMLH0A0HYM2\n2024-01-02,3.5\n2024-01-03,.\n2024-01-04,3.6\n")
    assert list(got) == [3.5, 3.6]

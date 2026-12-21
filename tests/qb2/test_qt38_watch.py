"""QT-38 E (P26): the page's fast-fall alert, the stop touched in the day, and the core against simply holding VWRL.

His words (Tue 8 Dec 2026): "if the market moves too much downwards in a small timetrame, like an investor stop
catch that catches peoples stops. we need to avoid and know about this." Alert only: no rule changes.
Offline: test_qt23_advisor's helpers. Red first: docs/reports/QT-38_redfirst_E.txt.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from qb2.advisor import scorecard, state, watch
from tests.qb2.test_qt23_advisor import DAYS, VWRL, _run, at, frame


def falls(closes: list[float]) -> list[str]:
    return watch.fast_falls(frame(DAYS[:len(closes)], closes, closes), DAYS[:len(closes)])


@pytest.mark.parametrize(("closes", "red"), [
    ([100.0, 95.0], True), ([100.0, 95.01], False),                             # one day: 5% or more
    ([100.0, 97.0, 95.0, 92.0], True), ([100.0, 97.0, 95.0, 92.01], False),     # three sessions: 8% or more
    ([100.0, 104.0, 109.0, 120.0], False)])                                     # a rise is never an alert
def test_the_two_limits(closes: list[float], red: bool) -> None:
    said = falls(closes)
    assert any(x.startswith("RED: fast fall") for x in said) is red
    assert red or (len(said) == 1 and said[0].startswith("fast-fall check") and "no alert" in said[0])


def test_the_alert_names_its_day_and_stays_five_sessions() -> None:
    crash = [100.0, 100.0, 94.0]
    said = falls(crash)
    assert len(said) == 1 and str(DAYS[2]) in said[0] and "6.0% below the close before" in said[0]
    assert "alert only" in said[0]
    assert falls(crash + [94.0] * 4)[0].startswith("RED: fast fall")            # still among the newest five
    assert falls(crash + [94.0] * 5)[0].startswith("fast-fall check")


def rows(stops: list[float | None]) -> list[dict[str, Any]]:
    return [{"session": str(d), "held": s is not None, "stop": s} for d, s in zip(DAYS, stops, strict=False)]


def test_a_stop_touched_in_the_day_but_held_at_the_close_is_said() -> None:
    bars = frame(DAYS[:3], [100.0, 100.0, 90.0], [100.0, 99.0, 91.0])
    bars.loc[bars.index[2], "low"] = 84.5
    said = watch.touched(bars, DAYS[:3], rows([85.0, 85.0, 85.0]))
    assert len(said) == 1 and "stop touched in the day, held at the close" in said[0]
    assert str(DAYS[2]) in said[0] and "£84.50" in said[0] and "£85.00" in said[0]
    # the stop in force is the one written the session BEFORE, not one raised on this very close
    assert watch.touched(bars, DAYS[:3], rows([80.0, 80.0, 86.0])) == []
    assert watch.touched(bars, DAYS[:3], rows([None, None, None])) == []        # nothing held: nothing touched
    bars.loc[bars.index[2], "close"] = 84.9                                      # closed through it: URGENT-EXIT's
    assert watch.touched(bars, DAYS[:3], rows([85.0, 85.0, 85.0])) == []


def test_the_core_against_simply_holding_hand_worked() -> None:
    """Bought at 100, sold at DAYS[1]'s close of 90, VWRL then 80. 10 bp a leg at 1x.
    Core 0.9 x 0.999 x 0.999 - 1 = -10.18%; holding 0.8 x 0.999 x 0.999 - 1 = -20.16%."""
    days, bars = DAYS[:3], frame(DAYS[:3], [100.0, 95.0, 85.0], [100.0, 90.0, 80.0])
    fills = [scorecard.Fill(days[0], scorecard.BUY, "2026-10-20T20:39:40+00:00"),
             scorecard.Fill(days[1], scorecard.SELL, "x", at_close=True)]
    said = watch.against_holding(bars, days, fills, np.zeros(3), VWRL)
    assert len(said) == 1 and "-10.18%" in said[0] and "-20.16%" in said[0] and "2026-10-20" in said[0]
    assert str(days[2]) in said[0]
    assert watch.against_holding(bars, days, [], np.zeros(3), VWRL) == []       # nothing bought yet


def test_the_daily_run_puts_them_on_the_page(tmp_path: Path) -> None:
    closes = [100.0, 100.0, 100.0, 94.0]
    _run(tmp_path, closes[:1], DAYS[0], at(DAYS[0], 19), first=True)
    lines = _run(tmp_path, closes, DAYS[3], at(DAYS[3], 19))
    page = state.Paths.under(tmp_path).page.read_text(encoding="utf-8")
    assert any(x.startswith("RED: fast fall") for x in lines) and "RED: fast fall" in page
    assert "simply holding VWRL" in page
    assert [r["kind"] for r in state.rows(state.Paths.under(tmp_path).log("suggestions"))
            if r["kind"] != "weekly"] == []                                      # an alert issues nothing


def test_the_page_never_says_cash_alone(tmp_path: Path) -> None:
    """P26.2: "paper money" / "paper trade", never "cash" alone (HOLD-CASH is the flag's name)."""
    import re

    from qb2.advisor import cash
    _run(tmp_path, [100.0], DAYS[0], at(DAYS[0], 19), first=True)
    _run(tmp_path, [100.0] * 3, DAYS[2], at(DAYS[2], 19))
    paths = state.Paths.under(tmp_path)
    cash.exit_at_close(paths, DAYS[3], kind="switch-off", reason="test", now=at(DAYS[3], 20),
                       written_through=date.fromisoformat(str(DAYS[2])))
    lines = _run(tmp_path, [100.0] * 5, DAYS[4], at(DAYS[4], 19))
    text = paths.page.read_text(encoding="utf-8") + "\n".join(lines)
    assert "in paper money" in text
    assert not re.search(r"(?<!HOLD-)\bcash\b", text, re.IGNORECASE)

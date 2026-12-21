"""QT-36 D2-D4: the weather gauge and the 2% stretch line on the status page -- display only.

The page shows CALM / UNSETTLED / STORMY with each signal's reading; a fault is a line, never a raise; the
inputs are fetched once a UK day; and no sizing, risk, order or advisor-decision module can reach the 2% line.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from qb2.advisor import live, state, stretch, weather_page
from qb2.research import brake_replay, failsafe_data
from tests.qb2.test_qt36_bot_retired import imports_of, reachable

NOW = datetime(2026, 12, 4, 10, 5, tzinfo=timezone.utc)
RISK = ("qb2.guard.stops", "qb2.guard.brakes", "qb2.guard.pots", "qb2.guard.suggestion", "qb2.guard.failsafe",
        "qb2.guard.weather", "qb2.guard.age", "qb2.guard.earnings_window", "qb2.sizing", "qb2.execution.anchors",
        "qb2.execution.sender", "qb2.execution.safety", "qb2.execution.costs", "qb2.advisor.engine",
        "qb2.advisor.daily", "qb2.advisor.scorecard", "qb2.advisor.live", "qb2.advisor.price_check")


def days(n: int, end: str = "2026-12-03") -> pd.DatetimeIndex:
    return pd.bdate_range(end=end, periods=n)


def fake_inputs(name: str) -> pd.Series:
    idx = days(900)
    if name == "^VIX":
        return pd.Series(35.0, index=idx)                                     # G1: above 30
    if name in ("RSP", "SPY"):
        return pd.Series(100.0, index=idx)                                    # G3: flat, not below
    if name == "BAMLH0A0HYM2":
        return pd.Series(np.linspace(3.0, 6.0, 900), index=idx)               # G4: up 0.2 in 60: ok
    raise OSError(f"{name}: offline")                                         # the Bank Rate: missing


def fake_paths(symbol: str) -> pd.Series:
    rng = np.random.default_rng(len(symbol))
    return pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, 900)), index=days(900))


def stamped(folder: Path, now: datetime) -> None:
    """The stores stamp each fetch with the real clock; a test's day is NOW. Without this the once-a-day test
    passed only on 4 Dec 2026, the day it was written (QT-38 E2)."""
    manifest = folder / "manifest.json"
    rows = json.loads(manifest.read_text(encoding="utf-8"))
    manifest.write_text(json.dumps({k: {**v, "fetched_at": now.isoformat()} for k, v in rows.items()}), encoding="utf-8")


def stores(calls: list[str], now: datetime = NOW) -> dict[str, Any]:
    def inputs(*, folder: Path) -> Any:
        calls.append("inputs")
        failsafe_data.store(fetch=fake_inputs, folder=folder)
        stamped(folder, now)

    def paths(*, folder: Path) -> Any:
        calls.append("paths")
        brake_replay.store(fetch=fake_paths, folder=folder)
        stamped(folder, now)

    return {"inputs": inputs, "fetch_paths": paths}


def advisor_paths(tmp: Path) -> state.Paths:
    return state.Paths(tmp / "qb2" / "advisor", tmp / "stops.jsonl", tmp / "brakes.jsonl", tmp / "logs" / "advisor.md")


@pytest.fixture
def store_of_vwrl(monkeypatch: pytest.MonkeyPatch) -> None:
    fund = pd.Series(np.linspace(130.0, 110.0, 300), index=days(300).tz_localize("Europe/London"))
    monkeypatch.setattr(live, "final_through", lambda clean_root=None, now=None: date(2026, 12, 3))
    monkeypatch.setattr(live, "bars", lambda *a, **k: pd.DataFrame({"close": fund}))


def test_the_page_shows_the_label_and_each_signal(tmp_path: Path, store_of_vwrl: None) -> None:
    calls: list[str] = []
    paths = advisor_paths(tmp_path)
    line = weather_page.step(NOW, None, paths, **stores(calls))
    text = (paths.page.parent / weather_page.PAGE_NAME).read_text(encoding="utf-8")
    assert "**UNSETTLED** on 2026-12-04" in text                 # G1 VIX and G2 fund below its average
    for g in ("G1 VIX: DANGER", "G2 fund below its 200-day average: DANGER", "G3 breadth (RSP/SPY): ok",
              "G4 credit spread: ok"):
        assert g in text, g
    assert "display only" in text.lower() and "Stretch target 2.00%/month" in text
    assert line.startswith("Weather: UNSETTLED")
    assert calls == ["inputs", "paths"]
    weather_page.step(NOW, None, paths, **stores(calls))
    assert calls == ["inputs", "paths"]                          # once a UK day: not fetched again
    later = NOW + timedelta(days=3)
    weather_page.step(later, None, paths, **stores(calls, later))
    assert calls == ["inputs", "paths"] * 2                      # a new day: fetched again


def test_a_fault_is_a_line_on_the_page_never_a_raise(tmp_path: Path, store_of_vwrl: None) -> None:
    def broken(*, folder: Path) -> Any:
        raise OSError("no network")

    paths = advisor_paths(tmp_path)
    line = weather_page.step(NOW, None, paths, inputs=broken, fetch_paths=broken)
    assert line.startswith("Weather: not read (OSError: no network)")
    assert "not read" in (paths.page.parent / weather_page.PAGE_NAME).read_text(encoding="utf-8")


def test_not_read_against_a_test_store(tmp_path: Path) -> None:
    assert weather_page.step(NOW, tmp_path, advisor_paths(tmp_path)) == "Weather: not read against a test store"


def test_the_stretch_line() -> None:
    rows = [{"session": "2026-11-30", "value_1x": 7070.0}, {"session": "2026-12-01", "skipped": True},
            {"session": "2026-12-02", "value_1x": 7140.7}]
    months = (date(2026, 12, 2) - date(2026, 10, 20)).days / (365.25 / 12)
    average = (7140.7 / 7000.0) ** (1 / months) - 1
    assert stretch.line(rows, 7000.0) == (f"Stretch target 2.00%/month — actual 1.00% this month, "
                                          f"{average:.2%} average since 2026-10-20, as of the close of 2026-12-02")
    assert math.isclose(stretch.STRETCH_MONTHLY, 0.02)
    assert stretch.line([], 7000.0).endswith("no as-if row yet")


def test_the_stretch_line_says_which_close_it_is_from() -> None:
    """QT-38 E2: his page said "1.71% this month" (3 Dec's row) beside a table ending on 4 Dec (+0.50%)."""
    rows = [{"session": "2026-11-30", "value_1x": 6831.02}, {"session": "2026-12-03", "value_1x": 6948.14},
            {"session": "2026-12-04", "value_1x": 6865.35}]
    assert "actual 1.71% this month" in (old := stretch.line(rows[:2], 7000.0)) and old.endswith("close of 2026-12-03")
    assert "actual 0.50% this month" in (new := stretch.line(rows, 7000.0)) and new.endswith("close of 2026-12-04")


def all_modules() -> list[str]:
    root = Path(__file__).resolve().parents[2]
    return [".".join(p.relative_to(root).with_suffix("").parts).removesuffix(".__init__")
            for p in (root / "qb2").rglob("*.py")]


def test_the_2pct_line_cannot_be_read_by_sizing_or_risk_code() -> None:
    """Only the page writer imports the 2% module, and only the after-hours display chain imports the page
    writer, which uses its result as text in the run's line. The risk code is also walked, stopping at that
    chain's door (qb2.data.earnings_step runs after every decision; advisor.daily reaches it via clean_step)."""
    modules = all_modules()
    assert {m for m in modules if "qb2.advisor.stretch" in imports_of(m)} == {"qb2.advisor.weather_page"}
    assert {m for m in modules if "qb2.advisor.weather_page" in imports_of(m)} == {"qb2.data.earnings_step"}
    assert "qb2.advisor.stretch" in reachable(("qb2.advisor.weather_page",))       # the walk can see it
    assert "qb2.advisor.stretch" not in reachable(RISK, stop_at=frozenset({"qb2.data.earnings_step"}))

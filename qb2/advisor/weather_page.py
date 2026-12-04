"""The weather gauge and the stretch target on the status page (P23, QT-36 D2-D3): DISPLAY ONLY.

The pre-registered safety test (docs/research/S5b_failsafe_results_2026-12.md) picked no failsafe, so the
gauge changes nothing: the advisor's stop stays today's rule. Once a UK day the after-hours chain refreshes the
gauge's inputs into data/qb2/gauge/ with the S5b test's own fetchers (failsafe_data.store: ^VIX, RSP, SPY,
FRED's spread; brake_replay.store: the S5 index set and GBPUSD), reads the gauge for today on rows strictly
before it (weather.common, weather.table: the S5b code), and writes logs/advisor/weather.md, which status_push
joins under the advisor's page. G2 reads VWRL's final closes from the store. Never raises: a fault is a line
on the page and in the run's log. Not run against a test store.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from qb2.advisor import engine, live, page, scorecard, state, stretch
from qb2.guard import weather
from qb2.research import brake_replay, failsafe_data

PAGE_NAME = "weather.md"
Store = Callable[..., Any]
SAID = {1.0: "DANGER", 0.0: "ok"}


def folder_of(paths: state.Paths) -> Path:
    return paths.root.parent / "gauge"           # data/qb2/gauge beside data/qb2/advisor


def due(folder: Path, today: date) -> bool:
    """True unless both manifests exist and were written on this UK day."""
    for part in ("inputs", "paths"):
        manifest = folder / part / "manifest.json"
        if not manifest.is_file():
            return True
        rows = json.loads(manifest.read_text(encoding="utf-8")).values()
        if any(datetime.fromisoformat(r["fetched_at"]).astimezone(page.UK).date() != today for r in rows):
            return True
    return False


def refresh(folder: Path, today: date, inputs: Store = failsafe_data.store,
            paths: Store = brake_replay.store) -> bool:
    if not due(folder, today):
        return False
    inputs(folder=folder / "inputs")
    paths(folder=folder / "paths")
    return True


def reading(folder: Path, fund: pd.Series, day: date) -> pd.Series:
    """The gauge for ``day``: each signal on rows dated strictly before it (missing when stale)."""
    got, _ = failsafe_data.load(folder / "inputs")
    raw, _ = brake_replay.load(folder / "paths")
    common = weather.common(got, brake_replay.paths_in_pounds(raw))
    return weather.table({"G2": weather.below_average(fund), **common}, pd.DatetimeIndex([day])).iloc[0]


def block(day: date, row: pd.Series | None, lines: list[str]) -> str:
    out = ["", "## Weather gauge and stretch target (display only)", "",
           "Display only. The safety test of 4 Dec 2026 (S5b) found no failsafe that cut the worst fall by a "
           "third at no more than 1 point a year, so this gauge changes nothing: the advisor's stop is today's "
           "rule (15% below the highest close, 10% when unsettled; a crossed stop is an URGENT-EXIT alert). "
           "The 2% a month line is his stretch target, never used by any rule.", ""]
    if row is not None:
        score = int(row.eq(1.0).sum())
        known = int(row.notna().sum())
        out += [f"- **{weather.label(score)}** on {day} (score {score}; {known} of 5 signals have data; "
                "0-1 CALM, 2 UNSETTLED, 3+ STORMY)"]
        out += [f"- {g} {weather.WORDS[g]}: {SAID.get(float(row[g]), 'missing') if row[g] == row[g] else 'missing'}"
                for g in weather.SIGNALS]
    return "\n".join(out + [f"- {x}" for x in lines] + [""])


def step(now: datetime, clean_root: Path | None, paths: state.Paths,
         inputs: Store = failsafe_data.store, fetch_paths: Store = brake_replay.store) -> str:
    """earnings_step's call after the advisor's job: the page block and one line. Never raises."""
    if clean_root is not None:
        return "Weather: not read against a test store"
    today = now.astimezone(page.UK).date()
    target = paths.page.parent / PAGE_NAME
    lines = [stretch.line(state.rows(paths.log("days")), scorecard.POT_GBP)]
    row = None
    try:
        refresh(folder_of(paths), today, inputs, fetch_paths)
        through = live.final_through(None, now)
        if through is None:
            raise ValueError("no final daily bars yet")
        fund = live.bars(engine.TICKER, "LSE", through)["close"].astype(float)
        row = reading(folder_of(paths), fund, today)
        said = weather.describe(row)
    except Exception as why:                      # noqa: BLE001 - display only: said in the line and on the page
        said = f"not read ({type(why).__name__}: {why})"
        lines.append(f"Weather gauge {said}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(block(today, row, lines), encoding="utf-8", newline="\n")
    return f"Weather: {said} · {lines[0]}"

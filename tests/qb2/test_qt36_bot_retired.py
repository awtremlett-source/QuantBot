"""QT-36 C: the bot is retired (P23). No scheduled or daily path imports its code; the bot pot's record is frozen
at its last row with the retired line, and its ledger and history are kept, byte for byte.

The scheduled paths are the two QB2 tasks' entry points (QB2-Recorder -> qb2.tools.record_now, which runs the
after-hours chain and the advisor; QB2-StatusPush -> qb2.tools.status_push). Every qb2 import is followed,
including the lazy ones inside functions, so a retired module cannot be reached by any route the AST shows.
"""

from __future__ import annotations

import ast
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from qb2.advisor import bot_pot, daily, state, weather_page
from qb2.data import earnings_step

ROOT = Path(__file__).resolve().parents[2]
SCHEDULED = ("qb2.tools.daily_run", "qb2.tools.record_now", "qb2.tools.status_push", "qb2.advisor.daily")
RETIRED = (
    "qb2.advisor.bot_pot",
    "qb2.execution.sender",
    "qb2.signals.s6_rules", "qb2.signals.p19_rules",
    "qb2.model.combined", "qb2.model.features",
    "qb2.research.s6_run", "qb2.research.s6_results",
    "qb2.research.cm_run", "qb2.research.cm_arm", "qb2.research.cm_book", "qb2.research.cm_drills",
    "qb2.research.cm_results",
    "qb2.research.p19_run", "qb2.research.p19_results",
)
RETIRED_LINE = "retired 2026-12-04 by his words of 2026-12-03 (P23)"


def _file(module: str) -> Path | None:
    for path in (ROOT / (module.replace(".", "/") + ".py"), ROOT / module.replace(".", "/") / "__init__.py"):
        if path.is_file():
            return path
    return None


def imports_of(module: str) -> set[str]:
    path = _file(module)
    if path is None:
        return set()
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names if a.name.startswith("qb2")}
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("qb2"):
            for alias in node.names:
                sub = f"{node.module}.{alias.name}"
                found.add(sub if _file(sub) else node.module)
    return found


def reachable(starts: tuple[str, ...], stop_at: frozenset[str] = frozenset()) -> set[str]:
    seen: set[str] = set()
    todo = list(starts)
    while todo:
        module = todo.pop()
        if module not in seen and module not in stop_at:
            seen.add(module)
            todo += sorted(imports_of(module))
    return seen


def test_no_scheduled_or_daily_path_imports_retired_bot_code() -> None:
    assert sorted(reachable(SCHEDULED) & set(RETIRED)) == []


def test_the_walk_sees_a_lazy_import() -> None:
    """Red-on-broken for the walk itself: earnings_step imports the advisor inside a function."""
    assert "qb2.advisor.daily" in reachable(("qb2.data.earnings_step",))


@pytest.mark.parametrize("module", RETIRED)
def test_every_retired_module_says_so_first(module: str) -> None:
    path = _file(module)
    assert path is not None, module
    doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
    assert doc.startswith("RETIRED 2026-12-04 (P23)"), module


def test_the_advisors_step_no_longer_runs_the_bot_pot(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(daily, "run", lambda *a, **k: ["holding VWRL as if bought (stop £1.00)"])

    def refuse(*a: object, **k: object) -> str:
        raise AssertionError("the retired bot pot was run")

    monkeypatch.setattr(bot_pot, "step", refuse)
    monkeypatch.setattr(weather_page, "step", lambda *a, **k: "Weather: (not read in this test)")
    line = earnings_step.advise(datetime(2026, 12, 4, 10, tzinfo=timezone.utc), None,
                                state.Paths.default())
    assert line.startswith("Advisor: ") and "Bot pot" not in line


def test_the_bot_pots_record_is_frozen_not_deleted(tmp_path: Path) -> None:
    adv = state.Paths(tmp_path / "advisor", tmp_path / "stops.jsonl", tmp_path / "brakes.jsonl",
                      tmp_path / "logs" / "advisor.md")
    mine = bot_pot.beside(adv)
    mine.root.mkdir(parents=True)
    rows = [{"session": "2026-12-02", "held": True, "close": 120.0, "stop": 102.0, "value_1x": 2990.0,
             "pct_1x": -0.33, "value_2x": 2985.0, "pct_2x": -0.5},
            {"session": "2026-12-03", "held": True, "close": 121.0, "stop": 102.85, "value_1x": 3015.0,
             "pct_1x": 0.5, "value_2x": 3010.0, "pct_2x": 0.33}]
    days = mine.log("days")
    days.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (mine.root / "arm.json").write_text('{"arm_date": "2026-10-29"}', encoding="utf-8")
    before = {p: p.read_bytes() for p in mine.root.rglob("*") if p.is_file()}
    bot_pot.freeze(adv)
    text = mine.page.read_text(encoding="utf-8")
    assert RETIRED_LINE in text and "2026-12-03" in text and "£3,015.00" in text
    assert {p: p.read_bytes() for p in mine.root.rglob("*") if p.is_file()} == before   # nothing touched

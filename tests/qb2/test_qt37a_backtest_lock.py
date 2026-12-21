"""QT-37A: back-testing ENDED (PLAN_V3 P24) -- a lock on every back-test entry point, not a promise.

His words, Fri 4 Dec 2026, 19:50-19:52 UK: "why am i still having backtests run? remove them please".
Each back-test door refuses without data/research/BACKTEST_GO.json (his words, dated within 24 h);
the daily forward work never asks for it, so tonight's pushes and Monday's 07:00 run are not blocked.
"""

from __future__ import annotations

import ast
import importlib
import json
import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from qb2.tools import backtest_go, capped, governor

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 4, 20, 0, tzinfo=timezone.utc)

# Every back-test entry point there is: each qb2/research module that runs from the command line.
RUNNERS = ("adv0_describe", "advisor_drills", "advisor_run", "brake_report", "cm_drills", "cm_run",
           "failsafe_data", "failsafe_run", "known_null", "p15_coverage", "p19_run", "s07_describe",
           "s6_run", "stop_description")
FIREWALL_DOORS = ("load", "score")
# The daily forward work: what the scheduled runs start, and what they reach.
FORWARD = ("qb2.tools.daily_run", "qb2.tools.record_now", "qb2.tools.status_push", "qb2.advisor.daily",
           "qb2.advisor.shadow", "qb2.advisor.weather_page")


@pytest.fixture
def no_go(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(backtest_go, "GO_FILE", tmp_path / "BACKTEST_GO.json")   # never written
    monkeypatch.setattr(capped, "LOG", tmp_path / "cap.log")
    return tmp_path


def _refuses(call: Callable[[], object], folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        call()
    assert stopped.value.code == backtest_go.NO_GO != 0
    said = capsys.readouterr().err.strip().splitlines()
    assert len(said) == 1 and "REFUSED -- back-testing ended (PLAN_V3 P24)" in said[0], said
    assert "there is no GO file" in (folder / "cap.log").read_text(encoding="utf-8")


def _locked_in_source(rel: str, name: str) -> None:
    """Never CALL an unlocked door from a test: that would run a real back-test (QT-37A's first
    red run nearly did; the cap was held by the 20:00 recorder, so it waited and ran nothing)."""
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    assert _asks_for_go(_first_call(fn)), f"{rel}: {name}() does not ask for his back-test GO first"


@pytest.mark.parametrize("runner", RUNNERS)
def test_each_research_entry_point_refuses_without_his_go(runner: str, no_go: Path,
                                                          capsys: pytest.CaptureFixture[str]) -> None:
    _locked_in_source(f"qb2/research/{runner}.py", "main")
    module = importlib.import_module(f"qb2.research.{runner}")
    _refuses(lambda: module.main([]), no_go, capsys)


@pytest.mark.parametrize("door", FIREWALL_DOORS)
def test_the_firewall_refuses_without_his_go(door: str, no_go: Path,
                                             capsys: pytest.CaptureFixture[str]) -> None:
    _locked_in_source("qb2/research/firewall.py", door)
    from qb2.research import firewall
    if door == "load":
        _refuses(lambda: firewall.load("1d", entries=[]), no_go, capsys)
    else:
        _refuses(lambda: firewall.score(None, None, [], interval="1d"), no_go, capsys)  # type: ignore[arg-type]


def _go(words: object = "yes run the S5c back-test now", said: object = "2026-12-04T19:52:00+00:00") -> str:
    return json.dumps({"words": words, "said_at": said})


@pytest.mark.parametrize(("text", "why"), [
    (None, "there is no GO file"),
    ("{not json", "not readable JSON"),
    ("[]", "not a JSON object"),
    (_go(words="ok"), "does not hold his words"),
    (_go(words=None), "does not hold his words"),
    (_go(said="yesterday"), "no readable said_at"),
    (_go(said="2026-12-04T19:52:00"), "no UTC offset"),
    (_go(said="2026-12-03T19:59:00+00:00"), "older than 24 hours"),
    (_go(said="2026-12-04T21:00:00+00:00"), "dated in the future"),
])
def test_a_go_needs_his_words_and_a_date_within_24_hours(text: str | None, why: str) -> None:
    said = backtest_go.refusal(text, NOW)
    assert said is not None and why in said


def test_his_fresh_words_let_a_back_test_start(tmp_path: Path) -> None:
    assert backtest_go.refusal(_go(), NOW) is None
    assert backtest_go.refusal(_go(said="2026-12-03T20:01:00+00:00"), NOW) is None      # 23 h 59 m
    go = tmp_path / "BACKTEST_GO.json"
    go.write_text(_go(), encoding="utf-8")
    backtest_go.require(go, NOW)                                                          # no refusal
    governor.assert_capped(backtest=True, go_file=go, now=NOW, verify=lambda: [], start_watch=False)


def test_the_cap_alone_never_asks_for_the_go(no_go: Path) -> None:
    governor.assert_capped(verify=lambda: [], start_watch=False)     # the forward runs' own call


# ----------------------------------------------------------------------------------- the walls ---

def _first_call(fn: ast.FunctionDef) -> ast.Call | None:
    body = fn.body[1:] if (isinstance(fn.body[0], ast.Expr) and isinstance(fn.body[0].value, ast.Constant)
                           and isinstance(fn.body[0].value.value, str)) else fn.body
    head = body[0] if body else None
    return head.value if isinstance(head, ast.Expr) and isinstance(head.value, ast.Call) else None


def _asks_for_go(call: ast.Call | None) -> bool:
    return (call is not None and getattr(call.func, "id", getattr(call.func, "attr", "")) == "assert_capped"
            and any(k.arg == "backtest" and isinstance(k.value, ast.Constant) and k.value.value is True
                    for k in call.keywords))


def lock_breaches(root: Path) -> list[str]:
    """Every qb2/research main() and the firewall's doors ask for his GO first; nothing else does;
    nothing in qb2 but the reader names the GO file."""
    out = []
    for path in sorted((root / "qb2").rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        locked = {"main"} if rel.startswith("qb2/research/") else set()
        locked |= set(FIREWALL_DOORS) if rel == "qb2/research/firewall.py" else set()
        for fn in (n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)):
            asks = _asks_for_go(_first_call(fn))
            if fn.name in locked and not asks:
                out.append(f"{rel}: {fn.name}() does not ask for his back-test GO first")
            if fn.name not in locked and asks:
                out.append(f"{rel}: {fn.name}() asks for a back-test GO but is not a back-test door")
        if "BACKTEST_GO" in text and rel != "qb2/tools/backtest_go.py":
            out.append(f"{rel}: names the GO file; only qb2/tools/backtest_go.py reads it, nothing writes it")
    return out


def test_every_back_test_door_asks_for_his_go_and_nothing_else_does() -> None:
    assert lock_breaches(ROOT) == []
    reader = (ROOT / "qb2" / "tools" / "backtest_go.py").read_text(encoding="utf-8")
    assert not re.search(r"write_text|\.open\(|json\.dump", reader)          # it reads, never writes


def test_the_lock_wall_goes_red_on_a_plant(tmp_path: Path) -> None:
    (tmp_path / "qb2" / "research").mkdir(parents=True)
    (tmp_path / "qb2" / "advisor").mkdir(parents=True)
    (tmp_path / "qb2" / "research" / "open.py").write_text(
        "def main():\n    assert_capped()\n", encoding="utf-8")
    (tmp_path / "qb2" / "research" / "shut.py").write_text(
        "def main():\n    assert_capped(backtest=True)\n", encoding="utf-8")
    (tmp_path / "qb2" / "research" / "firewall.py").write_text(
        "def load():\n    assert_capped(backtest=True)\ndef score():\n    work()\n", encoding="utf-8")
    (tmp_path / "qb2" / "advisor" / "daily.py").write_text(
        "def main():\n    assert_capped(backtest=True)\n", encoding="utf-8")
    (tmp_path / "qb2" / "advisor" / "maker.py").write_text(
        "GO = 'data/research/BACKTEST_GO.json'\n", encoding="utf-8")
    assert lock_breaches(tmp_path) == [
        "qb2/advisor/daily.py: main() asks for a back-test GO but is not a back-test door",
        "qb2/advisor/maker.py: names the GO file; only qb2/tools/backtest_go.py reads it, nothing writes it",
        "qb2/research/firewall.py: score() does not ask for his back-test GO first",
        "qb2/research/open.py: main() does not ask for his back-test GO first"]


def _imports(module: str) -> set[str]:
    """The qb2 modules this one imports anywhere in its text, lazy imports inside functions too."""
    path = ROOT / (module.replace(".", "/") + ".py")
    if not path.is_file():
        path = ROOT / module.replace(".", "/") / "__init__.py"
    out = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names if a.name.startswith("qb2.")}
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("qb2"):
            for a in node.names:
                full = f"{node.module}.{a.name}"
                found = (ROOT / (full.replace(".", "/") + ".py")).is_file()
                out.add(full if found else node.module)
    return out


def forward_reach(starts: tuple[str, ...] = FORWARD) -> set[str]:
    seen: set[str] = set()
    todo = list(starts)
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo += sorted(_imports(name) - seen)
    return seen


def test_the_daily_forward_work_never_reaches_a_locked_door() -> None:
    reach = forward_reach()
    assert {"qb2.advisor.daily", "qb2.advisor.weather_page", "qb2.tools.status_push"} <= reach
    assert "qb2.research.firewall" not in reach
    calls = re.compile(r"\b(?:%s)\.main\b|from qb2\.research\.(?:%s) import main" % (
        "|".join(RUNNERS), "|".join(RUNNERS)))
    callers = [m for m in sorted(reach)
               if calls.search((ROOT / (m.replace(".", "/") + ".py")).read_text(encoding="utf-8"))
               and (ROOT / (m.replace(".", "/") + ".py")).is_file()]
    assert callers == []
    for module in FORWARD:                    # its entry asks for the cap, never for the GO
        tree = ast.parse((ROOT / (module.replace(".", "/") + ".py")).read_text(encoding="utf-8"))
        assert not any(_asks_for_go(c) for c in ast.walk(tree) if isinstance(c, ast.Call))


def test_the_forward_walk_goes_red_when_the_daily_reaches_the_firewall(
        monkeypatch: pytest.MonkeyPatch) -> None:
    real = _imports
    planted = {"qb2.advisor.daily": {"qb2.research.firewall"}}
    monkeypatch.setitem(globals(), "_imports", lambda m: real(m) | planted.get(m, set()))
    assert "qb2.research.firewall" in forward_reach()


def test_the_forward_imports_load_and_run_their_cap_without_a_go(no_go: Path) -> None:
    for module in FORWARD:
        importlib.import_module(module)
    governor.assert_capped(verify=lambda: [], start_watch=False)
    assert not (no_go / "BACKTEST_GO.json").exists()
    assert (timedelta(hours=24)) == backtest_go.FRESH

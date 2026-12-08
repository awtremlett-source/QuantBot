"""QT-37 Part D: every scheduled launch opens no console window, and keeps its output and exit code.

His words (Fri 4 Dec 2026, 19:51 UK): "it keeps opening console line everytime. any way to get it to stop?"
The live proof (no window at 07:00) waits for switch-on: these are code checks.
Red first: docs/reports/QT-37_redfirst_D.txt (before the helper existed, then planted mutants).
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

from qb2.tools import quiet

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ("qb2.tools.record_now", "qb2.tools.status_push")          # QB2-Recorder, QB2-StatusPush
SPAWN = {"run", "Popen", "call", "check_call", "check_output"}
EXTRA = ("qb2/tools/work_door.py",)                                  # the commit hook: named by the box too
KNOWN = {"qb2/tools/quiet.py:run", "qb2/tools/capped.py:launch", "qb2/tools/governor.py:run_capped", "qb2/tools/status_push.py:_run_git",
         "qb2/research/preregister.py:_git", "qb2/tools/work_door.py:_run"}


def _file(module: str) -> Path | None:
    base = ROOT / module.replace(".", "/")
    return next((p for p in (base.with_suffix(".py"), base / "__init__.py") if p.is_file()), None)


def scheduled_modules() -> list[str]:
    """Every qb2 module the two scheduled entry points can import, lazily or not (AST, no import)."""
    seen: dict[str, Path] = {}
    todo = list(ENTRY)
    while todo:
        name = todo.pop()
        if name in seen or (path := _file(name)) is None:
            continue
        seen[name] = path
        pkg = name if path.name == "__init__.py" else name.rpartition(".")[0]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                todo += [a.name for a in node.names if a.name.startswith("qb2")]
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    base = ".".join([*pkg.split(".")[:len(pkg.split(".")) - node.level + 1], *([base] if base else [])])
                if base.startswith("qb2"):
                    todo += [base, *(f"{base}.{a.name}" for a in node.names)]
    return sorted(p.relative_to(ROOT).as_posix() for p in seen.values())


def _quiet(call: ast.Call) -> bool:
    return any(("quiet." in (src := ast.unparse(k.value)) or "no_window()" in src) for k in call.keywords
               if k.arg in (None, "creationflags"))


def launches(rel: str) -> dict[str, bool]:
    """'file:function' -> does every process launch in it carry the helper (a runner parameter
    defaulting to subprocess.X counts as a launch; one defaulting to quiet.run carries it)."""
    out: dict[str, bool] = {}
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        args = [*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs]
        defaults = dict(zip([a.arg for a in args][::-1], [*fn.args.defaults[::-1], *fn.args.kw_defaults[::-1]]))
        runners = {a: ast.unparse(d) for a, d in defaults.items() if d is not None and ast.unparse(d).startswith(("subprocess.", "quiet."))}
        for call in (c for c in ast.walk(fn) if isinstance(c, ast.Call)):
            name = ast.unparse(call.func)
            direct = name.startswith("subprocess.") and name.split(".")[-1] in SPAWN
            via = name in runners
            if direct or via:
                ok = _quiet(call) or (via and runners[name].startswith("quiet."))
                out[f"{rel}:{fn.name}"] = out.get(f"{rel}:{fn.name}", True) and ok
    return out


def test_every_scheduled_launch_carries_the_no_window_helper() -> None:
    found: dict[str, bool] = {}
    for rel in [*scheduled_modules(), *EXTRA]:
        found |= launches(rel)
    assert {k for k, ok in found.items() if not ok} == set()
    assert set(found) == KNOWN, "a launch was added or removed: list it in KNOWN and in the report"


def test_the_scan_goes_red_on_a_plant(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "x.py").write_text("import subprocess\ndef f(run=subprocess.run):\n    subprocess.run(['git'])\n"
                                   "    run(['git'])\n    subprocess.Popen(['a'], **quiet.no_window())\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    assert launches("x.py") == {"x.py:f": False}


def test_the_helper_is_the_no_window_flag_on_windows_and_nothing_elsewhere() -> None:
    assert quiet.no_window("win32") == {"creationflags": 0x08000000}
    assert quiet.no_window("linux") == {} and quiet.no_window("darwin") == {}
    assert quiet.CREATE_NO_WINDOW & 0x00000008 == 0                     # never DETACHED_PROCESS


@pytest.mark.skipif(sys.platform != "win32", reason="the flag exists only on Windows")
def test_a_quiet_child_keeps_its_output_and_its_exit_code(capfd: pytest.CaptureFixture[str]) -> None:
    done = quiet.run([sys.executable, "-c", "import sys; print('child out'); print('child err', file=sys.stderr); sys.exit(3)"])
    seen = capfd.readouterr()
    assert done.returncode == 3 and "child out" in seen.out and "child err" in seen.err
    caught = subprocess.run([sys.executable, "-c", "print('captured')"], capture_output=True, text=True, **quiet.no_window())
    assert caught.returncode == 0 and caught.stdout.strip() == "captured"

"""QT-37 Part F: the switch-on step is built, not run -- its dry run changes nothing.

Every fake here stands in for Windows (schtasks), the time server and the cap; nothing real is called.
Red first: docs/reports/QT-37_redfirst_F.txt (no module, then a planted mutant).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from qb2.advisor import cash, deadman, state
from qb2.tools import clock, switch_on

NOW = datetime(2026, 12, 9, 6, 30, tzinfo=timezone.utc)
GOOD = clock.ClockCheck(True, offset_seconds=0.4, round_trip_seconds=0.05, server="fake")


def _run(tmp: Path, *, apply: bool, words: str = "", seen: clock.ClockCheck = GOOD,
         cap: list[str] | None = None) -> tuple[int, list[str], list[str]]:
    enabled: list[str] = []
    said: list[str] = []

    def enable(name: str) -> str:
        enabled.append(name)
        return f"{name}: enabled"

    code = switch_on.run(apply=apply, words=words, paths=state.Paths.under(tmp), now=NOW,
                         clock_check=lambda: seen, cap_check=lambda: list(cap or []),
                         enable=enable, say=said.append)
    return code, enabled, said


def test_the_dry_run_changes_nothing(tmp_path: Path) -> None:
    paths = state.Paths.under(tmp_path)
    cash.set_hold(paths, words="w", reason=cash.P25, off_since="Mon 7 Dec", now=NOW)
    before = sorted(p.name for p in paths.root.iterdir())
    code, enabled, said = _run(tmp_path, apply=False, words="anything")
    assert code == 0 and enabled == [] and deadman.armed(paths) is None
    assert sorted(p.name for p in paths.root.iterdir()) == before
    assert said[0].startswith("SWITCH ON -- DRY RUN") and any("would re-enable: QB2-Recorder (" in x for x in said)
    assert cash.holding(paths) is not None


def test_apply_enables_only_the_one_task_arms_the_dead_man_and_keeps_hold_cash(tmp_path: Path) -> None:
    paths = state.Paths.under(tmp_path)
    cash.set_hold(paths, words="w", reason=cash.P25, off_since="Mon 7 Dec", now=NOW)
    code, enabled, _ = _run(tmp_path, apply=True, words="GO: switch it back on")
    assert code == 0 and enabled == ["QB2-Recorder"]                    # P26: one run a day, one task
    assert not set(enabled) & set(switch_on.OFF_TASKS)
    armed = deadman.armed(paths)
    assert armed is not None and armed["words"] == "GO: switch it back on" and armed["armed_at"] == "2026-12-09T06:30:00+00:00"
    assert cash.holding(paths) is not None                               # never cleared here


def test_apply_without_his_words_or_with_a_failed_check_changes_nothing(tmp_path: Path) -> None:
    bad_clock = clock.ClockCheck(True, offset_seconds=42.0, round_trip_seconds=0.05)
    for kwargs in ({"words": "  "}, {"words": "GO", "seen": bad_clock}, {"words": "GO", "cap": ["not capped"]},
                   {"words": "GO", "seen": clock.ClockCheck(False, error="no server")}):
        code, enabled, said = _run(tmp_path, apply=True, **kwargs)
        assert code == 2 and enabled == [] and any(x.startswith("REFUSED") for x in said), kwargs
    assert deadman.armed(state.Paths.under(tmp_path)) is None


def test_a_task_windows_refused_to_enable_never_arms_the_dead_man(tmp_path: Path) -> None:
    code = switch_on.run(apply=True, words="GO", paths=state.Paths.under(tmp_path), now=NOW,
                         clock_check=lambda: GOOD, cap_check=lambda: [],
                         enable=lambda name: f"{name}: NOT enabled -- Access is denied.", say=lambda s: None)
    assert code == 2 and deadman.armed(state.Paths.under(tmp_path)) is None


def test_nothing_in_switch_on_names_a_v1_task_in_a_command() -> None:
    src = Path(switch_on.__file__).read_text(encoding="utf-8")
    assert '"/ENABLE"' in src and "/DISABLE" not in src and "/DELETE" not in src and "Unregister" not in src
    assert "clear_hold" not in src                                       # HOLD-CASH: his words only

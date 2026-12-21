"""QT-29 F (QT-27/28 PROPOSE 5): research runners stay clear of the scheduled run. Offline, a fake clock.

``python -m qb2.tools.capped --clear-of-schedule -- <runner>`` waits before it starts until no run is going
and the one scheduled start (10:20 UK on weekdays since QT-38, P26) is not due within 15 minutes.
Default OFF: the daily run itself goes through capped and must never wait for its own run.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from qb2.tools import capped, run_window

UK = ZoneInfo("Europe/London")
THU = datetime(2026, 10, 29, 10, 10, tzinfo=UK)                 # the 10:20 run is 10 minutes away


class Clock:
    """A fake clock that moves only when slept on."""

    def __init__(self, start: datetime) -> None:
        self.now, self.slept = start, 0.0

    def __call__(self) -> datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)
        self.slept += seconds


def log_dir(tmp: Path, *starts: datetime) -> Path:
    """Finished recorder logs, one per start."""
    for s in starts:
        (tmp / f"run-{s:%Y-%m-%dT%H%M%S}.log").write_text(
            f"==== run started {s.isoformat()}\n==== run finished exit=0 at {s.isoformat()}\n", encoding="utf-8")
    return tmp


@pytest.mark.parametrize(("at", "why"), [
    (datetime(2026, 10, 29, 10, 10, tzinfo=UK), "10:20 UK"),
    (datetime(2026, 7, 1, 10, 5, tzinfo=UK), "10:20 UK"),       # summer time: 10:20 on the wall clock still
])
def test_a_scheduled_start_within_15_minutes_holds_heavy_work(tmp_path: Path, at: datetime, why: str) -> None:
    logs = log_dir(tmp_path)
    assert why in str(run_window.busy(at, logs, run_window.MARGIN))
    assert run_window.busy(at, logs) is None                    # without the margin: as before
    assert run_window.busy(at - timedelta(minutes=15), logs, run_window.MARGIN) is None


def test_a_weekend_and_the_retired_tasks_times_hold_nothing(tmp_path: Path) -> None:
    for at in (datetime(2026, 10, 31, 10, 10, tzinfo=UK), datetime(2026, 10, 29, 7, 20, tzinfo=UK),
               datetime(2026, 10, 29, 8, 40, tzinfo=UK)):       # Saturday; v1's 07:30; the hourly push's 08:50
        assert run_window.busy(at, log_dir(tmp_path), run_window.MARGIN) is None


def test_with_the_flag_the_runner_starts_only_once_clear(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clock, logs = Clock(THU), log_dir(tmp_path)
    started: list[tuple[datetime, list[str]]] = []

    def launch(cmd: Sequence[str], **_: object) -> int:
        started.append((clock(), list(cmd)))
        return 0

    monkeypatch.setattr(capped, "launch", launch)
    monkeypatch.setattr(capped, "log", lambda line: None)

    def wait(**kw: object) -> float:
        return run_window.wait_clear(now=clock, sleep=clock.sleep, log_dir=logs, say=lambda s: None,
                                     margin=kw["margin"])              # type: ignore[arg-type]

    # 10:20's run (its log, below, shows it started and finished): clear once 10:20 has passed
    (logs / "run-2026-10-29T102000.log").write_text("==== run started 2026-10-29T10:20:00+00:00\n"
                                                    "==== run finished exit=0\n", encoding="utf-8")
    assert capped.main(["--clear-of-schedule", "--", "python", "-m", "qb2.research.cm_run"], wait=wait) == 0
    when, cmd = started[0]
    assert cmd == ["python", "-m", "qb2.research.cm_run"] and when >= datetime(2026, 10, 29, 10, 20, tzinfo=UK)
    assert run_window.busy(when, logs, run_window.MARGIN) is None and clock.slept > 0


def test_without_the_flag_nothing_waits_the_recorder_never_waits_for_itself(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[list[str]] = []

    def launch(cmd: Sequence[str], **_: object) -> int:
        started.append(list(cmd))
        return 0

    monkeypatch.setattr(capped, "launch", launch)

    def never(**_: object) -> float:
        raise AssertionError("waited without --clear-of-schedule")

    assert capped.main(["--", "pythonw", "-m", "qb2.tools.record_now"], wait=never) == 0
    assert started == [["pythonw", "-m", "qb2.tools.record_now"]]

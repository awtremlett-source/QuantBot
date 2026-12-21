"""QT-27 rule 0.3: heavy research never starts in the scheduled daily run's way (one a day since QT-38)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from qb2.tools import run_window

UTC = timezone.utc                       # UK = UTC on 28 Oct 2026 (clocks went back on the 25th)


def _log(folder: Path, start: datetime, finished: bool = True) -> None:
    lines = [f"==== run started {start.isoformat(timespec='seconds')}", "  recorder: 226 names"]
    if finished:
        lines.append(f"==== run finished exit=0 at {(start + timedelta(minutes=3)).isoformat()}")
    (folder / f"run-{start:%Y-%m-%dT%H%M%S}.log").write_text("\n".join(lines), encoding="utf-8")


def test_the_three_minutes_before_the_one_start_are_busy(tmp_path: Path) -> None:
    assert run_window.busy(datetime(2026, 10, 28, 10, 16, tzinfo=UTC), tmp_path) is None
    why = run_window.busy(datetime(2026, 10, 28, 10, 17, tzinfo=UTC), tmp_path)
    assert why is not None and "10:20" in why
    for hour in (7, 11, 20):                                    # QT-38: the hourly starts are gone
        assert run_window.busy(datetime(2026, 10, 28, hour, 0, tzinfo=UTC), tmp_path) is None


def test_a_run_without_its_finished_line_is_waited_out(tmp_path: Path) -> None:
    _log(tmp_path, datetime(2026, 10, 28, 10, 20, 2, tzinfo=UTC), finished=False)
    why = run_window.busy(datetime(2026, 10, 28, 10, 40, tzinfo=UTC), tmp_path)
    assert why is not None and "finished" in why
    _log(tmp_path, datetime(2026, 10, 28, 10, 20, 2, tzinfo=UTC), finished=True)
    assert run_window.busy(datetime(2026, 10, 28, 10, 40, tzinfo=UTC), tmp_path) is None


def test_a_late_run_after_switch_on_is_waited_out(tmp_path: Path) -> None:
    _log(tmp_path, datetime(2026, 10, 28, 18, 11, 59, tzinfo=UTC), finished=False)
    assert run_window.busy(datetime(2026, 10, 28, 18, 30, tzinfo=UTC), tmp_path) is not None


def test_the_first_quarter_after_1020_is_busy_until_the_run_has_started(tmp_path: Path) -> None:
    assert run_window.busy(datetime(2026, 10, 28, 10, 21, tzinfo=UTC), tmp_path) is not None
    assert run_window.busy(datetime(2026, 10, 28, 10, 36, tzinfo=UTC), tmp_path) is None
    _log(tmp_path, datetime(2026, 10, 28, 10, 20, 2, tzinfo=UTC))
    assert run_window.busy(datetime(2026, 10, 28, 10, 24, tzinfo=UTC), tmp_path) is None


def test_weekends_are_clear_and_a_dead_log_does_not_block_for_ever(tmp_path: Path) -> None:
    assert run_window.busy(datetime(2026, 10, 31, 10, 18, tzinfo=UTC), tmp_path) is None      # Saturday
    _log(tmp_path, datetime(2026, 10, 28, 15, 0, 2, tzinfo=UTC), finished=False)              # killed run
    assert run_window.busy(datetime(2026, 10, 28, 21, 30, tzinfo=UTC), tmp_path) is None


def test_wait_clear_waits_until_the_run_has_finished(tmp_path: Path) -> None:
    _log(tmp_path, datetime(2026, 10, 28, 12, 0, 2, tzinfo=UTC), finished=False)
    clock = [datetime(2026, 10, 28, 12, 1, tzinfo=UTC)]
    said: list[str] = []

    def sleep(seconds: float) -> None:
        clock[0] += timedelta(seconds=seconds)
        if clock[0] >= datetime(2026, 10, 28, 12, 4, tzinfo=UTC):
            _log(tmp_path, datetime(2026, 10, 28, 12, 0, 2, tzinfo=UTC), finished=True)

    waited = run_window.wait_clear(say=said.append, log_dir=tmp_path, now=lambda: clock[0], sleep=sleep)
    assert waited > 0 and clock[0] >= datetime(2026, 10, 28, 12, 4, tzinfo=UTC) and said

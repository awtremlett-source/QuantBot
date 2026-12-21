"""QT-38 C3 (P26.5): the gentler dead-man switch -- 1 missed working day alerts, 3 in a row take the paper money out.

A working day counts as run if a daily run STARTED on that UK day and reached its finish line with the advisor
step completed (warnings are fine; a crash is not), and it is judged only once it is over, at midnight UK.
Offline: tmp logs, a tmp store (test_qt23_advisor's helpers). Red first: docs/reports/QT-38_redfirst_C.txt.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from qb2.advisor import cash, deadman, state
from qb2.tools import record_now
from tests.qb2.test_qt23_advisor import DAYS, _run, at

UTC = timezone.utc
CLOSES = [100.0, 100.0, 100.0, 96.0, 95.0, 99.0, 98.0, 97.0, 96.0]


def log(folder: Path, started: datetime, code: int | None = 0, *, advisor: bool = True) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    body = f"==== run started {started.isoformat(timespec='seconds')}\n"
    body += f"{deadman.DONE_LINE}\n" if advisor else "  ADVISOR STOPPED\n"
    body += "" if code is None else f"==== run finished exit={code} at {started + timedelta(minutes=5)}\n"
    (folder / f"run-{started:%Y-%m-%dT%H%M%S}.log").write_text(body, encoding="utf-8")


def ran_on(folder: Path, *days: int) -> None:
    for i in days:
        log(folder, at(DAYS[i], 10))


def world(tmp: Path, monkeypatch: pytest.MonkeyPatch, *, arm: bool = True) -> state.Paths:
    """Bought at Tuesday DAYS[1]'s open, armed that night, processed through Wednesday DAYS[2]."""
    monkeypatch.setattr(deadman, "RUNS", tmp / "runs")
    monkeypatch.setattr(deadman, "_confirmed", lambda paths: lambda s, close: True)
    (tmp / "runs").mkdir()
    _run(tmp, CLOSES[:1], DAYS[0], at(DAYS[0], 19), first=True)
    _run(tmp, CLOSES[:3], DAYS[2], at(DAYS[2], 21))
    paths = state.Paths.under(tmp)
    if arm:
        deadman.arm(paths, at(DAYS[1], 21), "test")
    return paths


def through(tmp: Path, k: int) -> list[str]:
    """The daily job on the morning of DAYS[k + 1], with every close through DAYS[k] in the store."""
    return _run(tmp, CLOSES[:k + 1], DAYS[k], at(DAYS[k + 1], 10))


def test_one_missed_day_is_an_alert_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = world(tmp_path, monkeypatch)
    ran_on(tmp_path / "runs", 2)                                         # nothing on Thursday DAYS[3]
    lines = through(tmp_path, 3)
    said = [x for x in lines if x.startswith("dead-man")]
    assert len(said) == 1 and "1 working day missed" in said[0] and "alert only" in said[0]
    assert not cash.exits(paths).is_file()
    assert "alert only" in paths.page.read_text(encoding="utf-8")


def test_two_missed_days_are_still_an_alert_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = world(tmp_path, monkeypatch)
    ran_on(tmp_path / "runs", 2)
    lines = through(tmp_path, 4)
    assert any("2 working days missed" in x for x in lines) and not cash.exits(paths).is_file()


def test_three_in_a_row_take_the_paper_money_out_at_the_next_confirmed_close(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = world(tmp_path, monkeypatch)
    ran_on(tmp_path / "runs", 2)                                         # DAYS[3], [4], [5] all missed
    lines = through(tmp_path, 5)
    assert any("waits for the next CONFIRMED close" in x for x in lines) and not cash.exits(paths).is_file()
    ran_on(tmp_path / "runs", 6)                                         # the PC came back on DAYS[6]
    through(tmp_path, 6)
    out = state.rows(cash.exits(paths))
    assert [(r["close_of"], r["kind"]) for r in out] == [(str(DAYS[6]), "dead-man")]
    assert all(str(DAYS[i]) in out[0]["reason"] for i in (3, 5))
    days = {r["session"]: r["held"] for r in state.rows(paths.log("days"))}
    assert days[str(DAYS[6])] is True


def test_missed_days_with_a_run_between_never_add_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = world(tmp_path, monkeypatch)
    ran_on(tmp_path / "runs", 2, 4, 6)                                   # DAYS[3], [5] and [7] missed
    for k in range(3, 8):
        through(tmp_path, k)
    assert not cash.exits(paths).is_file()


def test_a_late_run_after_midnight_repairs_nothing_but_breaks_the_streak_for_its_own_day(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    world(tmp_path, monkeypatch)
    runs = tmp_path / "runs"
    ran_on(runs, 2)
    log(runs, at(DAYS[4], 0) + timedelta(minutes=20))                    # 00:20 on DAYS[4]: DAYS[4]'s run
    since = at(DAYS[1], 21)
    assert deadman.missed(at(DAYS[5], 9), since, deadman.good_runs(runs, at(DAYS[5], 9))) == [DAYS[3]]


def test_any_hour_counts_and_a_run_with_warnings_counts_a_crash_does_not(tmp_path: Path) -> None:
    now = at(DAYS[9], 10)
    log(tmp_path, at(DAYS[2], 23))                                       # 23:00: any time that UK day
    log(tmp_path, at(DAYS[3], 10), 1)                                    # finished with warnings
    log(tmp_path, at(DAYS[4], 10), None)                                 # crashed: no finish line
    log(tmp_path, at(DAYS[5], 10), 0, advisor=False)                     # finished, its advisor step did not
    assert deadman.good_runs(tmp_path, now) == {DAYS[2], DAYS[3]}


def test_a_day_is_judged_only_once_it_is_over_at_midnight_uk(tmp_path: Path) -> None:
    since = at(DAYS[1], 21)
    assert deadman.missed(at(DAYS[2], 23), since, set()) == []
    assert deadman.missed(at(DAYS[3], 0) + timedelta(minutes=1), since, set()) == [DAYS[2]]


def test_a_run_going_over_midnight_leaves_its_own_day_unjudged(tmp_path: Path) -> None:
    log(tmp_path, at(DAYS[2], 23), None)
    assert deadman.good_runs(tmp_path, at(DAYS[3], 0) + timedelta(minutes=5)) == {DAYS[2]}
    assert deadman.good_runs(tmp_path, at(DAYS[3], 9)) == set()          # hours later: it was killed


def test_disarmed_nothing_happens(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = world(tmp_path, monkeypatch, arm=False)
    lines = through(tmp_path, 6)
    assert not cash.exits(paths).is_file() and not any(x.startswith("dead-man") for x in lines)


def test_weekends_and_uk_and_us_market_holidays_are_never_missed() -> None:
    assert not deadman.working_day(date(2025, 4, 18))                   # Good Friday: both shut
    assert not deadman.working_day(date(2025, 4, 21))                   # Easter Monday: London shut
    assert not deadman.working_day(date(2025, 1, 20))                   # Martin Luther King Day: New York shut
    assert deadman.working_day(date(2025, 4, 22))
    since, now = datetime(2025, 4, 17, 21, tzinfo=UTC), datetime(2025, 4, 22, 6, tzinfo=UTC)
    assert deadman.missed(now, since, set()) == []                      # Fri, Sat, Sun, Mon: none counts
    # a holiday inside a streak neither counts nor breaks it: Thu 17, Tue 22 and Wed 23 April are 3 in a row
    since, now = datetime(2025, 4, 16, 21, tzinfo=UTC), datetime(2025, 4, 24, 6, tzinfo=UTC)
    gone = deadman.missed(now, since, set())
    assert gone == [date(2025, 4, 17), date(2025, 4, 22), date(2025, 4, 23)] and deadman.streak(gone, now, since) == gone


def test_only_whole_days_after_arming_inside_the_log_rotation_count() -> None:
    assert deadman.RUNS == record_now.LOG_DIR
    assert deadman.LOOKBACK_DAYS < record_now.LOG_KEEP_DAYS
    since, now = datetime(2025, 3, 4, 9, tzinfo=UTC), datetime(2025, 3, 6, 19, 59, tzinfo=UTC)
    assert deadman.missed(now, since, set()) == [date(2025, 3, 5)]      # Tue began before; Thu not over
    long_ago = datetime(2025, 1, 6, 9, tzinfo=UTC)
    assert min(deadman.missed(now, long_ago, set())) >= (now - timedelta(days=deadman.LOOKBACK_DAYS)).date()

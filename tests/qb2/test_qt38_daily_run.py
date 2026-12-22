"""QT-38 C1, C2, C5 (P26.3): ONE hidden run a day, 10:20 UK, and nothing intraday.

Offline: every step is a fake; the scheduled task is never touched. Red first: docs/reports/QT-38_redfirst_C.txt.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from qb2.advisor import deadman
from qb2.data import earnings_step
from qb2.data.front_door import WriterLock
from qb2.ideas import run as ideas
from qb2.ingest import close_feeds, recorder
from qb2.tools import daily_run, governor, record_now, run_times, status_push, switch_on

UTC = timezone.utc
NOW = datetime(2026, 12, 22, 10, 20, tzinfo=UTC)


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every outside thing replaced; returns the order the steps ran in."""
    calls: list[str] = []

    def after(now: datetime, *, advisor: Any, **_: object) -> str:
        calls.append("daily store")
        return "Daily store: fresh · Earnings: fresh · " + str(advisor(now, None))

    def advise(now: datetime, root: object, paths: object) -> str:
        calls.append("advisor")
        return "Advisor: holding"

    def push(argv: object = None) -> int:
        calls.append("status push")
        return 0

    def payouts(*a: object, **k: object) -> str:
        calls.append("payouts")
        return "Payouts: refreshed"

    def paper_ideas(*a: object, **k: object) -> list[str]:
        calls.append("ideas")
        return ["nothing to do today"]

    monkeypatch.setattr(governor, "run_capped", lambda module, argv=None: None)
    monkeypatch.setattr(record_now, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(record_now, "RECORDER_LOCK", tmp_path / "recorder.lock")
    monkeypatch.setattr(close_feeds, "gather", lambda *a, **k: calls.append("second prices"))
    monkeypatch.setattr(earnings_step, "after_daily", after)
    monkeypatch.setattr(earnings_step, "advise", advise)
    monkeypatch.setattr(status_push, "main", push)
    monkeypatch.setattr(ideas, "refresh", payouts)
    monkeypatch.setattr(ideas, "step", paper_ideas)
    monkeypatch.setattr(recorder, "capture_incremental", lambda *a, **k: pytest.fail("intraday recording ran"))
    return calls


def _log(tmp: Path) -> str:
    return sorted((tmp / "logs").glob("run-*.log"))[-1].read_text(encoding="utf-8")


def test_one_run_does_the_whole_day_in_order_and_finishes(tmp_path: Path, world: list[str]) -> None:
    assert daily_run.main([]) == 0
    assert world == ["second prices", "payouts", "daily store", "advisor", "ideas", "status push"]
    text = _log(tmp_path)
    lines = text.splitlines()
    assert lines[0].startswith("==== run started ") and lines[-1].startswith("==== run finished exit=0")
    assert deadman.DONE_LINE in lines and re.search(r"took \d+\.\d min \(target under 30\)", text)
    day = datetime.fromisoformat(lines[0].split()[-1]).astimezone(deadman.UK).date()
    assert deadman.good_runs(tmp_path / "logs", datetime.now(UTC)) == {day}       # the switch reads it as run


def test_a_red_advisor_line_is_a_warning_and_still_counts_as_run(
        tmp_path: Path, world: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    def red(*a: object) -> str:
        raise earnings_step.RedLines("advisor: RED: held back: VWRL.L not delivered yet")
    monkeypatch.setattr(earnings_step, "advise", red)
    assert daily_run.main([]) == 1
    assert deadman.DONE_LINE in _log(tmp_path) and "RED: held back" in _log(tmp_path) and world[-1] == "status push"


def test_an_advisor_that_stopped_is_not_a_run_but_the_page_is_still_pushed(
        tmp_path: Path, world: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    def stopped(*a: object) -> str:
        raise RuntimeError("ADVISOR STOPPED: planted")
    monkeypatch.setattr(earnings_step, "advise", stopped)
    assert daily_run.main([]) == 1
    assert deadman.DONE_LINE not in _log(tmp_path) and "ADVISOR STOPPED: planted" in _log(tmp_path)
    assert world[-1] == "status push" and deadman.good_runs(tmp_path / "logs", datetime.now(UTC)) == set()


def test_a_red_or_broken_idea_is_a_warning_and_the_day_still_counts(
        tmp_path: Path, world: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ideas, "step", lambda *a, **k: ["RED: ideas: planted"])
    assert daily_run.main([]) == 1
    assert "! RED: ideas: planted" in _log(tmp_path) and deadman.DONE_LINE in _log(tmp_path)

    def boom(*a: object, **k: object) -> str:
        raise OSError("planted")
    monkeypatch.setattr(ideas, "step", boom)
    monkeypatch.setattr(ideas, "refresh", boom)
    assert daily_run.main([]) == 1 and world[-1] == "status push"
    assert "advisor" in world[-3:]                                    # a payout fault never stops the advisor


@pytest.mark.parametrize("broken", ["gather", "push"])
def test_a_broken_price_check_or_push_never_stops_the_rest(
        tmp_path: Path, world: list[str], monkeypatch: pytest.MonkeyPatch, broken: str) -> None:
    def boom(*a: object, **k: object) -> int:
        raise OSError("no route")
    monkeypatch.setattr(*((close_feeds, "gather") if broken == "gather" else (status_push, "main")), boom)
    assert daily_run.main([]) == 1
    assert deadman.DONE_LINE in _log(tmp_path) and "OSError: no route" in _log(tmp_path)
    assert _log(tmp_path).splitlines()[-1].startswith("==== run finished exit=1")


def test_a_second_run_while_one_is_going_stands_down_and_does_not_count(tmp_path: Path, world: list[str]) -> None:
    with WriterLock(tmp_path / "recorder.lock"):
        assert daily_run.main([]) == 0
    assert world == [] and "standing down" in _log(tmp_path)
    assert deadman.good_runs(tmp_path / "logs", datetime.now(UTC)) == set()


def test_the_daily_run_names_no_intraday_or_delay_step() -> None:
    source = Path(daily_run.__file__).read_text(encoding="utf-8")
    for word in ("capture_incremental", "take_samples", "run_if_due", "around_clean", "poll_series", "news_record"):
        assert word not in source, word


# ------------------------------------------------------------------ the schedule and the page

def test_the_schedule_is_one_weekday_start_at_1020(tmp_path: Path) -> None:
    from qb2.tools import run_window
    assert (run_times.RUN_AT.hour, run_times.RUN_AT.minute) == (10, 20)
    assert [f"{s:%H:%M}" for s in run_window.starts(date(2026, 12, 22))] == ["10:20"]
    assert run_window.starts(date(2026, 12, 26)) == []                   # a Saturday


def _page(tmp: Path, *starts: datetime, now: datetime) -> str:
    folder = tmp / "logs"
    folder.mkdir(exist_ok=True)
    for s in starts:
        (folder / f"run-{s:%Y-%m-%dT%H%M%S}.log").write_text(
            f"==== run started {s.isoformat()}\n{deadman.DONE_LINE}\n==== run finished exit=0 at {s.isoformat()}\n",
            encoding="utf-8")
    return status_push.build_status(folder, now, clean_root=tmp)


def test_the_page_says_one_run_a_day_and_never_red_for_what_ended(tmp_path: Path) -> None:
    text = _page(tmp_path, NOW, now=NOW.replace(hour=15))
    assert "Daily runs today (UK): 10:20" in text and "one run a day" in text.lower()
    for gone in ("Missed runs", "Missed hours", "DRIFT", "OFF THE HOUR", "Clean store:", "T212 London freshness",
                 "Cross-check", "Status pushes", "Counted today"):
        assert gone not in text, gone
    assert "RED" not in "\n".join(x for x in text.splitlines() if not x.startswith(("- Daily store", "- Earnings")))


def test_a_weekday_without_its_run_yet_is_said_not_red(tmp_path: Path) -> None:
    text = _page(tmp_path, now=NOW.replace(hour=15))
    line = next(x for x in text.splitlines() if x.startswith("- Daily runs today"))
    assert "none yet" in line and "RED" not in line


def test_the_page_says_when_it_was_written_by_a_run_still_going(tmp_path: Path) -> None:
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "run-2026-12-22T102000.log").write_text(
        f"==== run started {NOW.isoformat()}\n{deadman.DONE_LINE}\n", encoding="utf-8")
    text = _page(tmp_path, now=NOW.replace(minute=30))
    assert "advisor step completed" in text and "this page is its last step" in text


def test_switch_on_turns_on_the_one_task_only() -> None:
    assert switch_on.TASKS == ("QB2-Recorder",)
    assert set(switch_on.OFF_TASKS) == {"QB2-StatusPush", "QuantBot-Daily", "QuantBot-Monthly"}

"""QT-37 (P25): the paper money comes out -- a sale at a close, HOLD-CASH, the dead-man switch.

His words (Fri 4 Dec 2026, UK): 23:31 "That being said, if the checker goes offline, its best if we take
out the paper trades we put in." 23:32 "well yes? just for that we are turning everything off for the
moment of change, lets take our paper money out."
Offline: a tmp clean store and tmp advisor files (tests/qb2/test_qt23_advisor.py's helpers). Red first:
docs/reports/QT-37_redfirst_B.txt (no code, then planted mutants).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from qb2.advisor import cash, daily, deadman, engine, scorecard, state
from qb2.execution.safety import Blocked
from qb2.guard import stops
from qb2.tools import clear_pause, record_now
from tests.qb2.test_qt23_advisor import CLOSES, DAYS, OPENS, VWRL, WEEK, _ctx, _run, at, frame

UTC = timezone.utc
WORDS = "well yes? just for that we are turning everything off for the moment of change, lets take our paper money out."


# ------------------------------------------------------------- the sale at a close (B2)

def _value(book: list[scorecard.Fill], k: int) -> dict[float, float]:
    bars = frame(WEEK, OPENS, CLOSES)
    return scorecard.day(bars, WEEK, book, np.zeros(len(WEEK)), VWRL, k).value


def test_a_sale_at_a_close_is_held_through_it_then_flat_cash_and_earns_no_gap() -> None:
    bought = scorecard.Fill(WEEK[0], scorecard.BUY, "x")
    out = [bought, scorecard.Fill(WEEK[1], scorecard.SELL, "y", at_close=True)]
    held_only = _value([bought], 1)                                      # marked as if sold at Tuesday's close
    assert list(scorecard.held_path(WEEK, out)) == [1.0, 1.0, 0.0, 0.0, 0.0]
    for k in (1, 2, 4):                                                  # the same pounds, at 1x and at 2x
        assert _value(out, k) == pytest.approx(held_only, abs=1e-9)
    at_open = _value([bought, scorecard.Fill(WEEK[2], scorecard.SELL, "z")], 2)   # Wednesday's open: 101.0
    assert at_open[1.0] < held_only[1.0]                                 # the 102 -> 101 gap is NOT earned
    assert held_only[2.0] < held_only[1.0]                               # 2x costs below 1x


def test_an_exit_row_is_read_as_a_sale_at_that_close_once_its_session_is_in() -> None:
    rows = [{"action": "BUY", "allowed": True, "at": "2025-03-02T20:00:00+00:00"},
            {"action": "SELL", "allowed": True, "at": "2025-03-20T06:00:00+00:00", "close_of": "2025-03-04"}]
    assert scorecard.as_if(rows, WEEK) == [scorecard.Fill(WEEK[0], "BUY", rows[0]["at"]),
                                           scorecard.Fill(WEEK[1], "SELL", rows[1]["at"], at_close=True)]
    assert scorecard.as_if(rows, WEEK[:1]) == [scorecard.Fill(WEEK[0], "BUY", rows[0]["at"])]   # not yet in


# ----------------------------------------------------------- HOLD-CASH (B3) and switch_off

def _bought(tmp: Path, closes: list[float], through: int) -> state.Paths:
    _run(tmp, closes[:1], DAYS[0], at(DAYS[0], 19), first=True)          # BUY, fills Tuesday's open
    _run(tmp, closes[:through + 1], DAYS[through], at(DAYS[through], 19))
    return state.Paths.under(tmp)


def _switch_off(paths: state.Paths, closes: list[float], session: int, now: datetime) -> list[str]:
    days = dict(zip(DAYS[:len(closes)], closes, strict=True))
    written = [date.fromisoformat(r["session"]) for r in state.rows(paths.log("days"))]
    return cash.switch_off(paths, DAYS[session], words=WORDS, off_since="Mon 7 Dec 07:29 UK", now=now,
                           closes=days, confirmed={DAYS[session]: "CONFIRMED"}, written_through=max(written))


def test_hold_cash_stops_r6_and_clearing_restores_it(tmp_path: Path) -> None:
    closes = [100.0, 100.0, 100.0, 95.0, 99.0, 104.6, 105.0, 106.0]
    paths = _bought(tmp_path, closes, 2)
    _switch_off(paths, closes[:4], 3, at(DAYS[3], 20))                   # sold at Thursday's close, 95
    lines = _run(tmp_path, closes[:7], DAYS[6], at(DAYS[6], 19))
    assert daily.advisor_stop(stops.Ledger(paths.stops)) is None         # the stop closed at that close
    days = {r["session"]: r for r in state.rows(paths.log("days"))}
    assert days[str(DAYS[3])]["held"] and not days[str(DAYS[4])]["held"]
    assert days[str(DAYS[3])]["value_1x"] == days[str(DAYS[6])]["value_1x"]     # cash at 0%
    rebuy = [s for s in state.rows(paths.log("suggestions")) if s["kind"] == "re-buy"]
    assert rebuy and not any(s["allowed"] for s in rebuy)               # 104.6 >= 95 x 1.10: R6 refused
    assert "HOLD-CASH" in rebuy[0]["refusals"][-1]
    assert "reconciled: OK" in lines and "HOLD-CASH" in paths.page.read_text(encoding="utf-8")
    assert clear_pause.main(["--hold-cash", "--words", "GO: buy back"], advisor=paths) == 0
    _run(tmp_path, closes, DAYS[7], at(DAYS[7], 19))                    # 106 >= 104.5: R6 fires again
    allowed = [s for s in state.rows(paths.log("suggestions")) if s["kind"] == "re-buy" and s["allowed"]]
    assert [s["session"] for s in allowed] == [str(DAYS[7])]
    assert state.rows(cash.holds(paths))[-1]["words"] == "GO: buy back"


def test_hold_cash_refuses_every_buy_at_the_one_door_the_weekly_review_too(tmp_path: Path) -> None:
    paths = state.Paths.under(tmp_path)
    cash.set_hold(paths, words=WORDS, reason=cash.P25, off_since="Mon 7 Dec", now=at(DAYS[0], 6))
    row = engine.issue(paths, _ctx(), action="BUY", kind="weekly", reason="r", stop=None, now=at(DAYS[0], 7))
    assert not row["allowed"] and row["refusals"][-1].startswith("HOLD-CASH")
    sell = engine.issue(paths, _ctx(), action="SELL", kind="urgent-exit", reason="r", stop=None, now=at(DAYS[0], 7))
    assert not any("HOLD-CASH" in r for r in sell["refusals"])                # a SELL is never held back


def test_only_his_words_clear_hold_cash(tmp_path: Path) -> None:
    paths = state.Paths.under(tmp_path)
    assert clear_pause.main(["--hold-cash", "--words", "x"], advisor=paths) == 1        # nothing set
    cash.set_hold(paths, words=WORDS, reason=cash.P25, off_since="Mon 7 Dec", now=at(DAYS[0], 6))
    assert clear_pause.main(["--hold-cash", "--words", "   "], advisor=paths) == 1      # no words
    assert cash.holding(paths) is not None
    with pytest.raises(SystemExit):
        clear_pause.main(["--hold-cash"], advisor=paths)                                # --words required


def test_switch_off_refuses_an_unconfirmed_missing_written_or_repeated_close(tmp_path: Path) -> None:
    closes = [100.0, 100.0, 100.0, 95.0]
    paths = _bought(tmp_path, closes, 2)
    days, now = dict(zip(DAYS[:4], closes, strict=True)), at(DAYS[3], 20)
    kw = {"words": WORDS, "off_since": "Mon", "now": now, "closes": days, "written_through": DAYS[2]}
    for session, status in ((DAYS[3], "UNCONFIRMED"), (DAYS[4], "CONFIRMED"), (DAYS[2], "CONFIRMED")):
        with pytest.raises(Blocked):
            cash.switch_off(paths, session, confirmed={session: status}, **kw)   # type: ignore[arg-type]
    assert not cash.exits(paths).is_file() and cash.holding(paths) is None
    cash.switch_off(paths, DAYS[3], confirmed={DAYS[3]: "CONFIRMED"}, **kw)      # type: ignore[arg-type]
    with pytest.raises(Blocked):                                         # never twice; and now in cash
        cash.switch_off(paths, DAYS[3], confirmed={DAYS[3]: "CONFIRMED"}, **kw)  # type: ignore[arg-type]


# --------------------------------------------------------------------- the dead-man (E)

def _log(folder: Path, started: datetime, code: int | None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    end = "" if code is None else f"==== run finished exit={code} at {started + timedelta(minutes=5)}\n"
    (folder / f"run-{started:%Y-%m-%dT%H%M%S}.log").write_text(
        f"==== run started {started.isoformat(timespec='seconds')}\n  ...\n{end}", encoding="utf-8")


def _deadman(tmp: Path, monkeypatch: pytest.MonkeyPatch, *, ran: list[int], arm: bool = True,
             hold: bool = False) -> state.Paths:
    """Bought Tuesday; armed Tuesday night; runs on the DAYS indexed by ``ran``; daily through Wednesday,
    then the evening of the next Monday (DAYS[5]) through Monday's close."""
    closes = [100.0, 100.0, 100.0, 96.0, 95.0, 99.0, 104.6, 105.0]
    monkeypatch.setattr(deadman, "RUNS", tmp / "runs")
    monkeypatch.setattr(deadman, "_confirmed", lambda paths: lambda s, close: True)
    for i in ran:
        _log(tmp / "runs", at(DAYS[i], 10), 0)
    paths = _bought(tmp, closes, 2)
    if arm:
        deadman.arm(paths, at(DAYS[1], 21), "test")
    if hold:
        cash.set_hold(paths, words=WORDS, reason=cash.P25, off_since="test", now=at(DAYS[1], 22))
    _run(tmp, closes[:6], DAYS[5], at(DAYS[5], 19))
    _run(tmp, closes, DAYS[7], at(DAYS[7], 19))
    return paths


def test_a_missed_weekday_exits_to_cash_at_the_next_confirmed_close(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = _deadman(tmp_path, monkeypatch, ran=[2, 4, 5])               # Thursday DAYS[3]: no run at all
    out = state.rows(cash.exits(paths))
    assert [(r["close_of"], r["reason"], r["kind"]) for r in out] == [(str(DAYS[4]), f"dead-man: missed {DAYS[3]}", "dead-man")]
    days = {r["session"]: r for r in state.rows(paths.log("days"))}
    assert days[str(DAYS[4])]["held"] and not days[str(DAYS[5])]["held"]
    rebuy = [s for s in state.rows(paths.log("suggestions")) if s["kind"] == "re-buy" and s["allowed"]]
    assert [s["session"] for s in rebuy] == [str(DAYS[6])]               # 104.6 >= 95 x 1.10: the normal rule


def test_a_failed_or_unfinished_run_is_no_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _log(tmp_path / "runs", at(DAYS[3], 9), 1)
    _log(tmp_path / "runs", at(DAYS[3], 11), None)
    paths = _deadman(tmp_path, monkeypatch, ran=[2, 4, 5])
    assert [r["close_of"] for r in state.rows(cash.exits(paths))] == [str(DAYS[4])]


def test_the_weekend_is_never_missed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = _deadman(tmp_path, monkeypatch, ran=[2, 3, 4, 5, 6, 7])
    assert not cash.exits(paths).is_file()


def test_disarmed_nothing_happens(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = _deadman(tmp_path, monkeypatch, ran=[2], arm=False)
    assert not cash.exits(paths).is_file() and deadman.armed(paths) is None


def test_hold_cash_means_no_buy_back_after_a_dead_man_exit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = _deadman(tmp_path, monkeypatch, ran=[2, 4, 5], hold=True)
    assert [r["close_of"] for r in state.rows(cash.exits(paths))] == [str(DAYS[4])]
    rebuy = [s for s in state.rows(paths.log("suggestions")) if s["kind"] == "re-buy"]
    assert rebuy and not any(s["allowed"] for s in rebuy)


def test_uk_and_us_market_holidays_are_never_missed() -> None:
    assert not deadman.working_day(date(2025, 4, 18))                   # Good Friday: both shut
    assert not deadman.working_day(date(2025, 4, 21))                   # Easter Monday: London shut
    assert not deadman.working_day(date(2025, 1, 20))                   # Martin Luther King Day: New York shut
    assert deadman.working_day(date(2025, 4, 22))
    since, now = datetime(2025, 4, 17, 21, tzinfo=UTC), datetime(2025, 4, 22, 6, tzinfo=UTC)
    assert deadman.missed(now, since, set()) == []                      # Fri, Sat, Sun, Mon: none counts


def test_only_whole_days_after_arming_inside_the_log_rotation_count() -> None:
    assert deadman.RUNS == record_now.LOG_DIR
    assert deadman.LOOKBACK_DAYS < record_now.LOG_KEEP_DAYS
    since, now = datetime(2025, 3, 4, 9, tzinfo=UTC), datetime(2025, 3, 6, 19, 59, tzinfo=UTC)
    assert deadman.missed(now, since, set()) == [date(2025, 3, 5)]      # Tue began before; Thu not over
    long_ago = datetime(2025, 1, 6, 9, tzinfo=UTC)
    assert min(deadman.missed(now, long_ago, set())) >= (now - timedelta(days=deadman.LOOKBACK_DAYS)).date()

"""QT-37 (P25): the paper money comes out -- a sale at a close, and HOLD-CASH. The dead-man switch's tests are
in test_qt38_dead_man.py (P26.5 replaced the one-day rule); the way back's in test_qt38_buy_back.py.

His words (Fri 4 Dec 2026, UK): 23:31 "That being said, if the checker goes offline, its best if we take
out the paper trades we put in." 23:32 "well yes? just for that we are turning everything off for the
moment of change, lets take our paper money out."
Offline: a tmp clean store and tmp advisor files (tests/qb2/test_qt23_advisor.py's helpers). Red first:
docs/reports/QT-37_redfirst_B.txt (no code, then planted mutants).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from qb2.advisor import cash, daily, engine, scorecard, state
from qb2.execution.safety import ADVISOR, Blocked
from qb2.guard import brakes, stops
from qb2.tools import clear_pause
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
    assert scorecard.as_if(rows, WEEK) == [scorecard.Fill(WEEK[0], "BUY", str(rows[0]["at"])),
                                           scorecard.Fill(WEEK[1], "SELL", str(rows[1]["at"]), at_close=True)]
    assert scorecard.as_if(rows, WEEK[:1]) == [scorecard.Fill(WEEK[0], "BUY", str(rows[0]["at"]))]   # not yet in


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
    """R6 speaks only after an urgent exit (P26.6), so the way out here is a crossed stop."""
    closes = [100.0, 100.0, 100.0, 85.0, 85.0, 94.0, 95.0, 96.0]
    paths = _bought(tmp_path, closes, 3)                                 # 85.0 <= the 85.0 stop: URGENT-EXIT
    assert engine.after_exit(paths)
    cash.set_hold(paths, words=WORDS, reason=cash.P25, off_since="Mon 7 Dec", now=at(DAYS[3], 20))
    _run(tmp_path, closes[:7], DAYS[6], at(DAYS[6], 19))
    assert daily.advisor_stop(stops.Ledger(paths.stops)) is None         # sold as if at the next open
    rebuy = [s for s in state.rows(paths.log("suggestions")) if s["kind"] == "re-buy"]
    assert rebuy and not any(s["allowed"] for s in rebuy)                # 94 >= 85 x 1.10: R6 refused
    assert "HOLD-CASH" in rebuy[0]["refusals"][-1] and "HOLD-CASH" in paths.page.read_text(encoding="utf-8")
    brakes.Brakes(paths.brakes).clear_pause("test", at(DAYS[6], 20), ADVISOR, after_exit=True)     # its own rule
    assert clear_pause.main(["--hold-cash", "--words", "GO: buy back"], advisor=paths) == 0
    _run(tmp_path, closes, DAYS[7], at(DAYS[7], 19))                    # 96 >= 93.5: R6 fires again
    allowed = [s for s in state.rows(paths.log("suggestions")) if s["kind"] == "re-buy" and s["allowed"]]
    assert [s["session"] for s in allowed] == [str(DAYS[7])]
    assert state.rows(cash.holds(paths))[-1]["words"] == "GO: buy back"


def test_paper_money_earns_nothing_and_its_days_reconcile(tmp_path: Path) -> None:
    closes = [100.0, 100.0, 100.0, 95.0, 99.0, 104.6, 105.0]
    paths = _bought(tmp_path, closes, 2)
    _switch_off(paths, closes[:4], 3, at(DAYS[3], 20))                   # sold at Thursday's close, 95
    lines = _run(tmp_path, closes, DAYS[6], at(DAYS[6], 19))
    assert daily.advisor_stop(stops.Ledger(paths.stops)) is None         # the stop closed at that close
    days = {r["session"]: r for r in state.rows(paths.log("days"))}
    assert days[str(DAYS[3])]["held"] and not days[str(DAYS[4])]["held"]
    assert days[str(DAYS[3])]["value_1x"] == days[str(DAYS[6])]["value_1x"]     # 0%
    assert "reconciled: OK" in lines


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

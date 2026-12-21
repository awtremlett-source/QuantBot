"""QT-38 C4 (P26.6): after a switch-off or a dead-man exit the paper pot buys back at the next London open.

R6 (10% above the lowest close since the exit) stays the ONLY way back after an URGENT-EXIT. The buy goes
through engine.issue, the one door; it is never back-dated, and two runs make one BUY.
Offline: test_qt23_advisor's helpers. Red first: docs/reports/QT-38_redfirst_C.txt.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from qb2.advisor import buy_back, cash, daily, engine, scorecard, state
from qb2.execution.safety import ADVISOR, Blocked
from qb2.guard import brakes, pots, stops
from tests.qb2.test_qt23_advisor import DAYS, _run, at

WORDS = "alright give me the box to paste"
CLOSES = [100.0, 100.0, 100.0, 95.0, 96.0, 97.0, 98.0, 99.0]


def out_of_the_market(tmp: Path, *, kind: str = "switch-off", hold: bool = False) -> state.Paths:
    """Bought at DAYS[1]'s open, out at DAYS[3]'s close (95.0) by ``kind``."""
    _run(tmp, CLOSES[:1], DAYS[0], at(DAYS[0], 19), first=True)
    _run(tmp, CLOSES[:3], DAYS[2], at(DAYS[2], 19))
    paths = state.Paths.under(tmp)
    cash.exit_at_close(paths, DAYS[3], kind=kind, reason="test", now=at(DAYS[3], 20), written_through=DAYS[2])
    if hold:
        cash.set_hold(paths, words=WORDS, reason="test", off_since="test", now=at(DAYS[3], 20))
    return paths


def buys(paths: state.Paths) -> list[dict[str, Any]]:
    return [s for s in state.rows(paths.log("suggestions")) if s["kind"] in buy_back.KINDS.values()]


def test_after_a_switch_off_it_buys_back_without_waiting_for_ten_per_cent(tmp_path: Path) -> None:
    paths = out_of_the_market(tmp_path)
    lines = _run(tmp_path, CLOSES[:5], DAYS[4], at(DAYS[5], 5))          # 96: nowhere near 95 x 1.10
    assert [(r["action"], r["kind"], r["allowed"], r["session"]) for r in buys(paths)] == [
        ("BUY", "switch-on", True, str(DAYS[4]))]
    assert any("paper buy-back" in x and str(DAYS[5]) in x for x in lines)
    lines = _run(tmp_path, CLOSES[:7], DAYS[6], at(DAYS[7], 5))
    held = daily.advisor_stop(stops.Ledger(paths.stops))
    assert held is not None and held.opened_at.startswith(str(DAYS[5]))  # the first open AFTER the issue
    days = {r["session"]: r["held"] for r in state.rows(paths.log("days"))}
    assert days[str(DAYS[3])] and not days[str(DAYS[4])] and days[str(DAYS[5])]
    assert "reconciled: OK" in lines


def test_after_a_dead_man_exit_it_buys_back_too(tmp_path: Path) -> None:
    paths = out_of_the_market(tmp_path, kind="dead-man")
    _run(tmp_path, CLOSES[:5], DAYS[4], at(DAYS[5], 5))
    assert [r["kind"] for r in buys(paths)] == ["after-dead-man"]


def test_two_runs_make_one_buy_and_it_is_never_back_dated(tmp_path: Path) -> None:
    paths = out_of_the_market(tmp_path)
    for hour in (9, 10, 20):                                             # DAYS[5] is already open
        lines = _run(tmp_path, CLOSES[:5], DAYS[4], at(DAYS[5], hour))
    assert len(buys(paths)) == 1
    assert any("already issued" in x and str(DAYS[6]) in x for x in lines)
    _run(tmp_path, CLOSES[:7], DAYS[6], at(DAYS[7], 5))
    fills = scorecard.as_if(cash.book(paths), DAYS[:7])
    assert fills[-1].side == scorecard.BUY and fills[-1].session == DAYS[6]


def test_after_an_urgent_exit_it_does_nothing_and_r6_still_governs(tmp_path: Path) -> None:
    closes = [100.0, 100.0, 100.0, 84.9, 84.0, 85.0, 92.4]
    _run(tmp_path, closes[:1], DAYS[0], at(DAYS[0], 19), first=True)
    _run(tmp_path, closes[:4], DAYS[3], at(DAYS[3], 19))                 # 84.9 <= the 85.0 stop
    paths = state.Paths.under(tmp_path)
    assert engine.after_exit(paths)
    lines = _run(tmp_path, closes[:6], DAYS[5], at(DAYS[6], 5))
    assert buys(paths) == [] and not any("paper buy-back" in x for x in lines)
    _run(tmp_path, closes, DAYS[6], at(DAYS[7], 5))
    assert [s["session"] for s in state.rows(paths.log("suggestions")) if s["kind"] == "re-buy"] == [str(DAYS[6])]
    assert buys(paths) == []


def test_r6_no_longer_speaks_after_a_switch_off(tmp_path: Path) -> None:
    paths = out_of_the_market(tmp_path, hold=True)
    _run(tmp_path, [*CLOSES[:4], 99.0, 104.6], DAYS[5], at(DAYS[6], 5))  # 104.6 >= 95 x 1.10
    assert not [s for s in state.rows(paths.log("suggestions")) if s["kind"] == "re-buy"]


def test_hold_cash_refuses_it_until_his_words_clear_it(tmp_path: Path) -> None:
    paths = out_of_the_market(tmp_path, hold=True)
    lines = _run(tmp_path, CLOSES[:5], DAYS[4], at(DAYS[5], 5))
    assert buys(paths) == [] and any("paper buy-back waits: HOLD-CASH" in x for x in lines)
    ctx = engine.Context(DAYS[4], 96.0, False, brakes.Brakes(paths.brakes).state(ADVISOR), 6600.0, None)
    row = engine.issue(paths, ctx, action="BUY", kind="switch-on", reason="r", stop=80.0, now=at(DAYS[5], 5))
    assert not row["allowed"] and row["refusals"][-1].startswith("HOLD-CASH")      # the one door says no too
    cash.clear_hold(paths, WORDS, at(DAYS[5], 6))
    _run(tmp_path, CLOSES[:5], DAYS[4], at(DAYS[5], 6))
    assert [r["allowed"] for r in buys(paths)] == [False, True]


def test_the_brake_must_allow_it(tmp_path: Path) -> None:
    paths = out_of_the_market(tmp_path)
    brakes.Brakes(paths.brakes).update(ADVISOR, 12_000.0, at=at(DAYS[2], 20))      # so 6,600 is far down
    lines = _run(tmp_path, CLOSES[:5], DAYS[4], at(DAYS[5], 5))
    assert buys(paths) == [] and any("paper buy-back waits" in x and "no new buys" in x for x in lines)


def test_an_older_missing_session_waits_the_newest_one_may_be_missing(tmp_path: Path) -> None:
    paths = out_of_the_market(tmp_path)
    lines = _run(tmp_path, CLOSES[:4], DAYS[3], at(DAYS[6], 5))          # DAYS[4] and DAYS[5] have finished
    assert buys(paths) == [] and any("paper buy-back waits" in x and str(DAYS[4]) in x for x in lines)
    _run(tmp_path, CLOSES[:5], DAYS[4], at(DAYS[6], 6))                  # only the newest, DAYS[5], missing
    assert len(buys(paths)) == 1


@pytest.mark.parametrize(("minute", "made"), [(44, 1), (50, 0)])
def test_nothing_is_issued_in_the_minutes_before_an_open(tmp_path: Path, minute: int, made: int) -> None:
    """A run that starts at 07:59 and issues at 08:01 would be back-dated by its own start time."""
    paths = out_of_the_market(tmp_path)
    _run(tmp_path, CLOSES[:5], DAYS[4], at(DAYS[5], 7) + timedelta(minutes=minute))
    assert len(buys(paths)) == made


@pytest.mark.parametrize("value", [6636.71, 6865.35, *(5000.0 + i * 0.37 for i in range(200))])
def test_a_whole_pot_buy_is_never_refused_by_a_rounding_step(value: float) -> None:
    """6,636.71 / 0.7 x 0.7 < 6,636.71 in the machine's arithmetic: every whole-pot BUY at it was refused."""
    pots.check(ADVISOR, value, engine.pot_view(value))
    with pytest.raises(Blocked):
        pots.check(ADVISOR, value + 0.01, engine.pot_view(value))        # a penny more is still too much


def test_every_way_out_has_its_way_back() -> None:
    assert buy_back.KINDS == {"switch-off": "switch-on", "dead-man": "after-dead-man"}
    assert buy_back.next_open(at(date(2026, 12, 24), 20)) == date(2026, 12, 29)    # Christmas, the weekend, Boxing Day

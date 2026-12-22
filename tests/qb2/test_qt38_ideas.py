"""QT-38 F: the ideas paper pot -- forward only, paper only, as registered (docs/research/ideas_forward_prereg.md).

Offline: a tmp clean store and tmp files; the universe lists are the real ones. Red first:
docs/reports/QT-38_redfirst_F.txt.
"""

from __future__ import annotations

import ast
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import exchange_calendars as xcals  # type: ignore[import-untyped]
import pandas as pd
import pytest

from qb2.advisor import state
from qb2.execution.safety import Blocked
from qb2.ideas import book, run
from qb2.research import holdout, pounds, simulate
from tests.qb2.test_qt23_advisor import frame
from tests.qb2.test_qt36_bot_retired import imports_of, reachable

ROOT = Path(__file__).resolve().parents[2]
UTC = timezone.utc
FUND_LIST = ["VWRL.L", "VUSA.L", "EMIM.L", "VUKG.L"]
S, E = date(2026, 6, 30), date(2026, 12, 31)
MONDAY = datetime(2027, 1, 4, 10, 20, tzinfo=UTC)               # London has opened; Friday 1 Jan was a holiday
ARMED = datetime(2026, 12, 22, 10, 20, tzinfo=UTC)


def sessions(market: str, first: date, last: date) -> list[date]:
    cal = xcals.get_calendar({"LSE": "XLON", "US": "XNYS"}[market])
    return list(pd.DatetimeIndex(cal.sessions_in_range(str(first), str(last))).date)


class Desk:
    """A tmp store and record, moved forward by hand."""

    def __init__(self, tmp: Path) -> None:
        self.clean, self.advisor = tmp / "clean", state.Paths.under(tmp / "qb2")
        self.paths = run.beside(self.advisor)
        (self.clean / "daily").mkdir(parents=True)
        (self.clean / "earnings").mkdir()
        self.bars("^VIX", "US", [15.0] * len(sessions("US", date(2026, 6, 1), date(2027, 4, 30))), tz="America/New_York",
                  days=sessions("US", date(2026, 6, 1), date(2027, 4, 30)))

    def bars(self, symbol: str, market: str, closes: list[float], *, days: list[date], opens: list[float] | None = None,
             tz: str = "") -> None:
        zone = tz or {"LSE": "Europe/London", "US": "America/New_York"}[market]
        frame(days, opens or closes, closes, zone).to_parquet(self.clean / "daily" / f"{symbol}.parquet")

    def through(self, day: date) -> None:
        (self.clean / "daily_step.json").write_text(json.dumps({"fetched_through": day.isoformat()}), encoding="utf-8")

    def funds(self, last: date, ends: dict[str, float], lost: dict[str, date] | None = None) -> None:
        """Each fund at 100 until December's last session, then at its own end price."""
        for symbol, end in ends.items():
            days = [d for d in sessions("LSE", date(2026, 6, 1), last) if d != (lost or {}).get(symbol)]
            self.bars(symbol, "LSE", [100.0 if d < E else end for d in days], days=days)
        self.through(last)

    def core(self, rows: list[tuple[str, float]]) -> None:
        file = self.advisor.log("days")
        file.unlink(missing_ok=True)
        for day, value in rows:
            state.append(file, {"session": day, "value_1x": value, "value_2x": value})

    def refresh(self, now: datetime, broken: str = "") -> str:
        def fetch(symbol: str) -> pd.Series | None:
            if symbol == broken:
                raise OSError("offline")
            if symbol in ("VWRL.L", "VUSA.L"):
                return pd.Series([0.4], index=pd.DatetimeIndex([pd.Timestamp("2026-06-18", tz="Europe/London")]))
            return None
        return run.refresh(now, self.paths, self.clean, fetch)

    def step(self, now: datetime) -> list[str]:
        return run.step(now, self.advisor, self.clean)

    def log(self, name: str) -> list[dict[str, Any]]:
        return state.rows(self.paths.log(name))


@pytest.fixture
def desk(tmp_path: Path) -> Desk:
    d = Desk(tmp_path)
    d.core([("2026-12-17", 6865.35)])
    state.arm(d.paths, ARMED.date(), ARMED, "test")
    return d


BEST_US = {"VWRL.L": 105.0, "VUSA.L": 110.0, "EMIM.L": 95.0, "VUKG.L": 101.0}


# ----------------------------------------------------------------------------- I-01

def test_the_month_end_buys_the_one_strongest_fund_at_the_next_open(desk: Desk) -> None:
    desk.funds(E, BEST_US)
    desk.refresh(MONDAY)
    lines = desk.step(MONDAY)
    (d,), (t,) = desk.log("decisions"), desk.log("trades")
    assert d["started"] and d["hold"] == "VUSA.L" and d["returns"]["VUSA.L"] == pytest.approx(0.10)
    assert set(d["left_out"]) == {"SMEA.L"}                                      # by name
    assert (t["side"], t["symbol"]) == ("BUY", "VUSA.L") and any("VUSA.L" in x for x in lines)
    assert desk.step(MONDAY + timedelta(hours=1)) == ["nothing to do today"]     # once a month
    # filled at Tuesday's open of 120 (Monday had opened already), marked at Tuesday's close of 126
    days = sessions("LSE", date(2026, 6, 1), date(2027, 1, 5))
    closes = [100.0 if x < E else 110.0 if x < date(2027, 1, 5) else 126.0 for x in days]
    desk.bars("VUSA.L", "LSE", closes, days=days, opens=[*closes[:-1], 120.0])
    desk.through(date(2027, 1, 5))
    desk.core([("2026-12-17", 6865.35), ("2027-01-04", 6865.35), ("2027-01-05", 7208.6175)])
    desk.step(datetime(2027, 1, 6, 10, 20, tzinfo=UTC))
    rows = {r["session"]: r for r in desk.log("days") if r["idea"] == book.MOMENTUM}
    assert rows["2027-01-04"]["pct_1x"] == 0.0                                   # not filled yet
    assert rows["2027-01-05"]["pct_1x"] == pytest.approx((126 / 120 * 0.999 * 0.999 - 1) * 100, abs=1e-4)
    assert rows["2027-01-05"]["pct_2x"] == pytest.approx((126 / 120 * 0.998 * 0.998 - 1) * 100, abs=1e-4)
    assert rows["2027-01-05"]["core_1x"] == pytest.approx(5.0)


def test_a_payout_counts_in_the_six_month_return(desk: Desk) -> None:
    desk.funds(E, {**BEST_US, "VWRL.L": 109.0})
    pay = pd.Series([2.0], index=pd.DatetimeIndex([pd.Timestamp("2026-09-17", tz="Europe/London")]))
    run.refresh(MONDAY, desk.paths, desk.clean, lambda s: pay if s == "VWRL.L" else pay * 0.01 if s == "VUSA.L" else None)
    desk.step(MONDAY)
    (d,) = desk.log("decisions")
    assert d["returns"]["VWRL.L"] == pytest.approx(1.09 * 1.02 - 1) and d["hold"] == "VWRL.L"      # 11.2% beats 10%


def test_best_at_or_below_zero_stays_in_paper_money(desk: Desk) -> None:
    desk.funds(E, dict.fromkeys(FUND_LIST, 100.0))
    desk.refresh(MONDAY)
    desk.step(MONDAY)
    assert desk.log("decisions")[0]["started"] and desk.log("decisions")[0]["hold"] is None and desk.log("trades") == []


@pytest.mark.parametrize("why", ["a missing close", "payouts not refreshed", "payouts failed"])
def test_fewer_than_four_funds_is_not_started_and_named(desk: Desk, why: str) -> None:
    """Today's store: SMEA fails, so one more failure is fewer than four."""
    desk.funds(E, BEST_US, lost={"VUKG.L": date(2026, 12, 18)} if why == "a missing close" else None)
    if why != "payouts not refreshed":
        desk.refresh(MONDAY, broken="VWRL.L" if why == "payouts failed" else "")
    desk.step(MONDAY)
    (d,) = desk.log("decisions")
    assert not d["started"] and "not started" in d["said"] and desk.log("trades") == []
    if why == "a missing close":
        assert d["left_out"]["VUKG.L"] == "1 close missing, first 2026-12-18"
    assert not [r for r in desk.log("days") if r["idea"] == book.MOMENTUM]
    page = desk.paths.page.read_text(encoding="utf-8")
    assert "Not started yet" in page and "SMEA.L" in page


def test_a_month_seen_too_late_is_missed(desk: Desk) -> None:
    desk.funds(E, BEST_US)
    late = datetime(2027, 1, 12, 10, 20, tzinfo=UTC)                 # six London sessions have closed since E
    desk.refresh(late)
    desk.step(late)
    assert desk.log("decisions")[0]["said"].startswith("MISSED") and desk.log("trades") == []


def test_no_decision_before_december(desk: Desk) -> None:
    desk.funds(date(2026, 12, 23), dict.fromkeys(FUND_LIST, 100.0))
    desk.refresh(ARMED + timedelta(days=2))
    assert desk.step(ARMED + timedelta(days=2)) == ["nothing to do today"] and desk.log("decisions") == []


def test_a_crossed_stop_sells_at_the_next_open_and_waits_for_the_next_month(desk: Desk) -> None:
    desk.funds(E, BEST_US)
    desk.refresh(MONDAY)
    desk.step(MONDAY)
    days = sessions("LSE", date(2026, 6, 1), date(2027, 1, 7))
    path = {date(2027, 1, 5): 100.0, date(2027, 1, 6): 120.0, date(2027, 1, 7): 102.0}      # 120 x 0.85 = 102
    desk.bars("VUSA.L", "LSE", [path.get(d, 100.0 if d < E else 110.0) for d in days], days=days)
    desk.through(date(2027, 1, 7))
    lines = desk.step(datetime(2027, 1, 8, 10, 20, tzinfo=UTC))
    last = desk.log("trades")[-1]
    assert (last["side"], last["symbol"]) == ("SELL", "VUSA.L") and "102.00" in last["why"] and lines
    assert desk.step(datetime(2027, 1, 8, 11, 0, tzinfo=UTC)) == ["nothing to do today"]     # one sale, no way back


# ----------------------------------------------------------------------------- I-02

def results(desk: Desk, symbol: str, before: str, after: str, *, seen: str = "2027-01-27T10:20:00+00:00",
            told: str = "2027-01-29T10:20:00+00:00") -> None:
    """Two snapshots of one set of results: as announced, and as reported."""
    rows = [{"earnings_at": pd.Timestamp(before), "knowable_time": seen, "eps_reported": float("nan")},
            {"earnings_at": pd.Timestamp(after), "knowable_time": told, "eps_reported": 1.0}]
    pd.DataFrame(rows).to_parquet(desk.clean / "earnings" / f"{symbol}.parquet")


THU, FRI = date(2027, 1, 28), date(2027, 1, 29)
SAT_RUN = datetime(2027, 1, 30, 10, 20, tzinfo=UTC)
AMC = "2027-01-28T21:00:00+00:00"                                   # 16:00 in New York


def share(desk: Desk, symbol: str, jump: float, last: date = FRI, after: float | None = None) -> None:
    """100 to the results' close, then up by ``jump`` in the first full session, Friday."""
    days = sessions("US", date(2026, 6, 1), last)
    desk.bars(symbol, "US", [100.0 if d <= THU else 100 * (1 + jump) if d == FRI else (after or 100 * (1 + jump))
                             for d in days], days=days)
    zone = holdout.EXCHANGE_TZ[pounds.FX_CLOCK["1d"]]
    fx = sessions("US", date(2026, 6, 1), last)
    desk.bars(pounds.FX_SYMBOL, "US", [1.25] * len(fx), days=fx, tz=zone)
    desk.through(last)


def outcome(desk: Desk) -> dict[str, str]:
    return {s["symbol"]: s["outcome"] for s in desk.log("signals")}


def test_a_four_per_cent_jump_buys_at_the_next_open_in_pounds(desk: Desk) -> None:
    results(desk, "ABBV", AMC, AMC)
    share(desk, "ABBV", 0.04)
    desk.step(SAT_RUN)
    assert outcome(desk) == {"ABBV": "bought"} and desk.log("trades")[0]["side"] == "BUY"
    share(desk, "ABBV", 0.04, date(2027, 2, 1), after=114.4)        # Monday: opens and closes at 114.40
    desk.core([("2026-12-17", 6865.35), ("2027-02-01", 6865.35)])
    desk.step(datetime(2027, 2, 2, 10, 20, tzinfo=UTC))
    row = [r for r in desk.log("days") if r["idea"] == book.DRIFT][-1]
    # bought and marked at 114.40 the same day: the costs alone, on one slot of five
    legs = simulate.leg_fractions(book.World(SAT_RUN, FRI, desk.clean).name("ABBV").instrument, 1.0)
    assert legs.buy > 0.0015                                         # the currency fee is in it
    assert row["pct_1x"] == pytest.approx(((1 - legs.buy) * (1 - legs.sell) - 1) * 100 / 5, abs=1e-4)


def test_every_result_not_traded_is_counted_by_its_reason(desk: Desk) -> None:
    results(desk, "ABBV", AMC, AMC)
    results(desk, "NVDA", AMC, AMC)                                  # not on the advisor list: never judged
    results(desk, "ABT", AMC, "2027-01-28T12:00:00+00:00")          # the two snapshots disagree on the side
    results(desk, "ADBE", "2027-01-28T17:00:00+00:00", "2027-01-28T17:00:00+00:00")      # noon
    results(desk, "ACN", "2027-01-26T21:00:00+00:00", "2027-01-26T21:00:00+00:00", seen="2027-01-25T10:20:00+00:00")
    for s in ("ABBV", "ABT", "ADBE", "ACN"):
        share(desk, s, 0.0399)
    desk.step(SAT_RUN)
    assert outcome(desk) == {"ABBV": "under 4%", "ABT": "unclear timing", "ADBE": "unclear timing", "ACN": "under 4%"}
    assert desk.log("trades") == [] and "2 unclear timing" in desk.paths.page.read_text(encoding="utf-8")


def test_a_run_too_late_for_the_next_open_does_not_trade(desk: Desk) -> None:
    results(desk, "ABBV", AMC, AMC)
    share(desk, "ABBV", 0.10)
    desk.step(datetime(2027, 2, 1, 14, 20, tzinfo=UTC))              # Monday, ten minutes before New York opens
    assert outcome(desk) == {"ABBV": "late"} and desk.log("trades") == []


def test_five_slots_the_larger_rise_first_and_the_rest_counted(desk: Desk) -> None:
    names = ["ABBV", "ABT", "ACN", "ADBE", "AMGN", "AXP", "BA"]
    for k, s in enumerate(names):
        results(desk, s, AMC, AMC)
        share(desk, s, 0.05 + k / 100)
    desk.step(SAT_RUN)
    assert [t["symbol"] for t in desk.log("trades")] == names[:1:-1]                    # the five largest, in order
    assert sorted(t["slot"] for t in desk.log("trades")) == [0, 1, 2, 3, 4]
    assert [s for s, o in outcome(desk).items() if o == "skipped: slots full"] == [names[1], names[0]]


def test_results_from_before_the_arm_time_are_never_judged(desk: Desk) -> None:
    early = "2026-12-17T21:00:00+00:00"
    results(desk, "ABBV", early, early, seen="2026-12-16T10:20:00+00:00", told="2026-12-22T10:00:00+00:00")
    share(desk, "ABBV", 0.10)
    desk.step(SAT_RUN)
    assert desk.log("signals") == [] and desk.log("trades") == []


def test_it_is_sold_after_forty_sessions(desk: Desk) -> None:
    results(desk, "ABBV", AMC, AMC)
    share(desk, "ABBV", 0.05)
    desk.step(SAT_RUN)
    held = sessions("US", date(2027, 2, 1), date(2027, 4, 30))
    share(desk, "ABBV", 0.05, held[38])                                                 # 39 sessions
    desk.step(datetime.combine(held[39], datetime.min.time(), UTC) + timedelta(hours=10))
    assert [t["side"] for t in desk.log("trades")] == ["BUY"]
    share(desk, "ABBV", 0.05, held[39])
    desk.step(datetime.combine(held[40], datetime.min.time(), UTC) + timedelta(hours=10))
    assert [(t["side"], t["why"]) for t in desk.log("trades")][-1] == ("SELL", "held 40 sessions")


# ----------------------------------------------------------------------------- the record and the walls

def test_nothing_is_scored_before_the_arm_date(desk: Desk) -> None:
    share(desk, "ABBV", 0.0)
    desk.core([("2026-12-17", 6865.35), ("2026-12-21", 6900.0), ("2026-12-22", 6900.0), ("2026-12-23", 6934.5)])
    desk.step(SAT_RUN)
    rows = [r for r in desk.log("days") if r["idea"] == book.DRIFT]
    assert [r["session"] for r in rows] == ["2026-12-22", "2026-12-23"]                 # the arm date on
    assert rows[-1]["core_1x"] == pytest.approx(0.5)                                    # from the last row before it


def test_a_written_row_that_moves_is_red(desk: Desk) -> None:
    share(desk, "ABBV", 0.0)
    desk.core([("2026-12-17", 6865.35), ("2026-12-22", 6865.35)])
    desk.step(SAT_RUN)
    file = desk.paths.log("days")
    file.write_text(file.read_text(encoding="utf-8").replace('"pct_1x": 0.0', '"pct_1x": 1.0'), encoding="utf-8")
    lines = desk.step(SAT_RUN + timedelta(hours=1))
    assert any(x.startswith("RED: ideas: I-02") for x in lines) and "RED: ideas" in desk.paths.page.read_text(encoding="utf-8")


def test_a_missing_pound_rate_is_never_scored_as_zero(desk: Desk) -> None:
    results(desk, "ABBV", AMC, AMC)
    share(desk, "ABBV", 0.05)
    desk.step(SAT_RUN)
    share(desk, "ABBV", 0.05, date(2027, 2, 26))
    old = sessions("US", date(2026, 6, 1), FRI)
    desk.bars(pounds.FX_SYMBOL, "US", [1.25] * len(old), days=old, tz=holdout.EXCHANGE_TZ[pounds.FX_CLOCK["1d"]])
    desk.core([("2026-12-17", 6865.35), ("2027-02-26", 6865.35)])
    with pytest.raises(Blocked, match="missing"):
        desk.step(datetime(2027, 2, 27, 10, 20, tzinfo=UTC))


def test_the_page_says_it_plainly(desk: Desk) -> None:
    share(desk, "ABBV", 0.0)
    desk.core([("2026-12-17", 6865.35), ("2027-01-29", 6865.35)])
    desk.step(SAT_RUN)
    page = desk.paths.page.read_text(encoding="utf-8")
    assert "Too early to judge before 12 months" in page and "5 weeks running" in page
    assert "against the core's" in page and "I-03. News-avoid: WAITING" in page
    assert not re.search(r"\bcash\b", page, re.IGNORECASE)


def test_the_block_is_joined_under_the_advisors_page(tmp_path: Path) -> None:
    from qb2.tools import status_push
    assert run.beside(state.Paths.default()).page == status_push.IDEAS_PAGE
    pages = [tmp_path / n for n in ("a.md", "ideas.md")]
    pages[0].write_text("advisor\n", encoding="utf-8")
    pages[1].write_text("ideas\n", encoding="utf-8")
    assert status_push.advisor_page(tmp_path / "out.md", pages).read_text(encoding="utf-8") == "advisor\nideas\n"
    defaults = status_push.advisor_page.__defaults__
    assert defaults is not None and status_push.IDEAS_PAGE in defaults[0]


IDEAS = tuple(f"qb2.ideas.{m}" for m in ("book", "momentum", "drift", "run"))
DOORS = ("qb2.execution.anchors", "qb2.execution.sender", "qb2.execution.t212_client", "qb2.research.firewall",
         "qb2.research.backtest", "qb2.research.adv0_describe")


def test_no_path_from_the_ideas_to_an_order_the_firewall_or_a_locked_door() -> None:
    """The walk stops at the advisor's own daily job, which the shared store modules import inside functions the
    ideas never call (as the weather page's wall does); the ideas themselves may not name that job at all."""
    job = frozenset({"qb2.advisor.daily", "qb2.data.earnings_step"})
    assert not job & {m for idea in IDEAS for m in imports_of(idea)}
    reach = reachable(IDEAS, stop_at=job)
    assert {"qb2.advisor.live", "qb2.guard.stops", "qb2.execution.costs"} <= reach      # the walk sees
    assert sorted(set(DOORS) & reach) == []


def test_the_ideas_write_only_their_own_files() -> None:
    """state.append / write_text only, on ``paths`` (data/qb2/ideas and the page); the advisor's files are only read."""
    for module in IDEAS:
        text = (ROOT / (module.replace(".", "/") + ".py")).read_text(encoding="utf-8")
        assert "engine" not in {a.name for n in ast.walk(ast.parse(text)) if isinstance(n, ast.ImportFrom) for a in n.names}
        for found in re.findall(r"(?:state\.append\(|(\S+)\.write_text\()([^,)]*)", text):
            assert "advisor" not in "".join(found), found

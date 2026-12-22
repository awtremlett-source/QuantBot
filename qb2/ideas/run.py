"""The ideas' daily step, their record and their block on the page (QT-38 F6; registered efa63bf).

daily_run calls :func:`refresh` before the daily store's step (the payouts the ideas, and the core's record, are
credited with) and :func:`step` after the advisor's. Armed by the first run; the arm date never moves. Each run:
the stops and the 40-session limit, I-01's month, I-02's results, then one row per idea per London session since
its own start, all earlier rows recomputed (RED if one moved), then logs/advisor/ideas.md, which status_push joins
under the advisor's page. Paper only: files in data/qb2/ideas/ are all it writes.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from qb2.advisor import live, page, scorecard, skips, state
from qb2.data import universe
from qb2.execution.safety import Blocked
from qb2.ideas import book, drift, momentum
from qb2.ingest import dividends

POT_GBP = 1_236.0                            # paper money: 15/85 of the core (the registration)
WORDS = {book.MOMENTUM: "Fund momentum: once a month, hold the one of five index funds that rose most in six months",
         book.DRIFT: "Earnings drift: buy a US share that jumped 4% or more on its results, for 40 sessions"}
Row = Mapping[str, Any]


def beside(advisor: state.Paths) -> state.Paths:
    root = advisor.root.parent / "ideas"
    return state.Paths(root, root / "stops.jsonl", advisor.brakes, advisor.page.parent / "ideas.md")


def _payouts(paths: state.Paths) -> dict[str, Any]:
    file = paths.root / "payouts.json"
    return dict(json.loads(file.read_text(encoding="utf-8"))) if file.is_file() else {}


def refresh(now: datetime, paths: state.Paths, clean_root: Path | None = None, fetch: object = None) -> str:
    """The payouts of the five funds and of every share held, fetched again (a failed one keeps its old file)."""
    names = [*momentum.FUNDS, *(p.symbol for p in book.held(state.rows(paths.log("trades")), book.DRIFT))]
    entries = {str(e["yfinance"]): e for e in [*universe.bot_entries(), *universe.advisor_entries()]}
    got = dividends.collect([entries[s] for s in names], fetch=fetch, clean_root=clean_root, now=now)
    status = {c.symbol: c.status for c in got.coverage}
    paths.root.mkdir(parents=True, exist_ok=True)
    (paths.root / "payouts.json").write_text(json.dumps({"at": now.isoformat(timespec="seconds"), "status": status},
                                                        indent=1) + "\n", encoding="utf-8")
    lost = [s for s, x in status.items() if x == "MISSING"]
    return f"Payouts: {len(status) - len(lost)} of {len(status)} names refreshed" + (f"; failed: {', '.join(lost)}" if lost else "")


def _core(rows: Sequence[Row], start: date, day: date, key: str) -> float:
    """The core's percent from its last row before ``start`` to ``day``."""
    before = [r for r in rows if date.fromisoformat(str(r["session"])) < start]
    upto = [r for r in rows if date.fromisoformat(str(r["session"])) <= day]
    base = float(before[-1][key]) if before else scorecard.POT_GBP
    return round((float(upto[-1][key]) / base - 1.0) * 100, 4)


def _row(world: book.World, trades: Sequence[Row], core: Sequence[Row], idea: str, start: date, day: date) -> dict[str, Any]:
    return {"session": day.isoformat(), "idea": idea, "pct_1x": book.pct(world, trades, idea, day, 1.0),
            "pct_2x": book.pct(world, trades, idea, day, 2.0),
            "core_1x": _core(core, start, day, "value_1x"), "core_2x": _core(core, start, day, "value_2x")}


def starts(paths: state.Paths) -> dict[str, date]:
    """Each idea's own start: I-02 the arm date, I-01 the day of its first real decision."""
    armed = state.arm_date(paths)
    first = next((d for d in state.rows(paths.log("decisions")) if d["started"]), None)
    out = {book.DRIFT: armed} if armed else {}
    if first is not None:
        out[book.MOMENTUM] = datetime.fromisoformat(str(first["at"])).astimezone(page.UK).date()
    return out


def record(world: book.World, paths: state.Paths, core: Sequence[Row]) -> list[str]:
    """One row per idea per London session since its start; every earlier row must still come out the same."""
    trades, written, red = state.rows(paths.log("trades")), state.rows(paths.log("days")), []
    done = {(str(r["idea"]), str(r["session"])) for r in written}
    begun = starts(paths)
    for r in written:
        idea, day = str(r["idea"]), date.fromisoformat(str(r["session"]))
        if (now := _row(world, trades, core, idea, begun[idea], day)) != r:
            red.append(f"RED: ideas: {idea}'s row for {day} was {r['pct_1x']:+.2f}% and is {now['pct_1x']:+.2f}% now "
                       "(a revised price or payout)")
    for idea, start in begun.items():
        for day in (date.fromisoformat(str(r["session"])) for r in core):
            if day >= start and (idea, day.isoformat()) not in done:
                state.append(paths.log("days"), _row(world, trades, core, idea, start, day))
    return red


def _said(p: book.Position, world: book.World) -> str:
    return p.symbol + (" (bought at the next open)" if world.name(p.symbol).fill(p.buy_at) is None else "")


def block(world: book.World, paths: state.Paths, red: Sequence[str]) -> str:
    """The page's section, in plain words."""
    rows, trades, begun = state.rows(paths.log("days")), state.rows(paths.log("trades")), starts(paths)
    today, decisions = world.now.astimezone(page.UK).date(), state.rows(paths.log("decisions"))
    out = ["", "## Ideas on paper", "",
           f"Two small ideas run beside the core on £{POT_GBP:,.0f} of paper money, half each, to see whether either "
           "beats it from now on. Paper trades only; nothing is ever sent to Trading 212. **Too early to judge before "
           "12 months**, and even then nothing changes without your words.", ""]
    for idea, words in WORDS.items():
        out += [f"- **{idea}. {words}.**"]
        if (start := begun.get(idea)) is None:
            why = str(decisions[-1]["said"]) if decisions else "its first decision comes after December's last session"
            left = dict(decisions[-1].get("left_out") or {}) if decisions else {}
            out += [f"  Not started yet: {why}." + "".join(f" Left out: {s} ({w})." for s, w in left.items())]
            continue
        now_held = [_said(p, world) for p in book.held(trades, idea)]
        mine = [r for r in rows if r["idea"] == idea]
        figures = (f"{mine[-1]['pct_1x']:+.2f}% against the core's {mine[-1]['core_1x']:+.2f}% (at double costs "
                   f"{mine[-1]['pct_2x']:+.2f}% against {mine[-1]['core_2x']:+.2f}%), to {mine[-1]['session']}'s close"
                   if mine else "no session scored yet")
        out += [f"  Since {start}, {(today - start).days // 7} weeks running: {figures}. "
                f"Holding: {', '.join(now_held) or 'paper money'}."]
        if idea == book.DRIFT:
            out += [f"  Results judged so far: {drift.counted(state.rows(paths.log('signals')))}."]
    return "\n".join([*out, "- **I-03. News-avoid: WAITING**, not started. It needs your SEC contact decision.",
                      *(f"- {x}" for x in red), ""])


def step(now: datetime, advisor: state.Paths, clean_root: Path | None = None) -> list[str]:
    """The day's work. Returns its lines; a RED line is the caller's warning."""
    paths = beside(advisor)
    if (through := live.final_through(clean_root, now)) is None:
        raise Blocked("ideas: no final daily bars yet")
    if state.arm_date(paths) is None:
        state.arm(paths, now.astimezone(page.UK).date(), now, "QT-38 F")
    armed = datetime.fromisoformat(str(json.loads(paths.arm.read_text(encoding="utf-8"))["at"]))
    world, lines = book.World(now, through, clean_root), list[str]()

    def write(log: str, rows: Sequence[dict[str, Any]]) -> None:
        for r in rows:
            state.append(paths.log(log), r)
            if log == "trades":
                lines.append(f"{r['idea']}: paper {r['side']} {r['symbol']} at the next open ({r['why']})")

    write("trades", book.exits(world, state.rows(paths.log("trades")), book.MOMENTUM)
          + book.exits(world, state.rows(paths.log("trades")), book.DRIFT, drift.HOLD))
    made, decided = momentum.decide(world, state.rows(paths.log("trades")), state.rows(paths.log("decisions")), _payouts(paths))
    write("trades", made)
    write("decisions", decided)
    lines += [f"I-01 for {d['month']}: {d['said']}" for d in decided]
    buys, judged = drift.decide(world, state.rows(paths.log("trades")), state.rows(paths.log("signals")), armed)
    write("trades", buys)
    write("signals", judged)
    red = record(world, paths, [r for r in state.rows(advisor.log("days")) if not skips.is_skip(r)])
    paths.page.parent.mkdir(parents=True, exist_ok=True)
    paths.page.write_text(block(world, paths, red), encoding="utf-8", newline="\n")
    return [*(lines or ["nothing to do today"]), *red]

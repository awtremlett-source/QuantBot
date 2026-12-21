"""P25 (QT-37): the advisor pot's as-if exits to cash at a CLOSE, and the HOLD-CASH flag.

His words (Fri 4 Dec 2026, 23:31-23:32 UK): "if the checker goes offline, its best if we take out the
paper trades we put in" · "lets take our paper money out". Paper only: nothing here can trade.
* data/qb2/advisor/exits.jsonl -- each as-if SALE of the whole pot at a London session's CLOSE (P25's
  switch-off; the dead-man, deadman.py). :func:`exit_at_close` is its only writer. scorecard.as_if
  reads them through :func:`book`, beside the suggestions, so the ONE arithmetic counts them (1x, 2x).
* data/qb2/advisor/hold_cash.jsonl -- HOLD-CASH set / cleared. While set, engine.issue refuses every
  as-if BUY (R6 and the weekly review included). Only his verbatim words clear it:
  ``python -m qb2.tools.clear_pause --hold-cash --words "..."``. Cash earns 0%: CSH2's rate is not known.
CLI (once, by hand): python -m qb2.advisor.cash --switch-off SESSION --words "..." --off-since "..."
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from qb2.advisor import scorecard, state
from qb2.execution.safety import Blocked
from qb2.guard import stops
from qb2.tools.governor import assert_capped

HOLD, SET, CLEAR = "HOLD-CASH", "set", "clear"
P25 = "P25 — his words, switch-off for the change"


def exits(paths: state.Paths) -> Path:
    return paths.log("exits")


def holds(paths: state.Paths) -> Path:
    return paths.log("hold_cash")


def _takes_effect(row: dict[str, Any]) -> datetime:
    """A suggestion acts from its issue (it fills at the next open); an exit at its session's close."""
    if row.get("close_of"):
        return scorecard.xlon(date.fromisoformat(str(row["close_of"])), "close")
    return datetime.fromisoformat(str(row["at"]))


def book(paths: state.Paths) -> list[dict[str, Any]]:
    """The suggestions and the exits, in the order they take effect: what scorecard.as_if reads. With no
    exit it is the suggestions exactly as written (the record before P25 is untouched)."""
    said, out = state.rows(paths.log("suggestions")), state.rows(exits(paths))
    return sorted([*said, *out], key=_takes_effect) if out else said


def exit_at_close(paths: state.Paths, session: date, *, kind: str, reason: str, now: datetime,
                  written_through: date | None) -> dict[str, Any]:
    """THE writer of exits.jsonl. A day already written is never rewritten: the exit must be later."""
    if written_through is not None and session <= written_through:
        raise Blocked(f"an exit at {session}'s close would rewrite a day already recorded "
                      f"(through {written_through}) -- refused")
    if any(r.get("close_of") == session.isoformat() for r in state.rows(exits(paths))):
        raise Blocked(f"an exit at {session}'s close is already recorded -- never twice")
    row = {"at": now.astimezone(timezone.utc).isoformat(timespec="seconds"), "kind": kind,
           "action": scorecard.SELL, "allowed": True, "close_of": session.isoformat(), "reason": reason,
           "cash_rate": 0.0}
    state.append(exits(paths), row)
    return row


def holding(paths: state.Paths) -> dict[str, Any] | None:
    """The HOLD-CASH row in force, or None."""
    rows = state.rows(holds(paths))
    return rows[-1] if rows and rows[-1].get("event") == SET else None


def set_hold(paths: state.Paths, *, words: str, reason: str, off_since: str, now: datetime) -> dict[str, Any]:
    if holding(paths) is not None:
        raise Blocked("HOLD-CASH is already set")
    row = {"event": SET, "at": now.astimezone(timezone.utc).isoformat(timespec="seconds"),
           "words": words, "reason": reason, "off_since": off_since}
    state.append(holds(paths), row)
    return row


def clear_hold(paths: state.Paths, words: str, now: datetime) -> dict[str, Any]:
    """Only his words clear it -- recorded verbatim. Empty words, or nothing set, are refused."""
    if not words.strip():
        raise Blocked("HOLD-CASH clears only with your own words -- none were given")
    if holding(paths) is None:
        raise Blocked("HOLD-CASH is not set: nothing to clear")
    row = {"event": CLEAR, "at": now.astimezone(timezone.utc).isoformat(timespec="seconds"), "words": words}
    state.append(holds(paths), row)
    return row


def refusal(hold: dict[str, Any]) -> str:
    return (f"{HOLD} (set {hold['at']}: {hold['reason']}) -- no as-if buy-back until your own words "
            "clear it (python -m qb2.tools.clear_pause --hold-cash --words \"...\")")


def label(paths: state.Paths) -> str:
    """The page's words while out of the market (P26.2: never "cash" alone): why, and HOLD-CASH if set."""
    out, done = "in paper money", state.rows(exits(paths))
    if done:
        out += f" since the paper sale at {done[-1]['close_of']}'s close ({done[-1]['reason']})"
    if (hold := holding(paths)) is not None:
        out += f"; {HOLD}: switched off since {hold['off_since']}; no buy-back until his own words"
    return out


def close_out(ledger: stops.Ledger, fills: Sequence[scorecard.Fill], day: date, held: stops.Stop | None) -> None:
    """At ``day``'s close, after its stop check: an exit at that close closes the open stop."""
    if held is not None and any(f.at_close and f.session == day and f.side == scorecard.SELL for f in fills):
        ledger.close(held.position_id, f"as-if SALE at the close of {day} (P25 exit to cash)")


def switch_off(paths: state.Paths, session: date, *, words: str, off_since: str, now: datetime,
               closes: dict[date, float], confirmed: dict[date, str], written_through: date | None) -> list[str]:
    """P25 once: the whole pot sold at ``session``'s CONFIRMED, stored close, then HOLD-CASH set."""
    if session not in closes:
        raise Blocked(f"{session}'s close is not in the store as FINAL -- top the store up first")
    if confirmed.get(session) != "CONFIRMED":
        raise Blocked(f"{session}'s close is {confirmed.get(session, 'UNCONFIRMED')}, not CONFIRMED")
    fills = scorecard.as_if(book(paths), sorted(closes))
    if not fills or fills[-1].side != scorecard.BUY:
        raise Blocked("the as-if pot is not holding VWRL: nothing to take out")
    row = exit_at_close(paths, session, kind="switch-off", reason=P25, now=now, written_through=written_through)
    hold = set_hold(paths, words=words, reason=P25, off_since=off_since, now=now)
    return [f"exit recorded: the whole pot as-if SOLD at {session}'s close (£{closes[session]:,.4f}), "
            f"into cash at 0% ({row['at']})", f"{HOLD} set ({hold['at']}): {hold['off_since']}"]


def main(argv: Sequence[str] | None = None) -> int:
    assert_capped()                    # QT-23R: never outside the operator's cap
    from qb2.advisor import daily, engine, live, price_check     # the store, read the daily step's way
    parser = argparse.ArgumentParser(description="P25: the advisor's paper money out, once, by hand.")
    parser.add_argument("--switch-off", required=True, type=date.fromisoformat, help="the session")
    parser.add_argument("--words", required=True, help="his words, verbatim")
    parser.add_argument("--off-since", required=True, help="when he switched everything off")
    args, now, paths = parser.parse_args(argv), datetime.now(timezone.utc), state.Paths.default()
    try:
        arm, through = state.arm_date(paths), live.final_through(None, now)
        if arm is None or through is None:
            raise Blocked("the advisor is not armed, or the store has no final bars")
        daily.vwrl()
        bars = live.bars(engine.TICKER, "LSE", through, since=arm)
        closes = dict(zip(live.days_of(bars.index, "LSE"), bars["close"].astype(float), strict=True))
        written = [date.fromisoformat(str(r["session"])) for r in state.rows(paths.log("days"))]
        status = {d: price_check.check_of(paths, engine.TICKER, d, c).status for d, c in closes.items()
                  if d == args.switch_off}
        lines = switch_off(paths, args.switch_off, words=args.words, off_since=args.off_since, now=now,
                           closes=closes, confirmed=status, written_through=max(written, default=None))
    except Blocked as why:
        print(f"NOT DONE: {why}")
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

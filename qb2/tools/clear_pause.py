"""The operator's hand tool: clear the bot's 15% pause -- or, since QT-23, the advisor's
hold-off (``--pot advisor``, his GO of 2026-10-19), and since QT-24 the advisor's 10% brake
after an urgent exit (his GO of 2026-10-23) -- with his own words (P12).

Only his words clear the pause -- no code path does. The words are recorded
verbatim in the brake state (data/qb2/brakes.jsonl); empty words are refused, and
so is a clear when the bot is not paused. Clearing restarts the bot's measuring
from that day's value (qb2/guard/brakes.py says why).

Since QT-37 (P25) it is also the ONLY way to clear the advisor's HOLD-CASH (``--hold-cash``): no
as-if buy-back passes while it is set (qb2/advisor/cash.py); his words are recorded verbatim.

CLI: ``python -m qb2.tools.clear_pause --words "GO: ..." [--pot advisor | --hold-cash]``
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

from qb2.advisor import cash, engine
from qb2.advisor import state as record
from qb2.execution.safety import Blocked
from qb2.guard import brakes


def main(argv: Sequence[str] | None = None, *, state: Path | None = None,
         advisor: record.Paths | None = None) -> int:
    parser = argparse.ArgumentParser(description="Clear the bot's 15% pause, or the advisor's hold-off "
                                                 "(or, after an urgent exit, its 10% brake).")
    parser.add_argument("--words", required=True, help="your own words, verbatim")
    parser.add_argument("--pot", choices=("bot", "advisor"), default="bot")
    parser.add_argument("--hold-cash", action="store_true", help="clear the advisor's HOLD-CASH (P25)")
    args = parser.parse_args(argv)
    try:
        if args.hold_cash:
            row = cash.clear_hold(advisor or record.Paths.default(), args.words, datetime.now(timezone.utc))
            print(f"HOLD-CASH cleared with your words, recorded verbatim ({row['at']}). The advisor may "
                  "buy back on paper from its next run: after a switch-off or a dead-man exit at the next London "
                  "open (P26), after an urgent exit by its re-buy rule (R6).")
            return 0
        exited = args.pot == "advisor" and engine.after_exit(advisor or record.Paths.default())
        fresh = brakes.Brakes(state).clear_pause(args.words, pot=args.pot, after_exit=exited)
    except Blocked as why:
        print(f"NOT cleared: {why}")
        return 1
    print(f"Cleared with your words, recorded verbatim. The {args.pot}'s peak restarts at "
          f"£{fresh.peak:,.2f}; its brake is {fresh.level}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

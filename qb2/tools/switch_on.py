"""The "switch back on" step (P25, QT-37; P26, QT-38: one task). A dry run unless told otherwise.

He switched everything off by hand (Mon 7 Dec 2026 07:29 UK). Switching back on, in order:
1. the clock: an internet time server answers and the PC's clock is within 5 seconds (clock.check);
2. the cap: this run is inside QuantBot's cap (capped.verify) -- start it through qb2.tools.capped;
3. re-enable QB2-Recorder ONLY (the one daily run, daily_run.py). QB2-StatusPush stays off: the push is the
   daily run's last step. v1's QuantBot-Daily and QuantBot-Monthly stay off (retired by his own hand);
4. arm the dead-man switch (qb2/advisor/deadman.py) from that moment.
It NEVER clears HOLD-CASH: only his words do (python -m qb2.tools.clear_pause --hold-cash --words "...").
--apply needs his own words (--words), recorded verbatim in the dead-man's file; any failed check refuses
the whole step and nothing changes. docs/runbooks/SWITCH_ON.md says how a box runs it.
CLI: python -m qb2.tools.capped -- python -m qb2.tools.switch_on [--apply --words "..."]
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Callable, Sequence
from datetime import datetime, timezone

from qb2.advisor import cash, deadman, state
from qb2.tools import capped, clock

TASKS = ("QB2-Recorder",)                               # re-enabled, nothing else
OFF_TASKS = ("QB2-StatusPush", "QuantBot-Daily", "QuantBot-Monthly")      # never touched here


def enable_task(name: str) -> str:
    """Windows' own tool, never anything wider than /ENABLE on one named task."""
    done = subprocess.run(["schtasks", "/Change", "/TN", name, "/ENABLE"], capture_output=True, text=True,
                          timeout=60, check=False)
    return f"{name}: {'enabled' if done.returncode == 0 else 'NOT enabled -- ' + (done.stderr or done.stdout).strip()}"


def checks(clock_check: Callable[[], clock.ClockCheck], cap_check: Callable[[], list[str]]) -> list[str]:
    """Why switching on must wait: empty = the clock and the cap are both right."""
    seen, out = clock_check(), []
    if not seen.checked:
        out.append(f"the clock could not be checked ({seen.error})")
    elif seen.suspect:
        out.append(f"the PC's clock is {seen.offset_seconds:+.1f} s out (more than {clock.SUSPECT_OFFSET_SECONDS:g} s)")
    out += [f"not inside the cap: {why}" for why in cap_check()]
    return out


def run(*, apply: bool, words: str, paths: state.Paths, now: datetime,
        clock_check: Callable[[], clock.ClockCheck] = clock.check,
        cap_check: Callable[[], list[str]] = capped.verify,
        enable: Callable[[str], str] = enable_task, say: Callable[[str], None] = print) -> int:
    say("SWITCH ON -- " + ("APPLYING" if apply else "DRY RUN: nothing will change"))
    wrong = checks(clock_check, cap_check)
    say("1-2. clock and cap: " + ("OK" if not wrong else "; ".join(wrong)))
    say(f"3. would re-enable: {', '.join(TASKS)} ({', '.join(OFF_TASKS)} stay off, untouched)")
    on = deadman.armed(paths)
    say("4. dead-man switch: " + (f"already armed since {on['armed_at']}" if on else "would be ARMED from now"))
    hold = cash.holding(paths)
    say(f"   HOLD-CASH: {'SET -- stays set; only his words clear it' if hold else 'not set'}")
    if not apply:
        return 0 if not wrong else 1
    if not words.strip():
        say("REFUSED: --apply needs his own words (--words \"...\"); nothing changed")
        return 2
    if wrong:
        say("REFUSED: fix the checks above first; nothing changed")
        return 2
    done = [enable(name) for name in TASKS]
    for line in done:
        say("   " + line)
    if any("NOT enabled" in line for line in done):
        say("REFUSED: Windows did not enable the task; the dead-man switch was not armed")
        return 2
    if on is None:
        deadman.arm(paths, now, words)
    say("done: the one daily run is back on; the dead-man switch is armed")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Switch QuantBot's one daily run back on (dry run by default).")
    parser.add_argument("--apply", action="store_true", help="really do it (needs --words)")
    parser.add_argument("--words", default="", help="his own words, verbatim")
    args = parser.parse_args(argv)
    return run(apply=args.apply, words=args.words, paths=state.Paths.default(), now=datetime.now(timezone.utc))


if __name__ == "__main__":
    sys.exit(main())

"""The ONE scheduled run a day (PLAN_V3 P26.3, QT-38): 10:20 UK on weekdays, or when the PC is next turned on.

QB2-Recorder starts it with pythonw (no window), and it wraps itself in QuantBot's cap first. In order:
1. the second prices for VWRL's and VWRP's closes (close_feeds.gather);
2. the payouts the core and the ideas are credited with (ideas/run.refresh), the daily store's top-up, then the
   earnings dates (earnings_step.after_daily);
3. the advisor's daily job: the dead-man switch, the stop, the shadows, the weekly review, the way back in,
   and its page (earnings_step.advise -> advisor/daily.py, weather_page.py);
4. the ideas paper pot and its page block (ideas/run.step);
5. the status push, as this run's last step.
No 1-minute, 5-minute or hourly recording, no delay samples, no news: they served the retired bot (P23).

Safe to run twice: each step does its work once per finished session, and a close the provider had not
delivered (BEHIND) is taken by the next run. Every step is guarded: one failing is a warning and never stops
the rest. The log (logs/recorder/run-*.log) opens with "run started" and closes with "run finished"; a log
with no finish line is a killed run. deadman.DONE_LINE is written only when the advisor's job completed --
that line is what makes the day count as run. A run while another holds the lock stands down.
CLI: python -m qb2.tools.daily_run
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from qb2.advisor import deadman, state
from qb2.data import earnings_step
from qb2.data.front_door import StoreLocked, WriterLock
from qb2.ideas import run as ideas
from qb2.ingest import close_feeds
from qb2.tools import governor, record_now, status_push

TARGET_MINUTES = 30.0


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _positions() -> Sequence[Mapping[str, Any]]:
    """The read-only practice client (GET only; the read key, never the order key)."""
    from qb2.execution.t212_client import T212DemoClient
    return T212DemoClient().positions()


def _guarded(name: str, step: Callable[[], object], say: Callable[[str], None]) -> list[str]:
    """Run one step. A fault is said and returned as a warning: it never stops the steps after it."""
    try:
        step()
    except Exception as exc:                  # noqa: BLE001 - logged and counted, never silent
        say(f"  {name} FAILED: {type(exc).__name__}: {exc}")
        return [f"{name}: {type(exc).__name__}: {exc}"]
    return []


def steps(say: Callable[[str], None], today: date) -> list[str]:
    """The day's work; returns its warnings."""
    warnings: list[str] = []

    def advisor(_: datetime, root: Path | None) -> str:
        """The advisor on a clock read NOW, after the top-up, so nothing it issues is back-dated."""
        try:
            told = earnings_step.advise(_utcnow(), root, state.Paths.default())
        except earnings_step.RedLines as red:                   # completed, with something RED to say
            warnings.append(str(red))
            told = str(red)
        except Exception as exc:              # noqa: BLE001 - the advisor did NOT complete: no DONE_LINE
            warnings.append(f"advisor step: {type(exc).__name__}: {exc}")
            return f"Advisor: STOPPED ({exc})"
        say(deadman.DONE_LINE)
        return told

    def paper_ideas() -> None:
        told = ideas.step(_utcnow(), state.Paths.default())
        say("  Ideas: " + " · ".join(told))
        warnings.extend(x for x in told if x.startswith("RED"))

    def push() -> None:
        if (code := status_push.main([])) != 0:
            raise RuntimeError(f"exit {code}: see logs/status_push/push.log")

    warnings += _guarded("second prices", lambda: close_feeds.gather(_utcnow(), _positions, say), say)
    warnings += _guarded("payouts", lambda: say("  " + ideas.refresh(_utcnow(), ideas.beside(state.Paths.default()))), say)
    warnings += _guarded("daily store", lambda: say("  " + earnings_step.after_daily(_utcnow(), advisor=advisor)), say)
    warnings += _guarded("ideas", paper_ideas, say)
    warnings += _guarded("old logs", lambda: record_now.rotate_logs(today=today), say)
    return warnings + _guarded("status push", push, say)


def main(argv: Sequence[str] | None = None) -> int:
    """The one entry point QB2-Recorder starts. 0 = clean, 1 = finished with warnings."""
    if (code := governor.run_capped("qb2.tools.daily_run", argv)) is not None:      # inside the cap, always
        return code
    clock, log = time.monotonic(), record_now.RunLog(now=_utcnow())
    try:
        lock = WriterLock(record_now.RECORDER_LOCK)
        lock.__enter__()
    except StoreLocked as held:
        log.write(f"  another run is already going -- standing down. {held}")
        log.finish(0)
        return 0
    try:
        warnings = steps(log.write, log.started.astimezone(deadman.UK).date())
    finally:
        lock.__exit__(None, None, None)
    minutes = (time.monotonic() - clock) / 60
    log.write(f"  the whole run took {minutes:.1f} min (target under {TARGET_MINUTES:.0f})")
    if minutes > TARGET_MINUTES:
        warnings.append(f"the run took {minutes:.0f} minutes, over its {TARGET_MINUTES:.0f}-minute target")
    if warnings:
        log.write("FINISHED WITH WARNINGS:")
        for warning in warnings:
            log.write(f"  ! {warning}")
    log.finish(1 if warnings else 0)
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())

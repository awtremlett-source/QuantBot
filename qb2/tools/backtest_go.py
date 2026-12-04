"""Back-testing ENDED (PLAN_V3 P24, QT-37A): a back-test starts only on the operator's own fresh words.

His words, Fri 4 Dec 2026, 19:50-19:52 UK: "why am i still having backtests run? remove them please"
. "some are still running and started just now, please remove them" . "Lets run the removal part
right now."

A LOCK, not a promise. Every back-test entry point -- each ``main()`` in qb2/research and the
firewall's ``load``/``score`` -- calls ``governor.assert_capped(backtest=True)``, which calls
``require()`` here FIRST: no GO file, or a GO file without his words or dated more than 24 hours ago
(or in the future), and it refuses in one plain line and exits non-zero, before any work.

The GO file is data/research/BACKTEST_GO.json: {"words": "<his words, verbatim>", "said_at":
"<ISO 8601 with its UTC offset>"}. NOTHING in the code writes it (wall:
tests/qb2/test_qt37a_backtest_lock.py): only a box quoting his words creates it.
The daily forward work -- the advisor's daily step, shadow-rule scoring on live prices, the weather
gauge, the status push, the recorder -- never asks for it, so it runs unblocked.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from qb2.tools import capped

REPO_ROOT = Path(__file__).resolve().parents[2]
GO_FILE = REPO_ROOT / "data" / "research" / "BACKTEST_GO.json"
FRESH = timedelta(hours=24)       # QT-37A's box: a GO lasts 24 hours, then lapses
SKEW = timedelta(minutes=5)       # a clock a little ahead is not a date in the future
MIN_WORDS = 3                     # "ok" is not his words
NO_GO = 4                         # exit code: refused for want of his GO, nothing ran


def refusal(text: str | None, now: datetime) -> str | None:
    """Why this GO file's text does not let a back-test start, or None if it does."""
    if text is None:
        return "there is no GO file"
    try:
        go = json.loads(text)
    except json.JSONDecodeError:
        return "the GO file is not readable JSON"
    if not isinstance(go, dict):
        return "the GO file is not a JSON object"
    words = go.get("words")
    if not isinstance(words, str) or len(words.split()) < MIN_WORDS:
        return f"the GO file does not hold his words (at least {MIN_WORDS} words)"
    try:
        said = datetime.fromisoformat(str(go.get("said_at")))
    except ValueError:
        return "the GO file has no readable said_at date"
    if said.tzinfo is None:
        return "the GO file's said_at has no UTC offset"
    if said > now + SKEW:
        return f"the GO file is dated in the future ({said.isoformat()})"
    if now - said > FRESH:
        return f"the GO file is older than 24 hours (said {said.isoformat()})"
    return None


def require(go_file: Path | None = None, now: datetime | None = None) -> None:
    """Carry on only with his fresh GO; otherwise one plain line and a non-zero exit."""
    path = GO_FILE if go_file is None else go_file
    text = path.read_text(encoding="utf-8") if path.is_file() else None
    why = refusal(text, now or datetime.now(timezone.utc))
    if why is not None:
        capped.log(                        # the cap log is the record; pythonw has no window
            f"REFUSED -- back-testing ended (PLAN_V3 P24); a back-test starts only with "
            f"his own words in {path.name}, dated within 24 hours: {why}")
        raise SystemExit(NO_GO)

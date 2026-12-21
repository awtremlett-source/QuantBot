"""Real money is OFF until his express words (PLAN_V3 P26, QT-38): a lock on every door to a real account.

His words, Tue 8 Dec 2026: "Please make sure there is no Real money involved at all untill i give
express permission".

A door is any code that could talk to an account that is not the PRACTICE one, or arm the order sender.
Each asks :func:`require` (or :func:`guard_url`, for an address) FIRST. Without data/REAL_MONEY_GO.json
holding his words, dated within 24 hours, it refuses in one plain line and a non-zero exit. The doors:
  t212_client.T212DemoClient(base_url) and t212_client.urllib_transport(url): every read;
  anchors.assert_demo_url (each order and account call), anchors.AnchorOrderClient(base_url) and
  anchors.refuse_host_overrides (a T212_* setting that points elsewhere);
  sender.send once ARMED (sell_crossed goes through it).
The practice-only checks at those doors are untouched and run AFTER this one: a GO opens this lock and
nothing else, so it is never a way round them. The GO file's rules are backtest_go.refusal's, one copy.
NOTHING in the code writes the file (wall: tests/wall/test_real_money_wall.py).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from qb2.tools import backtest_go, capped

GO_FILE = Path(__file__).resolve().parents[2] / "data" / "REAL_MONEY_GO.json"
PRACTICE_HOST = "demo.trading212.com"
NO_GO = 5                         # exit code: refused for want of his express words, nothing ran
OFF = "Real money: OFF — never used."


def refusal(go_file: Path | None = None, now: datetime | None = None) -> str | None:
    """Why the lock is shut, or None when his fresh words are on file."""
    path = GO_FILE if go_file is None else go_file
    text = path.read_text(encoding="utf-8") if path.is_file() else None
    return backtest_go.refusal(text, now or datetime.now(timezone.utc))


def require(door: str, go_file: Path | None = None, now: datetime | None = None) -> None:
    """Carry on only with his fresh, express words; otherwise one plain line and a non-zero exit."""
    if (why := refusal(go_file, now)) is not None:
        capped.log(f"REFUSED -- real money is OFF (PLAN_V3 P26): {door} opens only with his own words in "
                   f"{GO_FILE.name}, dated within 24 hours: {why}")
        raise SystemExit(NO_GO)


def practice(url: str) -> bool:
    """Is this address the practice server, exactly? A look-alike host is not."""
    parts = urlsplit(url)
    return (parts.scheme == "https" and parts.hostname == PRACTICE_HOST and parts.port in (None, 443)
            and not parts.username and not parts.password)


def guard_url(url: str, door: str) -> None:
    """An address that is not the practice server is a door to real money. It is never echoed."""
    if not practice(url):
        require(f"{door} (an address that is not the practice server)")


def line() -> str:
    """The first line of every page and report he reads. With words on file it says so, never OFF."""
    return OFF if refusal() is not None else ("Real money: his words are on file (last 24 hours) — "
                                              "nothing is built that could use them.")

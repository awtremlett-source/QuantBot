"""QT-38 Part B (P26): every door that could reach a real account refuses without his express words.

"Please make sure there is no Real money involved at all untill i give express permission" (8 Dec 2026).
The real-money hostname may not be written even here (tests/wall), so a stand-in address is used.
No test calls the network: the transport's socket is trapped. Red first: docs/reports/QT-38_redfirst_B.txt.
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from qb2.execution import anchors, sender, t212_client
from qb2.execution.t212_client import Credentials, ReadOnlyViolation, T212DemoClient
from qb2.tools import capped, real_money_go

ELSEWHERE = "https://real.example.com/api/v0"
LOOKALIKE = "https://demo.trading212.com.example.com/api/v0"
FAKE = Credentials(key="key-not-real", secret="secret-not-real")
ORDER = sender.OrderRequest("ISFl_EQ", sender.SELL, 1.0, "LSE", 7.0, 10.0)


@pytest.fixture
def shut(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """No GO file, a tmp log, and a network that fails the test if anything reaches it."""
    monkeypatch.setattr(real_money_go, "GO_FILE", tmp_path / "REAL_MONEY_GO.json")
    monkeypatch.setattr(capped, "LOG", tmp_path / "cap.log")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("reached the network"))
    return tmp_path


def _armed_sender() -> object:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sender, "ARMED", True)
        return sender.send(ORDER, market_is_open=True, place=lambda r: "placed")


DOORS: dict[str, Callable[[], object]] = {
    "the read client's address": lambda: T212DemoClient(credentials=FAKE, base_url=ELSEWHERE),
    "a look-alike of the practice address": lambda: T212DemoClient(credentials=FAKE, base_url=LOOKALIKE),
    "the read transport": lambda: t212_client.urllib_transport("GET", ELSEWHERE + "/equity/positions", {}),
    "every order call's address check": lambda: anchors.assert_demo_url(ELSEWHERE + "/equity/x"),
    "the order client's address": lambda: anchors.AnchorOrderClient(FAKE, base_url=ELSEWHERE),
    "a setting that says live": lambda: anchors.refuse_host_overrides({"T212_ENV": "live"}, Path("none")),
    "a setting holding another address": lambda: anchors.refuse_host_overrides({"T212_URL": ELSEWHERE}, Path("none")),
    "the sender once armed": _armed_sender,
}


@pytest.mark.parametrize("door", sorted(DOORS))
def test_each_door_refuses_in_one_line_and_a_non_zero_exit(door: str, shut: Path,
                                                           capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        DOORS[door]()
    assert stopped.value.code == real_money_go.NO_GO != 0
    said = capsys.readouterr().err.strip().splitlines()
    assert len(said) == 1 and "REFUSED -- real money is OFF (PLAN_V3 P26)" in said[0], said
    assert "example.com" not in said[0]                                    # the bad address is never echoed


def _go(folder: Path, words: str, said: datetime) -> None:
    (folder / "REAL_MONEY_GO.json").write_text(json.dumps({"words": words, "said_at": said.isoformat()}),
                                               encoding="utf-8")


def test_a_go_is_never_a_way_round_the_practice_only_checks(shut: Path) -> None:
    """With his words on file the older checks still refuse every address that is not practice."""
    _go(shut, "yes use real money now", datetime.now(timezone.utc))
    with pytest.raises(ReadOnlyViolation):
        T212DemoClient(credentials=FAKE, base_url=ELSEWHERE)
    for call in (lambda: anchors.assert_demo_url(ELSEWHERE), lambda: anchors.assert_demo_url(LOOKALIKE),
                 lambda: anchors.AnchorOrderClient(FAKE, base_url=ELSEWHERE),
                 lambda: anchors.refuse_host_overrides({"T212_ENV": "live"}, Path("none"))):
        with pytest.raises(anchors.LiveServerRefused):
            call()
    with pytest.raises(sender.NotArmed):                                   # still disarmed
        sender.send(ORDER, market_is_open=True)


def test_old_or_thin_words_do_not_open_it(shut: Path) -> None:
    now = datetime(2026, 12, 21, 23, 0, tzinfo=timezone.utc)
    path = shut / "REAL_MONEY_GO.json"
    assert real_money_go.refusal(path, now) == "there is no GO file"
    _go(shut, "ok", now)
    assert "does not hold his words" in str(real_money_go.refusal(path, now))
    _go(shut, "yes use real money now", now - timedelta(hours=25))
    assert "older than 24 hours" in str(real_money_go.refusal(path, now))
    _go(shut, "yes use real money now", now - timedelta(hours=1))
    assert real_money_go.refusal(path, now) is None


def test_the_practice_server_is_not_locked(shut: Path) -> None:
    T212DemoClient(credentials=FAKE)
    anchors.assert_demo_url(anchors.DEMO_BASE_URL + "/equity/account/summary")
    anchors.refuse_host_overrides({"T212_ENV": "demo"}, Path("none"))


def test_the_line_he_reads_never_says_off_when_words_are_on_file(shut: Path) -> None:
    assert real_money_go.line() == "Real money: OFF — never used."
    _go(shut, "yes use real money now", datetime.now(timezone.utc))
    assert "OFF" not in real_money_go.line()


def test_it_is_the_first_line_of_both_pages(shut: Path) -> None:
    from qb2.advisor import page
    from qb2.tools import status_push
    now = datetime(2026, 12, 21, 23, 0, tzinfo=timezone.utc)
    advisor = page.build(now, arm=None, days=[], suggestions=[], runs=[], shadows=[], status={})
    status = status_push.build_status(shut / "manifest.jsonl", shut / "logs", now, clean_root=shut)
    assert [p.splitlines()[0] for p in (advisor, status)] == [real_money_go.OFF] * 2

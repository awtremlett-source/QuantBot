"""QT-12S: the status file and its push to the "status" branch (one push a day since QT-38, P26).

Each premortem failure has its own test: a secret in the file, a push that lands on main or carries other
files, a push that fails quietly, and a job that could collide with the daily run. What the page says about
the one run a day is in test_qt38_daily_run.py.
"""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from qb2.tools import status_push

# 18:55 UK on Thu 8 Oct 2026: London has closed, the US is open.
NOW = datetime(2026, 10, 8, 17, 55, tzinfo=timezone.utc)
def _logs(tmp_path: Path) -> Path:
    folder = tmp_path / "recorder"
    folder.mkdir()
    (folder / "run-2026-10-08T171242.log").write_text(
        "==== run started 2026-10-08T16:12:42+00:00\n"
        "     started in directory: C:\\Users\\someone\\TRADING\n"
        "==== run finished exit=0 at 2026-10-08T16:15:00+00:00\n", encoding="utf-8")
    return folder


def test_status_names_the_last_run_and_carries_no_paths_from_outside_the_repo(tmp_path: Path) -> None:
    text = status_push.build_status(_logs(tmp_path), NOW, clean_root=tmp_path)
    assert "Updated at: 2026-10-08 18:55 (UK)" in text
    assert "started Thu 08 Oct 17:12, finished 17:15, exit 0, advisor step NOT completed" in text
    assert "C:\\" not in text and "someone" not in text
    assert status_push.secret_hits(text, {}) == []


# ------------------------------------------------------------- secret scan --

def test_a_planted_key_is_refused_and_logged_loudly(tmp_path: Path) -> None:
    status = tmp_path / "recorder_status.md"
    fake = "fAkE0key1ZZ9plantedQ7w8e9r0t1y2u3"
    status.write_text(f"# status\nkey: {fake}\n", encoding="utf-8")
    calls: list[list[str]] = []
    code = status_push.publish(status, tmp_path / "push.log", tmp_path,
                               env_values={}, git=lambda a, **k: calls.append(a))
    assert code != 0 and calls == []              # nothing reached git
    log = (tmp_path / "push.log").read_text(encoding="utf-8")
    assert "REFUSED" in log and fake not in log


@pytest.mark.parametrize("text", [
    "T212_API_KEY=abc123",                      # an .env name with a value
    "token is s3cr3tvalue here",                # a value that is in .env
    "see C:\\Users\\someone\\TRADING\\.env",    # a path outside the repo
])
def test_other_secret_shapes_are_caught(text: str) -> None:
    assert status_push.secret_hits(text, {"T212_API_SECRET": "s3cr3tvalue"})


def test_the_scan_never_repeats_the_secret() -> None:
    hits = status_push.secret_hits("x s3cr3tvalue", {"T212_API_SECRET": "s3cr3tvalue"})
    assert hits and all("s3cr3tvalue" not in h for h in hits)


# ------------------------------------------------- the push: target and files --

def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, text=True,
                          capture_output=True).stdout.strip()


@pytest.fixture()
def repo(tmp_path: Path) -> tuple[Path, Path]:
    remote = tmp_path / "remote.git"
    work = tmp_path / "work"
    _git(tmp_path, "init", "--bare", "-b", "main", str(remote))
    _git(tmp_path, "init", "-b", "main", str(work))
    _git(work, "config", "user.name", "t")
    _git(work, "config", "user.email", "t@example.invalid")
    (work / "code.py").write_text("x = 1\n", encoding="utf-8")
    (work / "other.txt").write_text("not for the status branch\n", encoding="utf-8")
    _git(work, "add", "code.py")
    _git(work, "commit", "-m", "main")
    _git(work, "remote", "add", "origin", str(remote))
    _git(work, "push", "origin", "main")
    return work, remote


def test_push_lands_only_the_status_file_on_the_status_branch(
        repo: tuple[Path, Path], tmp_path: Path) -> None:
    work, remote = repo
    main_before = _git(remote, "rev-parse", "refs/heads/main")
    head_before, porcelain_before = _git(work, "rev-parse", "HEAD"), _git(work, "status", "--porcelain")
    status = tmp_path / "recorder_status.md"
    for n in (1, 2):                              # twice: still ONE commit
        status.write_text(f"# status {n}\n", encoding="utf-8")
        assert status_push.publish(status, tmp_path / "push.log", work, env_values={}) == 0
    assert _git(remote, "rev-parse", "refs/heads/main") == main_before
    assert _git(remote, "ls-tree", "-r", "--name-only", "status") == "status/recorder_status.md"
    assert _git(remote, "rev-list", "--count", "status") == "1"
    assert _git(remote, "show", "status:status/recorder_status.md") == "# status 2"
    assert _git(work, "rev-parse", "HEAD") == head_before
    assert _git(work, "status", "--porcelain") == porcelain_before   # index untouched
    assert status_push.STATUS_REF == "refs/heads/status"


def test_a_failed_push_exits_non_zero_and_logs_it(repo: tuple[Path, Path],
                                                  tmp_path: Path) -> None:
    work, _ = repo
    _git(work, "remote", "set-url", "origin", str(tmp_path / "no-such-remote.git"))
    status = tmp_path / "recorder_status.md"
    status.write_text("# status\n", encoding="utf-8")
    log = tmp_path / "logs" / "push.log"
    assert status_push.publish(status, log, work, env_values={}) != 0
    assert "PUSH FAILED" in log.read_text(encoding="utf-8")


# --------------------------------------------- never in the recorder's way --

def test_the_job_never_takes_the_recorder_lock_or_writes_data() -> None:
    source = Path(status_push.__file__).read_text(encoding="utf-8")
    assert "WriterLock" not in source and "recorder.lock" not in source
    data = status_push.REPO_ROOT / "data"
    for target in (status_push.STATUS_FILE, status_push.PUSH_LOG):
        assert data not in target.parents

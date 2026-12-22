"""The status page, pushed to GitHub so the mentor can read it (QT-12S; one push a day since QT-38, P26).

Operator, 2026-10-08: "can the recorder automatically push every set interval
and then you can check it automatically?"

The daily run (daily_run.py) calls :func:`main` as its last step; QB2-StatusPush, the hourly task that used to,
stays Disabled. It:

1. reads the run logs and the daily store's and the earnings step's own markers, READ-ONLY. It never takes the
   recorder's lock and never writes data/;
2. writes a small plain-words file to logs/status_push/recorder_status.md;
3. scans it for anything secret-shaped and refuses to push if it finds one;
4. pushes ONLY that file and the advisor's page to the orphan branch "status": one commit, rebuilt and
   force-pushed each time, made with git plumbing so main's history, index and working tree are never touched.

Hourly runs, 1-minute and 5-minute bars, the delay samples and the 5-minute clean store ended with P26: the
page says so once, and nothing here can go RED for them.

Every outcome is a line in logs/status_push/push.log; a failure exits non-zero.

CLI: ``python -m qb2.tools.status_push [--no-push]``
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from qb2.advisor.deadman import DONE_LINE
from qb2.data import daily_step, earnings_step
from qb2.tools import governor, quiet, real_money_go, run_times

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "logs" / "status_push"
STATUS_FILE = OUT_DIR / "recorder_status.md"
PUSH_LOG = OUT_DIR / "push.log"
RECORDER_LOGS = REPO_ROOT / "logs" / "recorder"

STATUS_REF = "refs/heads/status"           # never main: the only ref we push
STATUS_PATH = ("status", "recorder_status.md")
ADVISOR_PAGE = REPO_ROOT / "logs" / "advisor" / "advisor.md"    # QT-23 D: beside it, same scan
BOT_POT_PAGE, WEATHER_PAGE = ADVISOR_PAGE.parent / "bot_pot.md", ADVISOR_PAGE.parent / "weather.md"   # QT-29 B4 (frozen, QT-36 C1); QT-36 D2
IDEAS_PAGE = ADVISOR_PAGE.parent / "ideas.md"                    # QT-38 F6
REMOTE = "origin"

UK = ZoneInfo("Europe/London")
Git = Callable[..., object]


def _uk(moment: datetime) -> datetime:
    return moment.astimezone(UK)


def last_run(log_dir: Path) -> str:
    """Start, end and outcome of the newest run, in UK time."""
    logs = sorted(log_dir.glob("run-*.log")) if log_dir.is_dir() else []
    if not logs:
        return "none logged"
    started = finished = exit_code = None
    lines = logs[-1].read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines:
        if line.startswith("==== run started "):
            started = datetime.fromisoformat(line.split()[-1])
        elif line.startswith("==== run finished exit="):
            exit_code = line.split("exit=")[1].split()[0]
            finished = datetime.fromisoformat(line.split()[-1])
    begin = f"started {_uk(started):%a %d %b %H:%M}" if started else "start not logged"
    advisor = f"advisor step {'completed' if DONE_LINE in lines else 'NOT completed'}"
    if finished is None:
        return f"{begin}, {advisor}, still going when this was written (this page is its last step)"
    return f"{begin}, finished {_uk(finished):%H:%M}, exit {exit_code}, {advisor}"


def build_status(log_dir: Path, now: datetime, clean_root: Path | None = None) -> str:
    """The whole status file, in plain words. Reads; never writes."""
    return "\n".join([real_money_go.line(), "", "# QuantBot status", "",
                      f"- Updated at: {_uk(now):%Y-%m-%d %H:%M} (UK)",
                      f"- Last daily run: {last_run(log_dir)}",
                      run_times.judge(run_times.starts_today(log_dir, now), now),
                      f"- {daily_step.status_line(now, clean_root=clean_root)}",
                      f"- {earnings_step.status_line(now, clean_root=clean_root)}",
                      "- One run a day, 10:20 UK on weekdays or when the PC is next turned on (P26). The hourly "
                      "runs and the 1-minute and 5-minute data ended on purpose: nothing is missing.", ""])


_KEY_SHAPED = re.compile(r"[A-Za-z0-9_\-+/=]{24,}")
_NAMED = re.compile(r"\b[A-Z][A-Z0-9_]*(KEY|SECRET|TOKEN|PASS|PASSWORD)\b\s*[:=]\s*\S")
_ABS_PATH = re.compile(r"[A-Za-z]:\\|/Users/|/home/")


def secret_hits(text: str, env_values: Mapping[str, str]) -> list[str]:
    """Why this text must not be pushed. Says WHAT was found, never the value."""
    hits = [f"a value from .env ({name})" for name, value in env_values.items()
            if len(value) >= 6 and value in text]
    hits += [f".env name with a value ({name})" for name in env_values
             if re.search(rf"\b{re.escape(name)}\s*[:=]\s*\S", text)]
    for n, line in enumerate(text.splitlines(), 1):
        if any(re.search(r"\d", t) and re.search(r"[A-Za-z]", t)
               for t in _KEY_SHAPED.findall(line)):
            hits.append(f"key-shaped string on line {n}")
        if _NAMED.search(line):
            hits.append(f"secret-named assignment on line {n}")
        if _ABS_PATH.search(line):
            hits.append(f"file path outside the repo on line {n}")
    return hits


def _log(log: Path, line: str) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with log.open("a", encoding="utf-8") as fh:
        fh.write(f"{stamp} {line}\n")
    try:
        print(line)
    except (OSError, ValueError, AttributeError):
        pass                        # pythonw has no stdout; the log is the record


def _run_git(args: list[str], *, cwd: Path, stdin: str | None = None) -> str:
    # Bytes, not text: text mode on Windows writes each newline as CR LF,
    # which put a carriage return inside every tree entry's name (seen in test).
    done = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          timeout=120, input=None if stdin is None else stdin.encode(), **quiet.no_window())
    return done.stdout.decode("utf-8", errors="replace").strip()


def publish(status: Path, log: Path, repo: Path, *, env_values: Mapping[str, str],
            git: Git = _run_git, extra: Sequence[Path] = ()) -> int:
    """Scan, then push ``status`` (and each ``extra`` page that exists) alone to STATUS_REF."""
    files = [(STATUS_PATH[1], status), *((p.name, p) for p in extra if p.is_file())]
    hits = [h if name == STATUS_PATH[1] else f"{name}: {h}" for name, p in files
            for h in secret_hits(p.read_text(encoding="utf-8"), env_values)]
    if hits:
        _log(log, "REFUSED to push: " + "; ".join(hits))
        return 2
    try:
        def out(*args: str, stdin: str | None = None) -> str:
            return str(git(list(args), cwd=repo, stdin=stdin))
        # Plumbing only: objects are written, but no index, no checkout, no
        # branch switch -- main's working tree cannot be disturbed.
        inner = out("mktree", stdin="".join(f"100644 blob {out('hash-object', '--no-filters', '-w', str(p))}"
                                            f"\t{name}\n" for name, p in files))   # exact bytes
        tree = out("mktree", stdin=f"040000 tree {inner}\t{STATUS_PATH[0]}\n")
        commit = out("commit-tree", tree, "-m", "recorder status")   # no parent
        out("push", "--force", REMOTE, f"{commit}:{STATUS_REF}")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        raw = getattr(exc, "stderr", None) or str(exc)
        detail = (raw.decode("utf-8", errors="replace") if isinstance(raw, bytes)
                  else str(raw)).strip().splitlines()
        _log(log, f"PUSH FAILED: {detail[-1] if detail else type(exc).__name__}")
        return 1
    _log(log, f"pushed {', '.join(f'{STATUS_PATH[0]}/{name}' for name, _ in files)} to {STATUS_REF}")
    return 0


def advisor_page(out: Path, pages: Sequence[Path] = (ADVISOR_PAGE, WEATHER_PAGE, IDEAS_PAGE, BOT_POT_PAGE)) -> Path:
    """The advisor's page, the weather block (QT-36 D2), the ideas (QT-38 F6) and the bot pot's frozen block, written to ``out``."""
    if not (parts := [p.read_text(encoding="utf-8").rstrip("\n") for p in pages if p.is_file()]):
        return pages[0]                  # no page yet: publish skips a missing one, never a stale copy
    out.write_text("\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    return out


def main(argv: Sequence[str] | None = None) -> int:
    if (code := governor.run_capped("qb2.tools.status_push", argv)) is not None:   # QT-23R: in the cap
        return code
    from qb2.execution.t212_client import read_env_file

    args = list(sys.argv[1:] if argv is None else argv)
    try:
        text = build_status(RECORDER_LOGS, datetime.now(timezone.utc))
        STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATUS_FILE.write_text(text, encoding="utf-8", newline="\n")
        page = advisor_page(OUT_DIR / ADVISOR_PAGE.name)
    except Exception as exc:        # logged, never silent (Scar #12)
        _log(PUSH_LOG, f"STATUS FAILED: {type(exc).__name__}: {exc}")
        return 1
    if "--no-push" in args:
        _log(PUSH_LOG, "status written, push skipped (--no-push)")
        return 0
    return publish(STATUS_FILE, PUSH_LOG, REPO_ROOT, env_values=read_env_file(), extra=[page])


if __name__ == "__main__":
    sys.exit(main())

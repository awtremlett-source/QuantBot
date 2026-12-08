"""QT-37 Part D: no console window from a scheduled run.

His words (Fri 4 Dec 2026, 19:51 UK): "it keeps opening console line everytime. any way to get it to stop?"
The scheduled tasks start pythonw.exe, which has no console. A console program it starts (git.exe,
python.exe) gets a NEW console -- the window he sees. ``CREATE_NO_WINDOW`` (0x08000000) gives the child a
console that is never shown. Not ``DETACHED_PROCESS``: the child keeps a console, so nothing that expects
one breaks. Exit codes are untouched.
Measured here (QT-37, docs/reports/QT-37.md): a no-window child whose streams are NOT given explicitly
loses its output (it writes to its own hidden console). Calls that capture their output are safe as they
are; a pass-through call (capped's child, governor's relaunch) also hands the child this process's own
three streams -- the same handles it would have inherited -- so stdin, stdout and stderr are unchanged.
* :func:`no_window` -- merge into any subprocess call on a scheduled path (``**quiet.no_window()``).
* :func:`streams` -- this process's own stdin/stdout/stderr, for a call that passes output through.
* :func:`run` -- ``subprocess.run`` with both: the pass-through default for an injectable runner.
tests/qb2/test_qt37_quiet.py fails if a subprocess call reachable from QB2-Recorder or QB2-StatusPush
lacks it.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from typing import Any, TypedDict

CREATE_NO_WINDOW = 0x08000000


class NoWindow(TypedDict, total=False):
    creationflags: int


class Streams(TypedDict):
    stdin: int | None
    stdout: int | None
    stderr: int | None


def no_window(platform: str = sys.platform) -> NoWindow:
    """``creationflags=CREATE_NO_WINDOW`` on Windows; nothing elsewhere."""
    return {"creationflags": CREATE_NO_WINDOW} if platform == "win32" else {}


def _fileno(name: str) -> int | None:
    handle = getattr(sys, f"__{name}__", None)
    try:
        return handle.fileno() if handle is not None else None
    except (AttributeError, OSError, ValueError):           # no real file behind it: inherit as before
        return None


def streams() -> Streams:
    """This process's own three streams, by file number (None where it has none: pythonw)."""
    return Streams(stdin=_fileno("stdin"), stdout=_fileno("stdout"), stderr=_fileno("stderr"))


def run(args: Sequence[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
    """``subprocess.run`` with no window and the streams passed through; the caller's kwargs win."""
    return subprocess.run(list(args), **{**no_window(), **streams(), **kwargs})

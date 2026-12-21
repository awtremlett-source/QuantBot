"""The wall, P26 (QT-38): no code writes the real-money GO file, and only its reader names it."""

from __future__ import annotations

import os
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
READER = "qb2/tools/real_money_go.py"
SKIPPED = frozenset({".git", ".claude", ".venv", ".venv-qb2", ".venv-ui", "data", "logs", "docs", "tests",
                     "__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache"})
CODE = frozenset({".py", ".bat", ".cmd", ".ps1", ".sh"})


def namers(root: Path) -> list[str]:
    """Every code file outside the tests that names the GO file."""
    out: list[str] = []
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = sorted(d for d in subfolders if d not in SKIPPED)
        out += [path.relative_to(root).as_posix() for path in (Path(folder) / n for n in sorted(names))
                if path.suffix in CODE and "REAL_MONEY_GO" in path.read_text(encoding="utf-8", errors="replace")]
    return out


def test_only_the_reader_names_the_go_file_and_it_cannot_write() -> None:
    assert namers(REPO_ROOT) == [READER]
    source = (REPO_ROOT / READER).read_text(encoding="utf-8")
    assert not re.search(r"write_text|write_bytes|\.open\(|\bopen\(|json\.dump|touch\(", source)


def test_the_wall_goes_red_on_a_planted_writer(tmp_path: Path) -> None:
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "maker.ps1").write_text("Set-Content data/REAL_MONEY_GO.json x\n", encoding="utf-8")
    assert namers(tmp_path) == ["tools/maker.ps1"]

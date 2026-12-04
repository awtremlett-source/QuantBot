"""The S5b safety test's inputs (QT-36 B1): only what docs/research/S5b_failsafe_prereg.md names.

Fetched once and kept OUTSIDE the trading store, in data/research/failsafe/, each file's source, fetch time and
SHA-256 in manifest.json; :func:`load` refuses a file that no longer matches. ^VIX, RSP and SPY are Yahoo daily
closes (yfinance, adjusted); BAMLH0A0HYM2 is FRED's own CSV; the Bank Rate is the Bank of England's series
IUDBEDR from its own database. A source that cannot be fetched is recorded as missing, never guessed.
The S5 index paths are NOT fetched again: qb2/research/brake_replay.load reads S5's own files.

CLI: python -m qb2.tools.capped --clear-of-schedule -- python -m qb2.research.failsafe_data
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import urllib.request
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from qb2.tools.governor import assert_capped
REPO_ROOT = Path(__file__).resolve().parents[2]
FOLDER = REPO_ROOT / "data" / "research" / "failsafe"
YAHOO = ("^VIX", "RSP", "SPY")
FRED = ("BAMLH0A0HYM2", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2")
BOE = ("IUDBEDR", "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
       "&Datefrom=01/Jan/2003&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
START = "2003-01-01"
Fetch = Callable[[str], pd.Series]


def _yahoo(symbol: str) -> pd.Series:
    import yfinance as yf

    frame = yf.Ticker(symbol).history(start=START, interval="1d", auto_adjust=True)
    days = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
    return pd.Series(frame["Close"].to_numpy(dtype=float), index=days).dropna()


def _text(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research script)"})
    with urllib.request.urlopen(request, timeout=60) as reply:      # noqa: S310 -- fixed https sources
        return str(reply.read().decode("utf-8-sig"))


def parse_fred(text: str) -> pd.Series:
    frame = pd.read_csv(io.StringIO(text))
    values = pd.to_numeric(frame.iloc[:, 1], errors="coerce")        # FRED writes "." for no value
    return pd.Series(values.to_numpy(dtype=float), index=pd.to_datetime(frame.iloc[:, 0])).dropna()


def parse_boe(text: str) -> pd.Series:
    frame = pd.read_csv(io.StringIO(text))
    days = pd.to_datetime(frame.iloc[:, 0], dayfirst=True)
    return pd.Series(pd.to_numeric(frame.iloc[:, 1]).to_numpy(dtype=float), index=days).sort_index()


def _fetch(name: str) -> pd.Series:
    if name in YAHOO:
        return _yahoo(name)
    if name == FRED[0]:
        return parse_fred(_text(FRED[1]))
    if name == BOE[0]:
        return parse_boe(_text(BOE[1]))
    raise ValueError(f"{name} is not named in the pre-registration")


def source_of(name: str) -> str:
    return {FRED[0]: FRED[1], BOE[0]: BOE[1]}.get(name, f"Yahoo Finance via yfinance ({name}, adjusted)")


def store(fetch: Fetch = _fetch, folder: Path = FOLDER) -> dict[str, dict[str, str]]:
    """Fetch every named input once; write CSVs and the manifest. A failed source is written down."""
    folder.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, str]] = {}
    for name in (*YAHOO, FRED[0], BOE[0]):
        at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            series = fetch(name)
        except (OSError, ValueError, KeyError) as why:
            manifest[name] = {"missing": f"{type(why).__name__}: {why}", "source": source_of(name),
                              "fetched_at": at}
            print(f"{name}: MISSING ({why})", file=sys.stderr)
            continue
        target = folder / f"{name.replace('^', '')}.csv"
        days = pd.DatetimeIndex(series.index)
        pd.DataFrame({"date": [d.date().isoformat() for d in days],
                      "value": series.to_numpy(dtype=float)}).to_csv(target, index=False)
        manifest[name] = {"file": target.name, "rows": str(len(series)), "first": str(days.min().date()),
                          "last": str(days.max().date()), "source": source_of(name), "fetched_at": at,
                          "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def load(folder: Path = FOLDER) -> tuple[dict[str, pd.Series], dict[str, dict[str, str]]]:
    """The stored inputs (a missing one is simply absent), refused if a file no longer matches its SHA."""
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    out = {}
    for name, row in manifest.items():
        if "file" not in row:
            continue
        raw = (folder / row["file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"{row['file']} no longer matches its manifest SHA-256")
        frame = pd.read_csv(folder / row["file"])
        out[name] = pd.Series(frame["value"].to_numpy(dtype=float), index=pd.to_datetime(frame["date"]))
    return out, manifest


def main(argv: Sequence[str] | None = None) -> int:
    assert_capped(backtest=True)
    for name, row in store().items():
        print(name, {k: v for k, v in row.items() if k != "source"})
    return 0


if __name__ == "__main__":
    sys.exit(main())

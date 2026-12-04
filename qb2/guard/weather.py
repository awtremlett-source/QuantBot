"""The weather gauge (P23, QT-36): five danger signals, a score, CALM / UNSETTLED / STORMY.

Pre-registered in docs/research/S5b_failsafe_prereg.md before any history was read; every figure below is
fixed there. One owner: the S5b replay (qb2/research/failsafe_replay.py) and the live advisor read it.

Each signal is a series on its input's own dates: 1.0 in danger, 0.0 not, NaN **missing** (no data: excluded,
never guessed). :func:`as_of` reads it for a session on rows dated strictly BEFORE that session ("the previous
close only"), and a row older than ``FRESH_DAYS`` calendar days reads missing (P10's own VIX rule). The score
counts the signals in danger, so a missing signal adds nothing and can never cause an exit by itself.

G1 ^VIX above 30, or up 50% over 10 sessions · G2 the fund below its 200-day average · G3 RSP/SPY below its
200-day average · G4 the high-yield spread (FRED BAMLH0A0HYM2) up 1.5 points or more over 60 sessions ·
G5 the 60-session average pairwise correlation of the S5 index set above its own 2-year 80th percentile.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

SIGNALS = ("G1", "G2", "G3", "G4", "G5")
CALM, UNSETTLED, STORMY = "CALM", "UNSETTLED", "STORMY"
VIX_HIGH, VIX_JUMP, VIX_JUMP_SESSIONS = 30.0, 1.5, 10
AVERAGE = 200
SPREAD_RISE, SPREAD_SESSIONS = 1.5, 60
CORR_SESSIONS, CORR_HISTORY, CORR_PCT = 60, 504, 0.80
FRESH_DAYS = 5
WORDS = {"G1": "VIX", "G2": "fund below its 200-day average", "G3": "breadth (RSP/SPY)",
         "G4": "credit spread", "G5": "co-movement"}


def _flag(danger: pd.Series, known: pd.Series) -> pd.Series:
    return danger.astype(float).where(known)


def g1(vix: pd.Series) -> pd.Series:
    """^VIX above 30, OR its close at least 1.5x the close 10 sessions earlier."""
    jump = vix / vix.shift(VIX_JUMP_SESSIONS)
    high = vix > VIX_HIGH
    return _flag(high | (jump >= VIX_JUMP), vix.notna() & (high | jump.notna()))


def below_average(close: pd.Series) -> pd.Series:
    """G2 (on the fund) and G3 (on RSP/SPY): the close below its 200-day simple average."""
    avg = close.rolling(AVERAGE, min_periods=AVERAGE).mean()
    return _flag(close < avg, avg.notna() & close.notna())


def above_average(close: pd.Series) -> pd.Series:
    """Layer 3's test, on the session's own close: strictly above its 200-day average (False if unknown)."""
    avg = close.rolling(AVERAGE, min_periods=AVERAGE).mean()
    return (close > avg) & avg.notna()


def g3(rsp: pd.Series, spy: pd.Series) -> pd.Series:
    return below_average((rsp / spy).dropna())


def g4(spread: pd.Series) -> pd.Series:
    rise = spread - spread.shift(SPREAD_SESSIONS)
    return _flag(rise >= SPREAD_RISE, rise.notna())


def g5(closes: pd.DataFrame) -> pd.Series:
    """The average of every pair's 60-session return correlation (pairs with data that day), against the
    80th percentile of its own previous 504 values; fewer than 504 earlier values = missing."""
    rets = closes.pct_change(fill_method=None)
    cols: Sequence[str] = list(closes.columns)
    pairs = [(a, b) for i, a in enumerate(cols) for b in cols[i + 1:]]
    corr = pd.concat([rets[a].rolling(CORR_SESSIONS, min_periods=CORR_SESSIONS).corr(rets[b])
                      for a, b in pairs], axis=1).mean(axis=1, skipna=True)
    bar = corr.shift(1).rolling(CORR_HISTORY, min_periods=CORR_HISTORY).quantile(CORR_PCT)
    return _flag(corr > bar, corr.notna() & bar.notna())


def common(inputs: Mapping[str, pd.Series], s5: Mapping[str, pd.Series],
           core: Sequence[str] = ("^GSPC", "^NDX", "^FTSE"), extra: str = "URTH") -> dict[str, pd.Series]:
    """The signals every path shares (G2 is each fund's own). A missing input leaves its signal out
    (missing). G5's set: the core paths on the dates all share, ``extra`` joined on where it exists."""
    out = {}
    if "^VIX" in inputs:
        out["G1"] = g1(inputs["^VIX"])
    if "RSP" in inputs and "SPY" in inputs:
        out["G3"] = g3(inputs["RSP"], inputs["SPY"])
    if "BAMLH0A0HYM2" in inputs:
        out["G4"] = g4(inputs["BAMLH0A0HYM2"])
    if all(k in s5 for k in core):
        frame = pd.concat({k: s5[k] for k in core}, axis=1, sort=True).dropna()
        out["G5"] = g5(frame.join(s5[extra].rename(extra), how="left") if extra in s5 else frame)
    return out


def _naive(index: pd.Index) -> pd.DatetimeIndex:
    days = pd.DatetimeIndex(index)
    return (days.tz_localize(None) if days.tz is not None else days).normalize().astype("datetime64[ns]")


def as_of(signal: pd.Series, sessions: pd.DatetimeIndex) -> pd.Series:
    """Each session's reading: the signal's last row dated strictly before it, within FRESH_DAYS; else NaN."""
    target = _naive(sessions)
    left = pd.DataFrame({"t": target})
    right = pd.DataFrame({"t": _naive(signal.index), "v": signal.to_numpy(dtype=float)}).sort_values("t")
    got = pd.merge_asof(left, right, on="t", direction="backward", allow_exact_matches=False,
                        tolerance=pd.Timedelta(days=FRESH_DAYS))
    return pd.Series(got["v"].to_numpy(dtype=float), index=sessions)


def table(signals: Mapping[str, pd.Series], sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """One row per session, one column per signal (a signal not given at all is missing throughout)."""
    nan = pd.Series(float("nan"), index=sessions)
    return pd.DataFrame({g: as_of(signals[g], sessions) if g in signals else nan for g in SIGNALS},
                        index=sessions)


def label(score: int) -> str:
    return CALM if score <= 1 else UNSETTLED if score == 2 else STORMY


def labels(tab: pd.DataFrame) -> pd.Series:
    return tab.eq(1.0).sum(axis=1).map(label)


def describe(row: pd.Series) -> str:
    """One plain line for the page: the label, then each signal's reading."""
    said = {1.0: "DANGER", 0.0: "ok"}
    parts = [f"{g} {WORDS[g]}: {said.get(float(row[g]), 'missing') if row[g] == row[g] else 'missing'}"
             for g in SIGNALS]
    return f"{label(int(row.eq(1.0).sum()))} — " + " · ".join(parts)

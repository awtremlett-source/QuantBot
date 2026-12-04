"""The S5b safety test, run as pre-registered (QT-36 B3; docs/research/S5b_failsafe_prereg.md).

Judged on S5's three 22-year paths in pounds (^GSPC, ^NDX, ^FTSE: qb2/research/brake_replay.load, the last
row dropped, so they end 2026-10-09), from 2004-10-01. URTH and VWRL.L are information only; VWRL.L is read
through the holdout door (qb2/research/holdout.research_bars), so it ends before the seal. The gauge's inputs
come from qb2/research/failsafe_data.load. Writes docs/research/S5b_failsafe_results_2026-12.json; the plain
words and the table in the .md beside it are written by hand from it. N is NOT touched: not a trial.

CLI: python -m qb2.tools.capped --clear-of-schedule -- python -m qb2.research.failsafe_run
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Any

import pandas as pd

from qb2.guard import weather
from qb2.research import brake_replay as br
from qb2.research import failsafe_data, holdout
from qb2.research import failsafe_replay as fr

JUDGED, INFO = ("^GSPC", "^NDX", "^FTSE"), ("URTH", "VWRL.L")
START, LAST = "2004-10-01", "2026-10-09"
OUT = br.REPO_ROOT / "docs" / "research" / "S5b_failsafe_results_2026-12.json"
ALARM_SESSIONS, ALARM_FALL = 60, 0.10


def s5_paths() -> dict[str, pd.Series]:
    raw, _ = br.load()
    out = {}
    for symbol, currency in br.PATHS.items():
        path = raw[symbol] if currency == "GBP" else br.in_pounds(raw[symbol], raw[br.FX])[0]
        out[symbol] = path[path.index <= pd.Timestamp(LAST)]
    return out


def vwrl() -> pd.Series:
    bars = holdout.research_bars("VWRL.L", "1d", "LSE")
    holdout.check_unsealed(bars.index, "1d", "LSE", None)
    days = pd.DatetimeIndex(holdout.local_index(bars.index, "LSE").date)
    return pd.Series(bars["close"].to_numpy(dtype=float), index=days).dropna()


def signals(inputs: Mapping[str, pd.Series], s5: Mapping[str, pd.Series]) -> dict[str, pd.Series]:
    """The common signals (G2 is each path's own). A missing input leaves its signal out: missing."""
    out = {}
    if "^VIX" in inputs:
        out["G1"] = weather.g1(inputs["^VIX"])
    if "RSP" in inputs and "SPY" in inputs:
        out["G3"] = weather.g3(inputs["RSP"], inputs["SPY"])
    if "BAMLH0A0HYM2" in inputs:
        out["G4"] = weather.g4(inputs["BAMLH0A0HYM2"])
    frame = pd.concat({k: s5[k] for k in JUDGED}, axis=1, sort=True).dropna().join(s5["URTH"].rename("URTH"), how="left")
    out["G5"] = weather.g5(frame)
    return out


def summary(run: fr.Run) -> dict[str, Any]:
    windows = {w: fr.window(run.values, pd.Timestamp(a), pd.Timestamp(b)) for w, (a, b) in br.WINDOWS.items()}
    return {"cagr": fr.cagr(run.values), "worst_fall": fr.worst_fall(run.values), "exits": run.exits,
            "buys": run.buys, "cash_pct": run.in_cash / len(run.values), "end_value": float(run.values.iloc[-1]),
            "first": str(run.values.index[0].date()), "last": str(run.values.index[-1].date()),
            "windows": {w: {"return": r, "worst_fall": f} for w, (r, f) in windows.items()},
            "labels": dict(run.label_days)}


def false_alarms(reading: pd.Series, close: pd.Series) -> dict[str, float]:
    """Danger episodes after which the path's lowest close in 60 sessions stayed above 90% of the first day's."""
    danger = reading.eq(1.0)
    starts = [k for k in range(len(danger)) if danger.iloc[k] and (k == 0 or not danger.iloc[k - 1])]
    false = sum(float(close.iloc[k:k + ALARM_SESSIONS].min()) > (1 - ALARM_FALL) * float(close.iloc[k])
                for k in starts)
    known = reading.dropna()
    years = (known.index[-1] - known.index[0]).days / 365.25 if len(known) > 1 else 0.0
    return {"episodes": len(starts), "false": false, "years_known": years,
            "false_per_5y": false / years * 5 if years else float("nan")}


def one_path(close: pd.Series, common: Mapping[str, pd.Series], inputs: Mapping[str, pd.Series],
             start: str) -> dict[str, Any]:
    kw = {"signals": common, "vix": inputs.get("^VIX"), "cash_rate": inputs.get("IUDBEDR"), "start": start}
    runs = {f"{o}@{s:g}x": summary(fr.run_option(close, o, stress=s, **kw))   # type: ignore[arg-type]
            for o in fr.OPTIONS for s in (1.0, 2.0)}
    nan = pd.Series(float("nan"), index=close.index)
    drops = {g: summary(fr.run_option(close, "C", stress=2.0, **{**kw, "signals": {
        **({"G2": weather.below_average(close)} if g != "G2" else {"G2": nan}),
        **{k: v for k, v in common.items() if k != g}}}))      # type: ignore[arg-type]
        for g in weather.SIGNALS}
    sessions = pd.DatetimeIndex(close.index[close.index >= pd.Timestamp(start)])
    tab = weather.table({"G2": weather.below_average(close), **common}, sessions)
    alarms = {g: false_alarms(tab[g], close[close.index >= pd.Timestamp(start)]) for g in weather.SIGNALS}
    a = runs["A@2x"]
    verdict = {o: fr.passes(fall=runs[f"{o}@2x"]["worst_fall"], cagr=runs[f"{o}@2x"]["cagr"],
                            fall_a=a["worst_fall"], cagr_a=a["cagr"]) for o in ("B", "C")}
    missing = {g: int(tab[g].isna().sum()) for g in weather.SIGNALS}
    return {"runs": runs, "drop_one": drops, "false_alarms": alarms, "passes": verdict,
            "missing_sessions": missing, "sessions": len(sessions)}


def pick(results: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """PASS = on at least two of the three judged paths; the simplest passing option, B before C."""
    count = {o: sum(bool(results[p]["passes"][o]) for p in JUDGED) for o in ("B", "C")}
    chosen = next((o for o in ("B", "C") if count[o] >= 2), None)
    return {"paths_passed": count, "picked": chosen or "none -- OPT-B's current live rule stays"}


def main(argv: Sequence[str] | None = None) -> int:
    from qb2.tools.governor import assert_capped

    assert_capped()
    inputs, manifest = failsafe_data.load()
    s5 = s5_paths()
    common = signals(inputs, s5)
    results: dict[str, Any] = {p: one_path(s5[p], common, inputs, START) for p in JUDGED}
    results["URTH"] = one_path(s5["URTH"], common, inputs, str(s5["URTH"].index[weather.AVERAGE - 1].date()))
    try:
        close = vwrl()
        results["VWRL.L"] = one_path(close, common, inputs, str(close.index[weather.AVERAGE - 1].date()))
    except (OSError, ValueError, KeyError) as why:
        results["VWRL.L"] = {"missing": f"{type(why).__name__}: {why}"}
    out = {"made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "prereg": "docs/research/S5b_failsafe_prereg.md", "inputs": manifest, "verdict": pick(results),
           "paths": results}
    OUT.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8", newline="\n")
    print(json.dumps(out["verdict"]))
    for p in (*JUDGED, *INFO):
        runs = results[p].get("runs", {})
        for key, r in runs.items():
            print(f"{p:7} {key:6} cagr {r['cagr']:+.2%} fall {r['worst_fall']:+.1%} exits {r['exits']:3} "
                  f"cash {r['cash_pct']:.0%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

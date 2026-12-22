# qb2 — QuantBot v2

**Built:** data (front door, census, universe), ingest (recorder, daily, dividends,
earnings, the S4 freshness meter and shadow cross-check), research (total return,
**firewall v2**: pre-registration, holdout, delay-rule fills, costs, walk-forward,
coin-flip null, Deflated Sharpe, benchmark, verdicts, known-null gate), execution
(costs, T212 client, P20 cross-check, anchor buyer — practice orders only),
signals (indicators, P19's nine rules), the P19 trial runner. **Empty:** model, sizing, ui. The plan is
[docs/plan/PLAN_V3.md](../docs/plan/PLAN_V3.md).

## Why a separate package

v1 is running a live forward paper record on a Trading 212 demo account. That
record is only worth something because nothing has been changed underneath it,
so v1 is frozen: it keeps running, untouched, and stays the baseline v2 has to
beat out-of-sample after double costs. Building v2 alongside it means neither
gets in the other's way.

## Its own environment, on purpose

qb2 has ONE environment for engine and interface together:

```
py -3.13 -m venv .venv-qb2
.venv-qb2\Scripts\python.exe -m pip install -r requirements-qb2.txt
```

Exact resolved versions: [docs/plan/ENV_QB2.md](../docs/plan/ENV_QB2.md).

This is the real fix for the version clash that forces v1 to run two
environments (its engine on pandas 3.x, its window on pandas 2.x). qb2 has no
inherited code, so it takes the modern pins and the UI toolkit together.

**Never install `requirements-qb2.txt` into `.venv` or `.venv-ui`.** Those belong
to v1 and are frozen.

## What is in each folder

| folder | holds |
|---|---|
| `data/` | prices, dividends, corporate actions, FX, the instrument universe (bot + advisor loaders); `daily_step.py` tops the daily store up after hours |
| `research/` | firewall v2 (S4): `firewall.py` scores one registered candidate; `known_null.py` proves it; `preregister.py`, `holdout.py` (opens only on his "GO on holdout for <trial id>", QT-29), `trial_log.py` (data/qb2/trials.jsonl), `benchmark.py` (D3 = VWRP); `p19_run.py` runs P19's 18 trials (resumable), `p19_results.py` writes the page; `p15.py` + `p15_history.py` (QT-18: P15 history, back-tests only); `s6_run.py` runs S6 batch 1 (resumable; rules in `signals/s6_rules.py`, data pinned by `data/data_fingerprint.py`), `s6_results.py` writes its page |
| `signals/` | one small, testable signal per file |
| `model/` | the combined model (QT-27, S6 batch 2): `features.py` (F1–F17, known at bar 1's close), `combined.py` (the two fixed fits and their walk-forward); run by `research/cm_run.py` (`cm_arm`, `cm_book`, `cm_drills`, `cm_results`) |
| `sizing/` | position sizing, risk limits, the trailing-stop ledger |
| `execution/` | the broker doorway: demo orders, throttle, killswitch, fill recorder |
| `ui/` | the operator's screens |
| `tools/` | scripts run by hand; `capped.py` + `governor.py` = the operator's resource cap (QT-23R); `run_window.py` = heavy work waits for the recorder (QT-27); `capped --clear-of-schedule -- <runner>` also waits until no scheduled run is due within 15 minutes (QT-29); `work_items.py` + `work_door.py` = the work-item front door and commit gate (WI-0001); `backtest_go.py` = back-testing ended (P24): every back-test door refuses without his words in data/research/BACKTEST_GO.json, dated within 24 h (QT-37A); `daily_run.py` = the one scheduled run a day, `real_money_go.py` = the real-money lock, `switch_on.py` (QT-38) |
| `ideas/` | the ideas paper pot (QT-38, `docs/research/ideas_forward_prereg.md`): paper money, forward only, no path to an order |

## The resource cap (operator, 2026-10-20 — a fence)

Everything QuantBot runs, all its processes together, stays at or under **80% of the CPU and
80% of the memory**. Heavy work (tests, research runs, drills, back-tests, page regeneration)
runs only through the launcher, which puts it in one shared Windows Job Object:

```
.venv-qb2\Scripts\python.exe -m qb2.tools.capped -- .venv-qb2\Scripts\python.exe -m pytest tests/qb2 -q
```

Started any other way, a heavy entry point (and the qb2 test suite) refuses, in plain words.
Pools come only from `governor.run_pool` (at most `governor.workers()` = 80% of the cores less
one); the whole PC at ≥ 80% memory pauses new work, ≥ 90% for 60 s stops it cleanly.
Raising or removing the cap needs the operator's own words.

## The walls around it

`qb2` imports nothing from v1's engine packages, and v1 imports nothing from
`qb2`. `tests/wall/` fails if either ever happens, and the engine fingerprint
proves v1's files have not moved.

## What it inherits

The shipped work from the earlier merge stages: the one-way wall, the two
doorways to v1's books (read-only reads, allow-listed launches), the journal,
the monitors and the data-layer laws. Nothing is rebuilt that already works.

# STATE.md — resume in seconds (current only; ≤6k chars, tested)

Updated: 2026-12-04 evening (QT-37A). History → docs/archive/STATE_2026-12-04_QT37A.md (verbatim). Box done:
QT-37A → docs/reports/QT-37A.md.

Phase: v2 BUILDING, the FORWARD PATH (P23). **S0–S5 DONE; S6 CLOSED (no survivor); S9 OPEN — the advisor is
LIVE (armed 2026-10-20)** (S3 close = QT-13 + QT-13b). No pick survived (S6 0/30, S9 0/12, P19 0/18).
**Trial count N = 62.** Sender DISARMED. No holdout ever opened. The bot is RETIRED (P23).

## P23 — his words (Thu 3 Dec 01:52 UK): "go with the forward path, auto-sell, remove the bot"
- Hunting chart/price strategies ENDS; new ideas later run forward on paper (Stage 3). ~85% core / ~15% ideas.
- Real money only when ALL: ≥3 months as-if core+failsafe with no faults; a real T212 stop order triggered
  correctly in PRACTICE (Stage 2); his own words. 2%/month = stretch target, display only.
- S5b safety test (QT-36): neither "sell, stay in cash" nor the three-layer failsafe passed (0 of 3 paths;
  docs/research/S5b_failsafe_results_2026-12.md). **Today's rule stays**; no failsafe wired.

## P24 — his words (Fri 4 Dec 19:50–19:52 UK): "why am i still having backtests run? remove them please"
- Back-testing ENDS. S5c, the gauge's 2025/26 replay, the news trial: DROPPED (news only as a Stage 3 forward
  paper test). **The lock (QT-37A):** every qb2/research `main()` and firewall.load/score refuse (one line,
  exit 4) unless data/research/BACKTEST_GO.json holds his words dated within 24 h. No code writes it.
- No back-test ran after QT-36 closed (07:18). The :50 window = status push's `git` (QT-37 Part A, Monday).

## Rule system (WI-0001 → docs/reports/WI-0001.md)
Every commit names an open work item: `python -m qb2.tools.work_door add item.json | close ID | list`.
Baseline tag known-good-2026-11-08. Old app worktrees (.claude/worktrees/) turn 2 tests red on main.

## The resource cap (operator's words below: a FENCE)
Every heavy run: `.venv-qb2/Scripts/python -m qb2.tools.capped -- <cmd>` (CPU 80%, 12 of 16
processors, 80% RAM, below-normal priority). Research runners: add `--clear-of-schedule` before `--`.
Fri 13 Nov 19:09 and 20:21: its memory guard stopped two recorder runs (the PC 98–99% full from other programs).

## The advisor, live
- **ADV-0 = hold VWRL**, stop 15% below the highest close (10% unsettled), raise-only; crossed = URGENT-EXIT
  alert; the as-if record counts it sold at the next open and R6 re-buys. Thu 3 Dec: £6,948.14 at 1x, stop £120.13; weekly HOLD Fri 4 07:17.
- **Page extras (QT-36, display only):** logs/advisor/weather.md — weather gauge (Fri 4 Dec: CALM, G5 only) and
  "Stretch target 2.00%/month — actual …" (1.18% Dec, −0.89%/month since 20 Oct). Inputs data/qb2/gauge/, once a UK day.
- **Bot pot (P21): RETIRED**, page frozen at Tue 1 Dec £2,990.62; data/qb2/bot_pot/ kept.
- **Price check (P22)** on every stop-driving close; journal data/qb2/price_check/journal.jsonl.
- **Daily store:** a missing VWRL close is BEHIND: RED, retried, advisor held (QT-32). CSH2.L, SMEA.L "short".
- **VWRL anchor: built, not bought** (F13 halts on CSH2's split; fix built, needs his GO). £46.59 of £100 used.
- **Clock:** recorder 07:00–20:00 UK weekdays, pushes at :50. Brake clear: `python -m qb2.tools.clear_pause --pot advisor --words "..."`.

## NEXT
1. **Stage 2:** a real Trading 212 stop order proven in the PRACTICE account (needs his GO words, as every order
   does); then trim the retired bot code once tests prove nothing calls it.
2. Monday: QT-37 (Part A hides the status push's `git` window). CSH2 split / VWRL buy only after his GO
   words; never twice.

## DECISION REQUESTED (open; words in docs/reports/QT-37A.md)
- **New: retire v1** (paper only, NVDA in cash since 9 Nov). Default: leave. GO: "GO on retiring v1: disable
  QuantBot-Daily and QuantBot-Monthly."
- **CSH2 split in the anchor ledger (blocks every --live).** Default: wait. **VWRL anchor:** not bought.
  **CSH2.L in the store:** wait. **QT-34 PROPOSE 1, morning wake,
  SEC contact, D1 risk rule:** defaults as built. Holdout WAITING: none.

## Standing GOs (operator words, verbatim)
- 2026-12-04 19:50–19:52 (QT-37A): *"why am i still having backtests run? remove them please"* (P24).
- 2026-12-03 01:52 (QT-36): *"go with the forward path, auto-sell, remove the bot"* (P23).
- 2026-11-09 (QT-31): *"Do not ask for permission to do things, i will be gone after i paste it"*.
- 2026-11-08 (QT-30): *"GO with defaults"* = CLAUDE.md limit 4,100; any order still needs his words.
- 2026-10-29 (G3): *"(c) Follow index (Recommended)"* = PLAN_V3 P21.
- 2026-10-20, a FENCE: *"I stopped QT23 halfway through, there needs to be a limit on the amount of
  memory and CPU it takes up. like 80% limit for each. otherwise the PC cannot take it and will
  crash."*
- 2026-10-07: *"STANDING GO: For routine settings and thresholds, go with the recommended default and
  log it. Three things always need my own words: switching the bot on to trade, real money, and
  removing any safety fence."*
- Live anchors 2026-10-05: "One GO until the £100 cap". Older GOs: docs/archive/STATE_2026-12-04_QT36.md.

## CARRIED
- GOOG/GOOGL and VUAG/VUSA each count as ONE bet when the bot trades (bet_groups.json v1).
  FX 0.15% per leg on non-sterling lines. MTLN.L (EUR) skipped: no EUR rate.
- Parked: v1 revive-or-retire. 5m known-null to re-prove. QT-23 stash "QT-23-interrupted" kept.

## Open flags
- anchors.py 1,402 lines (pin 1,422); daily.py 250, status_push.py 250, s6_run/p19_run 250: at the cap.
  52 mypy errors silenced in 5 inherited modules. CSH2's anchor: broker 0.2, ledger 0.0008 (split).
- The intraday recorder (1-minute bars for the bot's names) still runs: data, not bot code; Stage 2's call.

## Fingerprints
v1 4add56ec…743b6. Advisor daily (a) 6883791f…97b1, (b) f7aae670…768e (QT-36, unchanged). qb2 code 3a9d15c2…6de1b7 (QT-37A).

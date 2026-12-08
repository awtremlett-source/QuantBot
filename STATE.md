# STATE.md — resume in seconds (current only; ≤6k chars, tested)

Updated: 2026-12-08 morning (QT-37). History → docs/archive/STATE_2026-12-08_QT37.md (verbatim). Box done:
QT-37 → docs/reports/QT-37.md.

Phase: v2 BUILDING, the FORWARD PATH (P23). **S0–S5 DONE; S6 CLOSED (no survivor); S9 OPEN — the advisor is
LIVE (armed 2026-10-20)** (S3 close = QT-13 + QT-13b). No pick survived (S6 0/30, S9 0/12, P19 0/18).
**Trial count N = 62.** Sender DISARMED. No holdout ever opened. The bot is RETIRED (P23).

## P25 — his words (Mon 7 Dec 23:31–23:37 UK): everything OFF, the paper money comes out
- *"lets take our paper money out."* All four scheduled tasks Disabled by his own hand (Mon 7 Dec 07:29 UK).
- The advisor's as-if pot SOLD at Fri 4 Dec's CONFIRMED close **£135.99 → £6,865.35 at 1x, £6,851.61 at 2x**
  (−1.92% / −2.12% since 20 Oct); cash at 0%. **HOLD-CASH** set: every as-if BUY refused at engine.issue
  until `python -m qb2.tools.clear_pause --hold-cash --words "..."` with his words.
- **Switch back on:** docs/runbooks/SWITCH_ON.md (`qb2.tools.switch_on`, dry run by default; `--apply` needs
  his words; enables QB2-Recorder + QB2-StatusPush only, arms the dead-man; never clears HOLD-CASH). NOT run.
- **Dead-man (built, DISARMED; data/qb2/advisor/deadman.json absent):** armed, a missed UK+US working day with
  no good recorder run → the as-if pot exits to cash at the next CONFIRMED close; HOLD-CASH = no buy-back.
- **Console windows** (his 4 Dec words): fixed in code — qb2/tools/quiet.py (CREATE_NO_WINDOW) at all six
  launches reachable from the two QB2 tasks (tested). Live proof waits for switch-on.

## P23/P24 (stand)
- P23 (Thu 3 Dec 01:52): *"go with the forward path, auto-sell, remove the bot"*. Real money only when ALL:
  ≥3 months as-if core+failsafe, no faults; a real T212 stop order proven in PRACTICE (Stage 2); his words.
- P24 (Fri 4 Dec 19:50): back-testing ENDS. Every qb2/research `main()` and firewall.load/score refuse unless
  data/research/BACKTEST_GO.json holds his words dated within 24 h. No code writes it.

## Rule system (WI-0001 → docs/reports/WI-0001.md)
Every commit names an open work item: `python -m qb2.tools.work_door add item.json | close ID | list`.
Baseline tag known-good-2026-11-08. Old app worktrees (.claude/worktrees/) turn 2 tests red on main.
Pre-existing red: test_qt36_weather_page.py::test_the_page_shows_the_label_and_each_signal (red on HEAD too).

## The resource cap (operator's words below: a FENCE)
Every heavy run: `.venv-qb2/Scripts/python -m qb2.tools.capped -- <cmd>` (CPU 80%, 12 of 16
processors, 80% RAM, below-normal priority). `--clear-of-schedule` still waits round 07:00 and :57–:15
even while the tasks are off.

## The advisor (OFF by P25)
- **ADV-0 = hold VWRL** while on; now IN CASH since Fri 4 Dec's close; stop ADV-0-2026-10-21 closed.
- Store fresh to Fri 4 Dec; **Mon 7 Dec is BEHIND** (fills at the first run after switch-on). Page reads
  "switched off since Mon 7 Dec". Bot pot (P21) RETIRED, untouched. Price check (P22) on every close.
- **VWRL anchor: built, not bought** (F13 halts on CSH2's split; fix built, needs his GO). £46.59 of £100 used.

## NEXT
1. Stay off until his words. Then SWITCH_ON.md (dry run first); buying back needs separate words (HOLD-CASH).
2. **Stage 2:** a real Trading 212 stop order proven in PRACTICE (his GO words, as every order does).

## DECISION REQUESTED (open; words in docs/reports/QT-37A.md)
- **CSH2 split in the anchor ledger (blocks every --live).** Default: wait. **VWRL anchor:** not bought.
  **CSH2.L in the store:** wait. **QT-34 PROPOSE 1, morning wake,
  SEC contact, D1 risk rule:** defaults as built. Holdout WAITING: none.

## Standing GOs (operator words, verbatim)
- 2026-12-07 23:31–23:37 (QT-37): *"lets take our paper money out."* · *"B."* (P25).
- 2026-12-04 19:50–19:52 (QT-37A): *"why am i still having backtests run? remove them please"* (P24).
- 2026-12-03 01:52 (QT-36): *"go with the forward path, auto-sell, remove the bot"* (P23).
- 2026-11-09 (QT-31): *"Do not ask for permission to do things, i will be gone after i paste it"*.
- 2026-11-08 (QT-30): *"GO with defaults"* = CLAUDE.md limit 4,100; any order still needs his words.
- 2026-10-20, a FENCE: *"I stopped QT23 halfway through, there needs to be a limit on the amount of
  memory and CPU it takes up. like 80% limit for each. otherwise the PC cannot take it and will
  crash."*
- 2026-10-07: *"Three things always need my own words: switching the bot on to trade, real money,
  and removing any safety fence."* Live anchors 2026-10-05: "One GO until the £100 cap".
  Older GOs: docs/archive/STATE_2026-12-08_QT37.md.

## CARRIED
- GOOG/GOOGL and VUAG/VUSA each count as ONE bet when the bot trades (bet_groups.json v1).
  FX 0.15% per leg on non-sterling lines.
- v1: QuantBot-Daily and QuantBot-Monthly disabled by his hand (Mon 7 Dec). QT-23 stash kept.

## Open flags
- anchors.py 1,402 lines (pin 1,422); daily.py 250, status_push.py 250, s6_run/p19_run 250: at the cap.
  52 mypy errors silenced in 5 inherited modules. CSH2's anchor: broker 0.2, ledger 0.0008 (split).

## Fingerprints
v1 4add56ec…743b6. Advisor daily (a) 6883791f…97b1, (b) f7aae670…768e (unchanged). qb2 code 91d02d57…d8b6cb02 (QT-37).

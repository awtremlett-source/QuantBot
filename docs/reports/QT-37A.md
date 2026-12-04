# QT-37A — Fri 4 Dec 2026, evening: back-tests locked off

## In plain words

- **What ran today:** only the two scheduled jobs. The recorder ran every hour from 07:00 to 20:00 (it saves
  prices and does the advisor's daily step) and the status push ran at :50 every hour from 08:50 to 19:50 (it
  copies two status pages to GitHub). v1's old paper loop also ran once, at 07:30. Before 07:18 this morning,
  QT-36 itself ran its tests and its safety test.
- **No back-test has run since QT-36 closed at 07:18.** The last ones were QT-36's own safety-test runs at 06:28
  and 06:39. The window you see at :50 is the status push calling `git` (a program that sends files to
  GitHub). Each `git` call opens a black window for a moment. It is **not** a back-test; the mentor was right.
  Hiding that window is Part A of Monday's QT-37.
- **The lock is on.** A *back-test* replays old prices to see how a rule would have done. Every way qb2 can
  start one now stops at once with one plain line unless `data/research/BACKTEST_GO.json` holds **your own
  words** dated within 24 hours. That is 14 research programs plus the firewall's two doors (the *firewall* is
  the part that scores a strategy on history). No program writes that file; only a box quoting your words can.
  The daily jobs never ask for it, so they carry on as before.
- **Dropped (PLAN_V3 P24, your words):** S5c, the weather gauge's 2025/26 replay and the news trial. News may
  come back only as a forward paper test in Stage 3. The live rule stays exactly as it is.
- **v1** (the first version of the bot, frozen) still runs every morning at 07:30 and on the 1st of each month.
  It trades **on paper only**, inside its own database, and never contacts Trading 212. It has held cash on
  NVDA since 9 Nov and placed no order in the last 7 days. Retiring it is your call (below); default: leave it.

## His words (verbatim, at issue time)

Fri 4 Dec 2026, 19:50–19:52 UK: *"why am i still having backtests run? remove them please"* · *"some are still
running and started just now, please remove them"* · *"Lets run the removal part right now."* Recorded as
PLAN_V3 P24 (commit 5be8b1c) before the lock's code. Standing GO of 2026-11-09 applied: *"Do not ask for
permission to do things, i will be gone after i paste it"*.

## FIRST — what ran today (UK time = UTC in December; from logs/cap/cap.log, copied to docs/reports/QT-37A_cap_log_2026-12-04.txt)

| time | what | purpose | back-test? |
| --- | --- | --- | --- |
| 06:20–06:50 | QT-36's tests; `qb2.research.failsafe_data` 06:27; `qb2.research.failsafe_run` 06:28, 06:28, 06:39 | QT-36's S5b safety test, run as registered | **yes**, QT-36's, before it closed |
| 07:00–07:17 | QB2-Recorder (`qb2.tools.record_now`) | prices + the advisor's daily step + weekly review | no |
| 07:17–07:18 | QT-36's last tests | closing QT-36 | no |
| 07:30 | QuantBot-Daily (v1, `execution.paper_loop`, not through the cap) | v1's NVDA paper book, prices, database backup | no |
| 08:00–20:13, hourly | QB2-Recorder, 13 runs, all exit 0 | prices, freshness, after-hours step | no |
| 08:50–19:50, hourly | QB2-StatusPush, 12 runs, all exit 0 | `git` pushes status pages to GitHub (4–8 s) | no |

Windows' Task Scheduler holds only these four QuantBot tasks (QB2-Recorder, QB2-StatusPush, QuantBot-Daily,
QuantBot-Monthly). Claude's own scheduled tasks: none. At 19:53 no QuantBot process was running; at 20:03 only the
20:00 recorder was. **The mentor's reading is confirmed:** `qb2/tools/status_push.py` runs
`subprocess.run(["git", …])` with no "hide the window" flag from a windowless `pythonw`, so Windows gives each
`git` call its own console window for a moment. Its fix is QT-37 Part A (not touched here).

## Part B — the lock

| part | result | commit |
| --- | --- | --- |
| B1 | PLAN_V3 **P24**, his words verbatim: back-testing ENDS; S5c, the gauge's 2025/26 replay and the news trial DROPPED; live rule unchanged; gauge display only | 5be8b1c |
| B2 | `qb2/tools/backtest_go.py` (the reader, 70 lines) + `governor.assert_capped(backtest=True)`; the 16 doors below now call it as their first line | 9d89073 |
| B3 | tests/qb2/test_qt37a_backtest_lock.py: 32 tests (each door refuses, red first; the GO rules; walls; the forward work never reaches a door) | 9d89073 |
| B4 | docs/research/news_trial_prereg_DRAFT.md marked DROPPED (P24) at the top; not deleted | 5be8b1c |

**Every back-test entry point (all locked):** the `main()` of `qb2/research/` adv0_describe, advisor_drills,
advisor_run, brake_report, cm_drills, cm_run, failsafe_data, failsafe_run, known_null, p15_coverage, p19_run,
s07_describe, s6_run, stop_description (14: every qb2/research module that runs from the command line), plus
`firewall.load` and `firewall.score` (every firewall back-test passes through both).
- `failsafe_replay` and `preregister` (named in the box) have no command line: `python -m` on them does
  nothing. `failsafe_replay` runs only inside `failsafe_run` (locked). `preregister.require` is also read by
  the advisor's **daily step** to score the shadow rules on live prices, so locking it would have broken the
  07:00 run. It is a lookup, not a back-test, and it stays open.
- The three old driver scripts kept as evidence (docs/reports/QT-21/22/23 `*_driver.py.txt`) call research
  functions directly, but all three load their prices through `advisor_data.load` → `firewall.load`, so
  they refuse too. Not caught: a hand-written `python -c` that calls a non-firewall replay function (e.g.
  `failsafe_replay.run_option`, `brake_replay`) directly. Same honesty as the order-path wall: cleverer
  routes are not caught yet.
- v1 (`research/backtester.py` etc.) has no command-line entry point. It is frozen, so it was not edited.

**The GO file** (`data/research/BACKTEST_GO.json`, git-ignored, does not exist): `{"words": "<his words>",
"said_at": "<ISO date with offset>"}`. Refused if it is missing, unreadable, has fewer than 3 words, has no
date or offset, is more than 24 hours old, or is dated in the future. Refusal: one line, exit code 4, also
written to logs/cap/cap.log.

**Live proof** (20:23, no GO file; both refusals are in logs/cap/cap.log): `python -m qb2.research.failsafe_run` → exit 4, one line: `[cap] REFUSED --
back-testing ended (PLAN_V3 P24); a back-test starts only with his own words in BACKTEST_GO.json, dated within
24 hours: there is no GO file`. Same for `qb2.research.s6_run`.

**The forward work is not blocked (tested):** the recorder, the status push, the advisor's daily step, the
shadow-rule scoring and the weather page never call `assert_capped(backtest=True)`. Followed through every
import, lazy imports inside functions included, they never reach the firewall or any locked `main()`. A
planted firewall import turns that test red. They import and pass their own cap check with no GO file.

## Part C — the old v1 loop (report only)

- **QuantBot-Daily** (07:30 every day, `tools/run_paper_loop.bat` → `execution.paper_loop`, v1's `.venv`):
  in the last 7 days data/loop.log shows runs on **Tue 1 Dec and Fri 4 Dec** only. On the other days the PC
  was off at 07:30; each run catches up the missed days. Each run fetched NVDA's daily bars, cleaned them,
  stepped the paper book and backed up data/quantbot.db to OneDrive. Its paper book: NVDA, **0 shares, cash
  9,353.35** (started at 10,000 on 14 Jul; −6.47%). Its last orders were filled on 9 Nov; **no order in the
  last 7 days**. It never calls Trading 212. It runs as a `.bat`, so a console window appears at 07:30.
- **QuantBot-Monthly** (07:45 on the 1st, `monitors.health`): ran **Tue 1 Dec**, wrote
  data/health/health-202612.txt (99 paper bars, Sharpe −0.37, worst fall −16.38%, shadow check OK). Its regime
  line re-reads v1's own paper bars ("the strategy's own replay"). That is a monitor of the paper book, not a
  search for strategies. Telegram unconfigured.

## DECISION REQUESTED

**New — retire v1's two scheduled tasks.** Default: **leave them** (they trade paper only and cost about
5 seconds a morning). GO words: *"GO on retiring v1: disable QuantBot-Daily and QuantBot-Monthly."* On those
words a box would run, in PowerShell: `Disable-ScheduledTask -TaskName "QuantBot-Daily"` and
`Disable-ScheduledTask -TaskName "QuantBot-Monthly"`, then confirm both read `State: Disabled` with
`Get-ScheduledTask -TaskName "QuantBot-*"`. Nothing is deleted; `Enable-ScheduledTask` undoes it. v1's database and
code stay (frozen).

**Carried unchanged** (words in docs/reports/QT-34.md, QT-35.md, QT-36.md), minus S5c and the news trial
(dropped by P24):
- **The CSH2 split in the anchor ledger (blocks every `--live`).** Default: wait. GO words: *"GO on the CSH2 split:
  record Trading 212's 27 Oct CSH2 split bookings in the anchor ledger from its order history, so the stale check
  passes and CSH2's anchor reads 0.2."* Then the VWRL anchor (default: not bought).
- **CSH2.L in the daily store.** Default: wait (date unclear).
- **QT-34 PROPOSE 1** (London WAITING, not RED, before 10:00): default no change. **The morning wake** (PROPOSE 3).
- **SEC contact address**, **D1 advisor risk rule**, **bot's brake** (now moot: the bot is retired): defaults as built.
- **A close never delivered** (none yet): pots held, RED. Holdout WAITING: none.

## Proof

- **Red first** (docs/reports/QT-37A_redfirst.txt, 20:13, inside the cap): 21 failed, 150 passed — each of the 14
  runners and both firewall doors "does not ask for his back-test GO first"; `assert_capped() got an unexpected
  keyword argument 'backtest'`; the wall; P24 missing from the plan (3).
- **A slip, caught:** the first red run (20:00) would have called the real runners' `main()` before they were
  locked, which would have started real back-tests. It never started: the 20:00 recorder held the cap, so it
  only waited, and it was stopped at 20:02. Nothing ran and nothing was written (cap log: "waiting" lines only;
  `git status` clean of data). Since then each runtime test first checks the source for the lock and only then
  calls `main()`, so a test can never start an unlocked back-test.
- **Green** (docs/reports/QT-37A_green.txt): the lock tests + cap wall + size caps + work items: 166 passed, 1
  failed = the known pool-scan red inside .claude/worktrees/ (STATE open flag), not this change.
- **Full suite** (qb2 + plan + wall, inside the cap, 20:54–21:14; docs/reports/QT-37A_full_suite.txt): **1,528
  passed, 2 failed, 1 deselected** (the network test). Both reds are the two old app worktrees only: the
  pool scan's 16 finds are all under .claude/worktrees/, and the order-key wall's 2 finds are
  .claude/worktrees/funny-lalande-…/ and priceless-hertz-…/qb2/execution/anchors.py (STATE open flag).
- **Fingerprints:** v1 4add56ec…743b6 (unchanged). qb2 code 3a9d15c2…6de1b7 (was 44b74a1a…cd33b: this box
  changed qb2). The advisor's data fingerprints were not re-measured: this box did not touch the advisor.
- ruff and mypy --strict clean on every new and changed module. Line caps: s6_run, p19_run and advisor_run
  stay at 250 (the edit changed a line, added none).
- **Deploys** only in the gap: the 20:00 run finished at 20:13 (exit 0); code edits began at 20:20. The 20:50
  status push ran on the new code: 20:50:05–20:50:21, exit 0, "pushed status/recorder_status.md,
  status/advisor.md to refs/heads/status". A first full-suite run (20:22) was stopped at 37% at 20:35, so it
  would not hold the cap over the 20:50 push: the PC was at 93% CPU from other programs. By then it showed one failure; its name
  is printed only at the end, so the second full run below is the one that counts.
- **Fences:** no Trading 212 call, no order, no CSH2 ledger write, no anchor buy; sender DISARMED; no Windows
  task edited; no holdout opened; N = 62; STOP_NEW_TRADES untouched.
- **After 21:58: both status pushes finished OK** on the new code (logs/status_push/push.log, logs/cap/cap.log): 20:50:05–20:50:21 exit 0 and 21:50:02–21:50:08 exit 0, each "pushed status/recorder_status.md, status/advisor.md to refs/heads/status".

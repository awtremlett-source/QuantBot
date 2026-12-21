# QT-38 Part D proof — switched on; the paper buy-back waits (Mon 21 Dec 2026)

- **D1** tests/plan, tests/wall, tests/qb2 on 4e5e494: only the 3 known reds (the two app-worktree wall reds,
  test_qt36_weather_page until E2).
- **D2** dry run: clock and cap OK; "would re-enable: QB2-Recorder (QB2-StatusPush, QuantBot-Daily,
  QuantBot-Monthly stay off, untouched)"; dead-man would be armed; HOLD-CASH stays set.
- **D3** one daily run by hand, HOLD-CASH set (23:08:53 to 23:14:41 UTC, 5.8 min): 9 sessions, 7 to 17 Dec, recorded
  as days out of the market; reconciled OK; £6,865.35 at 1x, £6,851.61 at 2x, both unchanged; no BUY issued.
  Friday 11 Dec's review MISSED, Friday 18 Dec's caught up late.
- **D4** switch_on --apply (23:15:31 UTC): QB2-Recorder Ready; QB2-StatusPush, QuantBot-Daily, QuantBot-Monthly
  Disabled; dead-man armed with his words. Route: the scheduled task, next start Tue 22 Dec 10:20 UK.
- **D5** HOLD-CASH cleared with his words (23:15:34 UTC). The buy-back was run once and **WAITS: no BUY was issued**:
  "1 finished session(s) not in the store yet, from 2026-12-18".
- **D6** QB2-Recorder started through Task Scheduler: log run-2026-12-21T231554 ran 23:15:54 to 23:16:19 UTC and
  ends with its finish line (exit 1 = finished with warnings: the gap below); status branch updated (a6eba16);
  543 looks at the desktop in 27.7 s found 0 new visible windows; the quiet.py scan is green.

## Why it waits
Yahoo has no daily bar for Fri 18 Dec 2026 for VWRL.L, VWRP.L, EMIM.L or VUSA.L, though it has Thu 17 and Mon 21 Dec
(asked again by hand three ways: still none). PLAN_V3's S9 note of 2026-11-11: a missing close stays BEHIND, is
"never filled from another feed or invented; what to do with it is the operator's decision". So the advisor is held
at 17 Dec, and P26's own condition (every session but the newest in the store) is not met. The backup feed (CNBC)
does have 18 Dec: VWRL £136.23, VWRP £141.44. It was not used. Every daily run asks Yahoo again; if the bar arrives,
the buy-back is issued by that run without anyone doing anything.

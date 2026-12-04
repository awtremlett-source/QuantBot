# S5b — the failsafe safety test: RESULTS (QT-36 B3, Fri 4 Dec 2026)

Run exactly as pre-registered in docs/research/S5b_failsafe_prereg.md (commit 8794c3f, before any history was
read). Code: qb2/research/failsafe_run.py on qb2/guard/failsafe.py and qb2/guard/weather.py (the code the live
advisor would run). Every figure: docs/research/S5b_failsafe_results_2026-12.json. **Not a trial: N stays 62.**

## In plain words

1. **Neither safety rule passed. Nothing is picked, so today's rule stays live (the advisor alerts; no auto-sell
   is wired).** The test needed a worst fall at least a third smaller than just holding AND a cost of no more
   than 1 point a year, on at least two of the three 22-year paths. B and C each passed on none of them.
2. **OPT-B (sell at the stop and stay in cash for good)** cut the worst fall by more than half, but it sold once,
   early, and sat in cash for 85–93% of the 22 years: about **+2% a year instead of +6% to +19%**.
3. **OPT-C (the three-layer failsafe)** sold and bought back 21–26 times. It made the worst fall only about
   **a sixth to a third** smaller (−29.6% against −35.5% on the S&P 500 in pounds) and cost **3 to 8 points a
   year**. It helped in 2008 and 2020 but lost far more than holding in 2022, by selling after falls and
   buying back higher (whipsaw).
4. **The gauge is noisy:** each signal raised a false alarm (no 10% fall within 60 sessions) 14–22 times every
   5 years. G4 (the credit spread) is **missing** for all but the last ~2 years: FRED now serves that series
   only from 4 Dec 2023. No figure was changed after reading this.
5. Dropping any one signal from C did not rescue it (none of the 15 variants on the judged paths would pass).

## The table — at 2× costs, judged paths, 2004-10-01 → 2026-10-09 (in pounds)

| path | option | yearly return | worst fall | exits | time in cash | 2008 | 2020 | 2022 | PASS? |
|---|---|---|---|---|---|---|---|---|---|
| ^GSPC | A hold | +12.93% | −35.5% | 0 | 0% | −23.2% | −4.8% | −3.8% | — |
| ^GSPC | B | +2.12% | −11.0% | 1 | 86% | −0.8% | +0.1% | +0.9% | no (−10.8 pts/yr) |
| ^GSPC | C | +7.71% | −29.6% | 24 | 20% | −18.7% | −7.2% | −15.1% | no (fall −17%, −5.2 pts/yr) |
| ^NDX | A hold | +18.85% | −33.5% | 0 | 0% | −13.0% | +5.6% | −17.3% | — |
| ^NDX | B | +2.09% | −15.4% | 1 | 93% | +6.6% | +0.1% | +0.9% | no (−16.8 pts/yr) |
| ^NDX | C | +10.61% | −27.7% | 26 | 18% | −15.7% | −4.6% | −22.9% | no (fall −17%, −8.2 pts/yr) |
| ^FTSE | A hold | +5.87% | −46.3% | 0 | 0% | −37.4% | −18.6% | −2.3% | — |
| ^FTSE | B | +2.72% | −12.7% | 1 | 85% | −3.5% | +0.1% | +0.9% | no (−3.2 pts/yr) |
| ^FTSE | C | +3.17% | −30.4% | 21 | 24% | −7.1% | −9.9% | −7.8% | no (fall −34% ✓, −2.7 pts/yr ✗) |

Windows (S5's): 2008 = 1 Oct 2007 → 31 Mar 2009, 2020 = 1 Feb → 30 Apr 2020, 2022 = 1 Jan → 31 Oct 2022: the
pot's return over the window. At 1× costs every option's yearly return is 0.0–0.6 points higher; no verdict
changes (C at 1×: +8.22%, +11.18%, +3.61%).

## For information only (never used to choose)

- **Shorter paths, at 2×:** URTH (world, from Oct 2012): A +13.84% / −27.7%; B +3.41% / −17.2%; C +8.34% /
  −27.6% (14 exits). VWRL.L (the store's closes up to the seal, 2013-09-30 → 2025-10-09): A +12.11% / −24.7%;
  B +2.21% / −17.9%; C +5.88% / **−30.1%** (C's worst fall was deeper than holding; 2022: C −26.0%, A −7.3%).
- **False alarms per 5 years** (^GSPC / ^NDX / ^FTSE): G1 VIX 16.8 / 15.2 / 17.5 · G2 fund below its 200-day
  average 21.8 / 16.1 / 22.5 · G3 breadth 14.5 / 14.5 / 14.1 · G5 co-movement 20.2 / 19.7 / 20.7 · G4 credit
  5.7 / 5.7 / 3.8 (only ~2.6 years of readings: 2–3 episodes, all false).
- **Gauge days on ^GSPC:** CALM 3,872 · UNSETTLED 1,157 · STORMY 511 of 5,540 sessions. Missing sessions: G4
  4,883 (FRED's history starts 2023-12-04), G5 368 (its first two years of correlation history).
- **Drop one signal from C** (2× costs; yearly return / worst fall / exits): on ^GSPC, without G1 +6.93% /
  −39.0% / 17; without G2 +5.29% / −45.7% / 22; without G3 +7.71% / −37.2% / 17; without G4 unchanged (it is
  missing almost throughout); without G5 +7.73% / −40.7% / 17. On ^NDX and ^FTSE the same picture: every variant
  stays 3 or more points a year behind holding (^FTSE: 2.5–3.6% against 5.87%).

## Inputs (data/research/failsafe/manifest.json; outside the trading store)

| input | rows | first → last | sha256 (first 12) | source |
|---|---|---|---|---|
| ^VIX | 6,022 | 2003-01-02 → 2026-12-03 | 6f749244eb5a | Yahoo via yfinance, fetched 2026-12-04 06:27 UTC |
| RSP | 5,937 | 2003-05-01 → 2026-12-03 | bf4232ec29a8 | Yahoo via yfinance (adjusted) |
| SPY | 6,019 | 2003-01-02 → 2026-12-03 | e1dc742d8680 | Yahoo via yfinance (adjusted) |
| BAMLH0A0HYM2 | 786 | 2023-12-04 → 2026-12-02 | 9651458db8ea | FRED CSV (fred.stlouisfed.org) |
| IUDBEDR Bank Rate | 6,046 | 2003-01-02 → 2026-12-02 | 8b12d0da13f9 | Bank of England database |

The judging paths are S5's own files, unchanged (sha256 in data/research/brake_replay/manifest.json; their
index rows run into the store's sealed year, as S5's did: they are not store bars and score no trial).
VWRL.L was read only through the holdout door, so it stops at 2025-10-09; **no holdout was opened**.

## Decided while building, before any result was read

- "No data" for a gauge reading = no row in the 5 calendar days before the session (P10's own VIX rule,
  qb2/guard/weather.FRESH_DAYS); the fill session takes no new decision (counting starts the next session).
- Noted, not measured: today's live as-if record also has ADV-0's R6 re-buy (10% above the lowest close since
  an exit), and its stop is raised from each close rather than from the highest close. The box defined OPT-B
  without either; "three options, no others" stood.

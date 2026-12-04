# S5b — the failsafe safety test, PRE-REGISTERED (QT-36 A2, Fri 4 Dec 2026)

> Fixed before any history was read for it. The commit that adds this file is the registration; any
> figure in it changed after the results are read is a defect, said so in the report. This is a SAFETY test
> under S5 (P23 decision 4), not a strategy trial: **the trial count N stays 62**. Nothing here can trade:
> the sender stays DISARMED, no Trading 212 order of any kind, no holdout opened.

## In plain words

Three ways the advisor's core (a world index fund) can behave when markets fall are replayed on 22 years of
history in pounds, at normal (1×) and doubled (2×) costs. A safety rule passes only if it makes the worst
fall at least a third smaller than simply holding, while costing no more than 1 percentage point a year.
The simplest rule that passes is the one wired in. If none passes, today's rule stays.

## History (named now; nothing else is fetched)

- **Judging paths — the S5 22-year series in pounds**, exactly the files S5's brake replay used
  (docs/research/brake_replay_2026-10.md, data/research/brake_replay/, sha256 in its manifest.json):
  **^GSPC, ^NDX, ^FTSE**, 2003-12-01 → 2026-10-12. The last row (2026-10-12, read at 20:06 UK while New York
  was open) is not a final close and is dropped: the paths end **2026-10-09**.
- **Information only (never judged):** URTH in pounds (same folder, from 2012) and **VWRL.L** daily closes in
  pounds from the trading store, where they exist, through the newest final session.
- **Dividends.** The S5 paths are price indices. Every option, on every day it holds the fund, is credited
  the same fixed **dividend allowance of 2.0% a year** (accrued per calendar day, about a world fund's
  long-run yield). VWRL.L is credited the same 2.0% (its price also excludes its payouts).
- **Daily closes, in pounds.** Options START on **2004-10-01** on the three judging paths (the first month
  with a 200-day average on every one), and on the first session with a 200-day average for URTH and VWRL.
- **Gauge inputs (B1 fetches these and nothing else):** ^VIX, RSP and SPY daily closes from Yahoo
  (yfinance, adjusted closes), and FRED's **BAMLH0A0HYM2** (ICE BofA US high-yield option-adjusted spread)
  as FRED's own CSV. Source, fetch time and sha256 of every file are saved beside the data.
- **Cash** earns CSH2's rate where known. CSH2.L's price history in our store is broken by its 1:250 split
  (QT-34), so its rate is NOT known as a clean series: cash earns the **Bank of England Bank Rate** (series
  IUDBEDR from the Bank's own database, source and fetch date noted), accrued per calendar day / 365. If that
  file cannot be fetched, cash earns **0%** and the report says so (this can only hurt options B and C).

## Costs (as in docs/research/cost_wall_2026-10-28.md)

Only through qb2/execution/costs.py: `leg_cost` for a London ETF in GBP (VWRL for the fund, CSH2 for cash),
at stress 1.0 and 2.0. Every option pays one BUY leg on its start day. A sale to cash = the fund's SELL leg +
CSH2's BUY leg; a buy-back = CSH2's SELL leg + the fund's BUY leg. Nothing is charged at the end (every option
is marked at its last close the same way). The pot starts at **£10,000**.

## Timing (no look-ahead)

Decisions are taken after session t's close and fill at **session t+1's close** (P23: "SELL to CSH2 at the
next close"). The fund's own close t drives the stop and the buy-back's 200-day test. Every **gauge** signal,
and OPT-B's VIX test, is read on data dated **strictly before** session t ("the previous close only").
A stop sits at the highest close since entry × (1 − f); it is set at entry from the entry price and only ever
moves up (raise-only).

## The three options — no others

**OPT-A — no stop.** Buy on the start day and hold to the end; an alert only, never a sale.

**OPT-B — today's rule, as the box defines it.** Stop f = 15% from the highest close since entry, f = 10% when
unsettled (^VIX's last close before t above 30, or no ^VIX close in the 5 calendar days before t), raise-only.
A close at or below the stop → sell to cash at the next close and **stay in cash for good** (no buy-back).
(Noted, not measured: the live as-if record also has ADV-0's R6 re-buy, 10% above the lowest close since the
exit. The box names OPT-B without it, and "three options, no others" stands.)

**OPT-C — the three-layer FAILSAFE.**
- *Weather gauge,* five signals, each 1 if in danger, 0 if not, or **missing** (no data: excluded, never
  guessed, and named in the report):
  - **G1** ^VIX's last close above 30, OR up 50% or more over 10 sessions (close ÷ the close 10 sessions
    earlier ≥ 1.5).
  - **G2** the fund's last close below its 200-day simple average (both through the previous session).
  - **G3** breadth: RSP ÷ SPY (equal vs cap weight) below its own 200-day simple average.
  - **G4** credit: BAMLH0A0HYM2 up **1.5 points or more** over 60 sessions (its own rows).
  - **G5** co-movement: the 60-session average pairwise correlation of daily returns of the S5 index set
    (^GSPC, ^NDX, ^FTSE in pounds, and URTH once it has 60 sessions), on the dates all present share, above
    the **80th percentile** of its own previous 504 values (2 years); fewer than 504 earlier values = missing.
  - Score = the number of signals in danger. **0–1 CALM, 2 UNSETTLED, 3+ STORMY.** A missing signal adds
    nothing, so a missing signal can never cause an exit by itself.
- *Layer 1 (UNSETTLED or worse):* the stop tightens from 15% to 10% (raise-only, so it stays tightened), and no
  new buys. "No new buys" means no new money; the buy-back is governed by Layer 3 alone, as written.
- *Layer 2 EXIT:* close at or below the stop, OR the gauge STORMY on 3 sessions in a row → sell to cash at
  the next close.
- *Layer 3 BUY-BACK:* while in cash, when on **5 sessions in a row** the close is above its 200-day average
  (through that close) AND the gauge is CALM or UNSETTLED → buy back at the next close. The new stop is set
  from the re-entry price (the highest close restarts there).

## Measures

- **Average yearly return** = compound annual growth, (end ÷ £10,000)^(365.25 ÷ days) − 1.
- **Worst fall** = the largest peak-to-trough fall of the pot's daily close value.
- Exits (sales to cash), % of days in cash, and for the S5 windows (qb2/research/brake_replay.WINDOWS: 2008 =
  2007-10-01 → 2009-03-31, 2020 = 2020-02-01 → 2020-04-30, 2022 = 2022-01-01 → 2022-10-31): the pot's return
  over the window and its worst fall inside it.

## PASS, and the PICK

An option (B or C) PASSES a path when, **at 2× costs**, over the whole history:
1. its worst fall is at least **one third smaller** than OPT-A's (|fall| ≤ ⅔ × |OPT-A's fall|), AND
2. its average yearly return is **no more than 1.0 percentage point** below OPT-A's.

It PASSES the test when it passes on **at least two of the three** judging paths (^GSPC, ^NDX, ^FTSE).
**PICK the simplest passing option: B before C.** If neither passes, **OPT-B's current live rule stays** and
the report says so plainly.

## Known-answer checks, before any real history (B2)

On planted series (gauge inputs other than the fund itself all missing): a series that falls 40% and
recovers → OPT-C exits and buys back, OPT-A rides it with no exit; a flat series → OPT-C makes zero exits. Any
failure stops Part B and is reported.

## For information only (never used to choose)

- Each signal's **false alarms per 5 years**: a danger episode (a run of danger sessions) is FALSE when the
  fund's lowest close in the 60 sessions from its first day stays above 90% of that day's close.
- Each option's behaviour in 2008, 2020 and 2022 (the windows above).
- Each **"drop one signal"** variant of C (G1…G5 removed in turn, every other figure unchanged).
- URTH and VWRL.L, run the same way.

## The code (one owner each, used by the replay AND by the live advisor)

qb2/guard/weather.py (the five signals, the score, the label), qb2/guard/failsafe.py (the exit/buy-back
state machine for one day), qb2/research/failsafe_replay.py (the runner). Results →
docs/research/S5b_failsafe_results_2026-12.md.

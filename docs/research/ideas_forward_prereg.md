# The ideas paper pot — PRE-REGISTERED (QT-38 F1, Mon 21 Dec 2026)

> Fixed before any code for it exists. The commit that adds this file is the registration. Forward records only:
> nothing here is scored on any date before its arm date, and no past performance of any idea is computed (the
> P24 back-test lock stays shut). These are not back-tests, so **the trial count N stays 62**. Nothing here can
> trade: paper money only, no Trading 212 order of any kind, the sender stays DISARMED.

## In plain words

Two small ideas run on paper beside the core, to see whether either beats it from now on. Each gets half of
£1,236 of paper money (15/85 of the core), and is judged in percent. A third idea is written down but not started.
Nobody will know for about a year whether they are any good, and the page says so.

## The pot

- Notional **£1,236**; **£618** per idea. An idea's result is its own percent since its own start.
- Out of the market = paper money at 0%.
- **Costs** only through qb2/execution/costs.py (`simulate.leg_fractions`), at 1x and 2x: spread, slippage, and on
  US shares the 0.15% currency fee on each leg. Dollar prices are turned into pounds with the store's daily rate.
- **Dividends** as in the core's record: `advisor_rules.income` (US payouts net of withholding).
- **Fills:** a paper trade fills at the open of that market's first session that opens AFTER the run that wrote it,
  never back-dated. A position still open is marked as if sold at the latest close, as the core is.
- **The moving stop, as built** (qb2/guard/stops.py, no new rule): 15% below the highest close since the fill, 10%
  when unsettled (^VIX's close before the day above 30, or none), only ever raised, judged on the close. A close at
  or below it: a paper sale at the next open. The ideas have no brake, so only ^VIX decides "unsettled". Their
  closes have no second-price check (P22 covers the core's close only).
- **A missing figure = no paper trade.** Every figure is read through the advisor's own door (final bars only), so
  while the store holds the core back, the ideas wait too.
- Every written day is recomputed on every run and must match, as the core's is.

## I-01 — fund momentum

- **Names:** VWRL (world), VUSA (US), SMEA (Europe), EMIM (emerging markets), VUKG (UK).
- **When:** the first run that holds the month's last London session E as final, for December 2026 onward. A
  decision taken more than 5 London sessions after E is MISSED and said so; the holding stays as it was.
- **Signal:** each fund's 6-month total return: its close on E over its close on the last London session six
  calendar months earlier (S), times its dividends that went ex after S and up to E, minus 1.
- **Rule:** hold the ONE fund with the best return. Best at or below 0% = paper money. A tie: the order above.
  Already holding it = no trade. After its stop it stays in paper money until the next month's decision.
- **A fund must pass, every month:** every London session from S to E is in the daily store (a session accepted in
  writing in qb2/data/behind.py ACCEPTED, other than S or E, does not count against it); every payout in the window
  is marked OK; its payouts were refreshed on the decision's day (an accumulating fund has none). One that fails is
  left out by name. **Fewer than four = not started** that month (nothing is bought; a fund already held stays).
- **As the store stands today:** SMEA fails (its last clean close is 24 Nov 2023; later rows are quarantined, euros
  on a pence line, QT-20). VWRL, VUSA, EMIM and VUKG all lack Fri 18 Dec 2026, which Yahoo never delivered. So
  unless that close arrives, or the operator accepts the gap, I-01 cannot start in December.
- **Its own start:** the day its first decision is written.

## I-02 — earnings drift

- **Names:** the US shares on the advisor list.
- **Dates and times:** only the snapshots already in the store (qb2/ingest/earnings.py). The store marks every hour
  "recorded, not trusted", because the provider gives New York time for London names. For these US names the hour is
  used ONLY when it is **clear**: the newest snapshot fetched before the results and the first one fetched after
  them that carries a reported figure agree on the date and on the side (before New York's open, or at/after its
  close). Anything else = **unclear timing: no trade, counted**. This reading of the flag is a choice made here.
- **Signal:** the first full session's close (the same day if before the open, the next session if after the close)
  is **4% or more above** the last close before the results, in dollars.
- **Trade:** paper buy at the next open, which must be the session right after that first full session; if the run
  came too late for it = **late: no trade, counted**. Only results published after the arm time count.
- **Size:** five equal slots, each one fifth of the idea's pot, each compounding on its own. Signals beyond the free
  slots are skipped and counted; when one run has more signals than slots, the larger rise goes first, then the
  alphabet. A share already held is skipped and counted.
- **Exit:** the fill's session is session 1; after the close of session 40, or a stop, a paper sale at the next open.
- **Its own start:** the arm date.

## I-03 — news-avoid: WAITING, not started

Idea only: stay out of a share around bad company news. It needs the SEC contact decision, still open. No rule is
fixed, no data is read and nothing is recorded for it until that decision, and then it needs its own registration.

## Judging

- Each idea against the core, in percent, since the idea's own start, at 1x and 2x costs.
- **Too early to judge before 12 months.** To be promoted an idea must have run 12 months forward, be ahead of the
  core after 2x costs, and pass the project's luck test as it stands that day with both ideas counted as attempts.
  Even then it is only a PROPOSE: nothing changes without the operator's own words.
- 4%, 40 sessions, 5 slots, 6 months and the £1,236 are STARTING FIGURES, fixed for this record. Changing one
  ends the record and starts a new registration.

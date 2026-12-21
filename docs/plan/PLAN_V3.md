# PLAN v3 — two parts: a bot that trades, an advisor that suggests

Written 2026-09-26. This replaces [PLAN_V2.md](PLAN_V2.md), which is kept for
history. Only **S1 is built** (the `qb2` skeleton and its environment, commit
`22c67f7`); everything else below is planned, in order, one box at a time.

**How to read this.** Every piece of jargon is explained the first time it
appears. Every claim about Trading 212 now lives in one place —
**[docs/t212/FACTS.md](../t212/FACTS.md)** — with its source, the date it was
checked, and whether it is VERIFIED, UNVERIFIED or CONTRADICTED. Rows there were
read from Trading 212's own documentation on 2026-09-27. Nothing may be built on
an UNVERIFIED row.

**Amended twice on 2026-09-27.** First (S2a): Checking those facts changed one decision: the
broker has no trailing-stop order type and no way to amend an order, so P10's
stop is run by our own code rather than held at Trading 212. See P10. Then
(S2b): the operator reversed the bot's horizon — it now trades **same day and
holds nothing overnight** (P4, replacing "holds days"), which markets it trades
is reopened and settled by a pre-registered test (P17), and the always-on
machine gains real power safety (S13).

Two words used throughout:

- **pot** — a share of the account set aside for one part of the system. The bot
  has its own pot, the advisor has its own, and neither may spend the other's.
- **stop** — a standing instruction to sell if the price falls to a set level.
  A **trailing stop** is one that follows the price up and never moves down.

---

## Operator words

Verbatim, 2026-09-21 → 2026-09-27. Each quote sits on one long line on purpose:
re-wrapping or tidying a quote turns evidence into paraphrase. The typos are his.

> "forget the £10k, we are looking for percentages."

> "I Want to create a short term bot that tries its hardest to immitate the jim simons strategy, and a manual large trader advisor that will automatically suggest long term strategies that advise staying, falling out of a stock and suggesting new stock. nothing should be held for more than a year."

> "You can break rules if you want to in order to make this happen."

> "both, all trades available on Trading 212."

> "The Advisor should track as many holdings as i want, perhaps it can use the 50%/25%/12.5% etc method of the 70% the advisor has in total of the holding investments. reguardless it shouldnt have a limit."

> "the massive amount of money as a 30%+ investment was a bad idea, however i still believe a strong primary investment isa good idea."

> "The escape would be a moving stop that follows the trends untill theres a massive fall that triggers that moving stop. theoretically the same should be the case with every trade, advisor and bot. even the opposite for the bot, a moving buy that triggers when a stock reaches a potential big climb with confidence."

> "The goal for the bot at least, is to be able to leave it alone and profit by doing nothing while it works. the advior will generally be a guide that drives the manual investments course."

> "the bot should be a ground for improvement and constantly iterating and improving itself, it should not get less for doing a worse job, it should be more precise and evolve."

> "If the bot really does THAT badly we can talk about changing it after testing, eg: probably making the 30%/70% scalable by the user or even moving to an all advisor setup, but the dream is to have it all automated honestly."

> "A phone alert should be the last thing to do, unless you can send a message directly from the Trading 212 app on mobile."

> "im using an ISA account, but before that we are using a paper trader."

> "the project will LATER be ported to a always on home PC, that comes at the very end of development."

> "well the stop needs to come from either Trading 212 or the algorithm."

> "the bot trades very short (same day), holds nothing when the PC is off or overnight, sells before shutdown including pre-market; add power-off detection, UPS, auto-restart and an outside watchdog to the home-PC stage (S13); test BOTH markets to the limit after costs — US shares (live yfinance prices, currency fee), London (cheap, prices 20 min late) and a mix — every attempt counted."

**STANDING RULE, 2026-10-20 (QT-23R): the resource cap — a FENCE.** Raising or removing it needs
his own words; lowering it does not. Verbatim:

> "I stopped QT23 halfway through, there needs to be a limit on the amount of memory and CPU it takes up. like 80% limit for each. otherwise the PC cannot take it and will crash."

Everything QuantBot runs, all its processes together, stays at or under 80% of the PC's CPU and
80% of its memory, always: one shared Windows Job Object (qb2/tools/capped.py, job_object.py —
a hard CPU rate cap of 80% AND at most 12 of 16 processors, 80% of RAM, below-normal priority);
every heavy entry point refuses outside it (governor.assert_capped); pools only through
governor.run_pool; the whole PC at ≥ 80% memory pauses new work, ≥ 90% for 60 s stops it cleanly.
*Enforcer:* tests/qb2/test_qt23r_cap.py (live and wall tests, each seen RED) and the qb2 suite's
own refusal to start outside the cap.

---

## The two parts

| | **BOT** | **ADVISOR** |
|---|---|---|
| who acts | it trades by itself | it suggests; **he** places every trade |
| holding time | **same day** — flat every night | weeks up to 12 months |
| what it trades | the cheapest instruments to hold and turn over | shares he actually wants to own |
| method | Simons' **method**: many small patterns, one combined model, strict costs, no human overrides | reasons in plain words for hold / exit / new buy |
| his job | watch it | decide, using it as a guide |
| pot | 30% | 70% |

**Shared by both:** one app, one journal, one data layer, one validation
firewall. Neither part gets its own private version of the truth.

**The honest limit.** We cannot copy Jim Simons. He could bet on falls
(*shorting*), borrow to amplify positions (*leverage*), and buy data and speed
that cost more than this whole account. We have none of that, and our price data
is free and roughly a quarter-hour late. So we copy his **method** — many weak,
independently tested patterns combined, with costs taken seriously and no
overriding on a hunch — and we do not copy his speed or expect his returns.

**Rules that may be broken if the evidence says so** (he said: *"You can break
rules if you want to in order to make this happen"*): the 1% risk-per-trade rule
(see D1 and D2 below) and the bot trading only ETFs. Breaking one means testing
the change, not preferring it.

**Rules that are never broken:** every idea we try gets counted, costs live
inside every backtest, a search loop stops when it is correct or out of ideas and
**never on profit**, and nothing touches real money until it has been proven on a
practice account.

---

## Decisions

Twenty-two decisions. Each has a rule and an **Enforcer** — the test or check that
holds it. Numbers that have not been tested yet are labelled a *starting figure,
tested first*, because an untested number that gets believed is how a plan
quietly becomes a guess.

**P1 — The advisor only ever suggests.** It never buys or sells for him. The one
and only thing the system does automatically to holdings he bought himself is
move their stop (P10), because a stop that needs a human awake is not protection.
*Enforcer:* the journal tags every position `bot` or `advisor`, and the bot is
permitted to sell only `bot`-tagged positions; a test plants an `advisor` position
and proves the bot refuses it.

**P2 — The account splits 70% advisor / 30% bot.** The bot keeps its **30%** and
is **not shrunk** for a poor run — he was explicit that it "should not get less
for doing a worse job". After a real test period he may revisit the split (he
suggested making it user-set, or going all-advisor); the stated aim is full
automation. *Enforcer:* a pot-limit check runs before every bot order and every
advisor suggestion, and refuses anything that would spend past its own pot.

**P3 — Judged in percent, after costs, against doing nothing.** No pounds-per-day
target: *"forget the £10k, we are looking for percentages."* The benchmark is a
do-nothing global index fund (D3). Returns are measured in pounds terms including
the effect of currency moves and dividends, so a US holding that rose while the
dollar fell is not reported as a win it was not. *Enforcer:* the firewall report
and the scorecard both show all three figures — bot, advisor, benchmark — and a
test fails if any is missing.

**P4 — The bot trades SAME DAY and holds nothing overnight.** Replaced
2026-09-27 at the operator's instruction; the old "holds days" rule is in the
superseded table. It goes flat:

- before each market's close — last sell **15 minutes** before the bell
  (*starting figure, tested first*);
- overnight, always;
- before any shutdown, sleep, restart or lid-close;
- whenever the machine might be about to be off.

If a shutdown lands during US extended hours it sells with `extendedHours=true`
(FACTS.md row j1). **No buy is ever sent into a closed market**: an order placed
while the market is shut would be queued to the next open and fill with nothing
watching it (row j2 is UNVERIFIED, which is exactly why we do not rely on
knowing), and the bot's whole safety story is that it is present for every
position it holds. Pending bot orders are cancelled at close and before
shutdown. Waking after an unplanned stop, it sells any bot holding **first**,
then writes an incident.

Which market it trades is no longer assumed — P17 settles it by test.

*Enforcer:* a **flat check** — at session end and before any shutdown, zero bot
positions and zero pending bot orders. Any bot holding found overnight is an
incident and trips `STOP_NEW_TRADES`.

**P5 — The bot improves itself, unattended.** New candidate versions
(*challengers*) run in **shadow** — on the same prices, recording what they would
have done, risking nothing. A challenger replaces the live version only after
beating it on data neither was fitted on, after costs, over a period fixed in
advance. *Enforcer:* the challenger gate, plus `trials.jsonl` and **Deflated
Sharpe** — a score marked down for how many things were tried, because trying
enough ideas guarantees one looks brilliant by luck.

**P6 — The advisor's universe is every US and UK share available on Trading 212,
filtered for liquidity, and never overlapping the bot's list.** *Liquidity* means
enough daily trading that our own order does not move the price. The no-overlap
rule matters more than it looks: if both parts held the same share, one part's
stop would sell the other part's position. *Enforcer:* a universe test asserting
the two lists are disjoint and that every advisor instrument passes the filter.

**P7 — The advisor reviews weekly, and checks for urgent exits daily.** A weekly
rhythm for thinking, a daily one for danger. *Enforcer:* both scheduled jobs are
proven red-on-broken — deliberately broken once, watched to fail — before either
is trusted.

**P8 — Advisor sizing: as many holdings as he likes, one strong primary, caps on
concentration.** No limit on the number of holdings, as he asked. One primary
position may be up to **25%** of the advisor pot — he judged a 30%+ single
investment "a bad idea" but still wanted "a strong primary investment". The rest
are sized by confidence, with caps per sector and per theme, and rebalancing only
when weights have drifted a lot, because frequent rebalancing is a fee machine.
25% is a *starting figure, tested first*. *Enforcer:* a pre-suggestion check that
refuses any suggestion breaching the primary cap or a sector cap.

**P9 — A scorecard records every suggestion as if it had been followed.** Kept
separately from what he actually did, so the advisor is judged on its own advice
rather than on his execution of it. It also runs his three sizing ideas side by
side as shadow portfolios — halving (50/25/12.5), his gentler 25/20/15, and
confidence-based-with-a-cap — and the evidence picks the winner. *Enforcer:* the
shadow portfolios, reconciled daily against recorded suggestions.

**P10 — Every trade gets a trailing stop, and the stop is run by the
ALGORITHM.** He said: *"the stop needs to come from either Trading 212 or the
algorithm."* It comes from the algorithm, because the broker cannot do it —
Trading 212 has **no trailing-stop order type and no amend endpoint**
(FACTS.md rows d1 and d2, checked 2026-09-27), so a stop held there could never
be moved up without cancelling and re-placing it, and a cancel-and-replace that
fails halfway leaves a position with no protection at all.

So: our code holds the stop level, checks prices while it is running, and sells
by **market order** when the level is crossed. Set when the position opens; the
distance is drawn from how much that instrument normally moves, so a jumpy share
gets more room than a calm one; tightened when markets are unsettled. It is
**only ever raised, never lowered**, and every open position has one.

Two limits, stated plainly rather than glossed:

- **It only watches while the machine is awake.** On a sometimes-off laptop the
  stop is checked on waking and acted on then — a gap, not a guarantee. This is
  why real money waits for the always-on home PC (S13, S14) rather than arriving
  before it.
- **For the BOT that gap is now zero**, because P4 makes it flat whenever the
  machine may be off: a stop it does not need is a stop that cannot fail. The
  gap remains real for the ADVISOR, which holds for months, and that is the part
  S13 is protecting.
- **No stop survives an overnight gap.** If a share opens far below the level,
  the sale happens down there. That is true of broker-held stops too.

*Enforcer:* a **stop ledger** — every open position must have a stop, no stop may
ever be lowered (a test tries and must fail), the catch-up on waking is logged,
and the daily sync flags any position he opened by hand that has no stop yet.

**P11 — The bot may also have moving buys.** The opposite of a trailing stop: an
order that triggers when a price climbs convincingly, which is what he described.
Candidates only, with nothing adopted unproven. *Enforcer:* the full firewall,
same as any other signal.

**P12 — Each pot has a brake, measured from its own peak.** Down **10%**: no new
buys and stops tighten. Down **15%**: the bot pauses until he says go, and the
advisor's message becomes hold off. Both are *starting figures, tested first* —
against 2008, 2020 and 2022, and against false alarms, because a brake that
triggers on ordinary dips is worse than no brake. *Enforcer:* a brake check
before every order and every suggestion.

**P13 — Nothing is held longer than 12 months.** At the limit a position is
sold, or re-justified from scratch as a brand-new buy with a fresh stop. His
rule: "nothing should be held for more than a year". *Enforcer:* an age check
that flags every position approaching the limit and blocks silent rolling-over.

**P14 — The price is checked before any automatic trade — but NOT against the
broker, because it cannot tell us.** Redesigned 2026-09-27: FACTS.md row h says
Trading 212 reports a price only for an instrument we already hold, so there is
no broker quote to compare a new buy against. Three checks instead, all
*starting figures, tested first*:

- **age** — the quote must be younger than that market's normal delay plus a
  margin. London's delay is not yet measured (row o), so until it is, the margin
  is the whole rule rather than a refinement.
- **band** — the price must sit inside a sane band around recent bars. A feed
  that hands us yesterday's price, or a decimal-point error, fails here.
- **cap** — the order is small enough that a wrong price costs at most a set
  slice of the pot. This is the check that works even when the other two are
  fooled.

After the fill, the recorder compares fill against expected; a gap beyond the
*starting figure* trips `STOP_NEW_TRADES` **for that market only**, because a
bad feed is usually one market's problem.

*Enforcer:* both the pre-trade checks and the post-fill comparison, each proven
red-on-broken before being trusted.

**P15 — The bot never holds a share through its results announcement.** Earnings
days are coin-flips with a spread, which is the opposite of a small repeatable
edge. The advisor, which holds for months, instead warns him beforehand.
*Enforcer:* an earnings-date check that blocks a bot entry into the window and
raises an advisor warning before it. Since QT-17 the same check runs inside every
intraday back-test, asked exactly as the sender asks it (qb2/research/p15.py).
*P15 history, operator GO 2026-10-16 (verbatim):* "GO on P15 history: in back-tests
only, a results date counts as known from the results date before it, if that
earlier date is before 2026-10-02; from 2026-10-02 only knowable_time counts; a share
with no date on record stays blocked." Built in QT-18 A1 (qb2/research/p15_history.py,
research only; the live path cannot reach it): known from the CLOSE of the date
before; snapshots cumulative; the first date on record never known early; a gap over
1.5 × the share's median (capped at 182 days) blocks as a missing quarter.

**P16 — Practice account first, real ISA later, phone alerts last.** Trading 212
demo until the graduation rubric passes; then a Stocks ISA (a UK account where
gains are not taxed) at a small size. Phone alerts are built last, exactly as he
asked. *Enforcer:* the rubric in `docs/MANIFEST.md` gates the move to real money,
and phone alerts are the final stage (S15) so they cannot be built early. The order is: prove it on paper (S12), move to the always-on home PC (S13), then the ISA at a small size (S14) — he put the home-PC port at "the very end of development", and the algorithm-held stop of P10 is the reason it comes before real money rather than after it.

**P17 — Which market the bot trades is decided by test, not by preference.**
Pre-registered here, on 2026-09-27, **before any intraday result exists** — that
is the whole point of writing it down now. Three arms:

1. **US shares** — prices live enough to act on, but a 0.15% currency fee each
   way (FACTS.md row l), so 0.30% of a round trip is gone before any edge.
2. **London** — cheap to hold, and shares carry 0.5% stamp duty on the buy
   (rows m1–m3) while ETFs and AIM shares do not, so the two are costed
   separately, never lumped together. Prices arrive late; how late is not yet
   measured (row o).
3. **A mix** of both.

Every arm runs at **1× and 2× costs**, with each market's data delay built into
the test: the bot decides on the price it would really have seen, and the fill
happens at the next available price after the order, plus slippage. The
**known-null gate must first score worthless on intraday data** — a firewall
proven on daily bars has not been proven on minutes. Every variant of every arm
goes to `trials.jsonl`, and Deflated Sharpe is computed over the whole count, not
per arm, because choosing the best of three is three lottery tickets.

The bar does not move: beat the benchmark (D3) and the best single signal, after
2× costs, on unseen data. **If no arm passes, the bot stays off and we say so.**
The tests are never loosened to let it through (SCARS #21 — a loop stops on
correct or exhausted, never on profit).

*Enforcer:* the firewall, `trials.jsonl`, and a gate test asserting three arms,
two cost levels and the delay rule.

**P18 — Minute bars are only used where minute bars exist.** Agreed by the
operator on 2026-10-03, in their own words: *"GO on P18 — 'Minute bars are only
used where minute bars exist.'"* A thinly-traded share has no bar in a minute when
nothing traded, and that is data about the market, not a hole to be filled. Every
name carries a label from the 1-minute census — MINUTE_OK or FIVE_MIN_ONLY — and
asking for minute data on a FIVE_MIN_ONLY name is refused at the data layer. The
cautious label is the default; demotion is immediate, promotion needs two
consecutive passing censuses. *This changes no gate:* the census still measures
every name in the active universe, and the label is reported beside that figure,
never inside it. *Enforcer:* the access-layer test, and a test that the census
denominator is unchanged by labelling.

**P19 — The EMAs and Keltner Channels are candidates, not instructions.** Agreed
by the operator on 2026-10-03, in their own words: *"GO on P19 — 'The program
follows the EMA 9, EMA 21 and EMA 50, as well as using Keltner Channels.'"* The
requirement itself, verbatim: *"The program follows the EMA 9, EMA 21 and EMA 50,
as well as using Keltner Channels."* They enter the system the way every other
idea does. For the **bot**, each is a candidate signal, pre-registered below and
put through the firewall one at a time; **only the ones that survive feed the
confidence score** — a signal that fails is not quietly kept because it is
popular. For the **advisor**, all four are drawn on the charts from the start,
because the operator reads them, but they may only appear in a written suggestion
once they have been tested. Built in **S4**.

*Settings, fixed on 2026-10-03 before any result exists.* Keltner's middle line is
**EMA 21**, so the channel adds no parameter of its own; its bands are **± 2.0 ×
Wilder ATR(14)**, reusing the ATR already defined in the codebase so there is one
definition rather than two that drift. Bars are **5-minute for the bot** and
**daily for the advisor**.

*Pre-registered trial list.* These are the variants S4 will test, written down
**before any result is seen**, because a trial count decided afterwards is not a
trial count. **Nine rules × two bar sizes = 18 trials.** Each rule's exit is the
mirror of its entry, fixed, not a free parameter.

| # | rule | entry |
|---|---|---|
| 1 | price × EMA 9 | close crosses the EMA 9 |
| 2 | price × EMA 21 | close crosses the EMA 21 |
| 3 | price × EMA 50 | close crosses the EMA 50 |
| 4 | EMA 9 × EMA 21 | the fast EMA crosses the medium |
| 5 | EMA 9 × EMA 50 | the fast EMA crosses the slow |
| 6 | EMA 21 × EMA 50 | the medium EMA crosses the slow |
| 7 | stacked EMAs | EMA 9 > EMA 21 > EMA 50, all three aligned |
| 8 | Keltner breakout | close crosses the upper band |
| 9 | Keltner reversion | close touches the lower band and closes back inside |

Each is run on **5-minute** and on **daily** bars: 18 trials in total, long-only.
**"Close crosses the Keltner middle" is deliberately absent — it is rule 2.** The
middle line IS the EMA 21, so counting it again would be the same test wearing a
second name and would flatter the deflated score.

*Adding anything to this list later is a NEW trial and must be logged in
`trials.jsonl` before it is run* — including a second band multiplier (1.5 or 2.5
would be four more trials across the two Keltner rules and two bar sizes), a third
bar size, or a short side. Deflated Sharpe is computed over the whole count, not
per idea, because trying enough variants guarantees one looks brilliant by luck.

*Expected to be hard, said in advance:* EMA crossings on 5-minute bars fire often,
and the bot pays 0.40% a round trip on US shares and 0.70% on UK ones (measured,
S3b), so a rule that is right slightly more often than not can still lose money on
turnover alone. If none of the 18 passes, they are not used and we say so (SCARS
#21 — a loop stops on correct or exhausted, never on profit).

*Result, 2026-10-11 (QT-15, batch 1 of 1, N = 18): **none survived.*** All 18 FAIL
walk-forward at 2× costs, so no holdout was opened. 5-minute (bot, OOS 2026-07-21 →
09-18): −23% to −95% net vs VWRP +2.65% — turnover, as said in advance. Daily
(advisor, OOS 2024-10-07 → 2025-10-09): best +9.83% (EMA 9 × EMA 50) vs VWRP
+17.39%; highest Deflated Sharpe 0.872. No EMA or Keltner rule feeds the confidence
score; none is a candidate for S6/S7. The advisor may still DRAW them (above), but
not cite them. Detail: docs/research/P19_results_2026-10.md.

*Enforcer:* the firewall's pre-registration check, a test that every indicator
feeding the confidence score has a firewall result, and a trial count in
`trials.jsonl` that includes every variant tried.

**P20 — The price is cross-checked against the broker, by holding an anchor in
every name the bot may trade.** Agreed by the operator on 2026-10-04, in their own
words: *"GO on P20 — 'Compare yfinance with Trading 212 prices: hold one share of
each bot name in the practice account so Trading 212 prices all 50, and
cross-check before every trade.'"* This reverses the limitation P14 was built
around. FACTS row h is still true — Trading 212 prices only what we **hold** — so
the answer is to hold a little of everything the bot may trade, and the broker
then prices all of it. Built in **S4**. How this is handled with real money is
decided at **S14**, not before.

*The anchor is fenced.* The bot **never sells an anchor**, they are **excluded
from the bot's results and from its pot**, and flatten (P4) leaves them alone. An
anchor is measuring equipment, not a position: counting it as performance would
mean the bot's record included 50 holdings it never chose, and letting flatten
sell it would blind the very check it exists to feed.

*Units first, because this is where it would go wrong.* Trading 212 quotes London
in pence or pounds or dollars depending on the line (FACTS row r); the clean store
is in pounds. **Both sides are converted to the instrument's own quote currency
before anything is compared.** An unconverted comparison makes every pence-quoted
London name disagree by 100x, which would halt the market every morning.

*The mismatch rule — all STARTING FIGURES, tested first.* Let `gap` be the
absolute difference between the two prices as a fraction of the broker's price:

| gap | what happens | why that number |
|---|---|---|
| over **0.25%** | recorded as a warning; the trade proceeds | yfinance runs about 1.6 minutes behind (row o, one session). A liquid name can drift this far in that time, so it is worth seeing but not worth stopping for. |
| over **max(0.5%, 1 × the name's recent 5-minute ATR ÷ price)** | **that name's trade is blocked** | 0.5% is more than a large-cap usually moves in 1.6 minutes, so a bigger gap is likelier an error than a move. The ATR term exists because on a volatile name 0.5% *is* noise — a fixed threshold would block good trades and teach us to ignore the alarm. |
| over **5%** on any one name, **or** the block threshold breached by **3 or more names in the same market in one sweep** | **STOP_NEW_TRADES for that market** | One name disagreeing is a name problem — a wrong ticker, a corporate action, a stale anchor. Several at once is a *feed* problem, and a feed problem is not something to trade through. |
| **no comparison possible** — anchor missing, broker unreachable, or the broker's own price older than its age limit | **that name's trade is blocked**, naming which and why | The check existing but not running must never read the same as the check passing. |

*The obstacle, measured on 2026-10-04 rather than discovered later.* **One whole
share of each of the 50 names costs £14,032** — more than the entire £10,000 demo
account, and far more than the bot's 30% sleeve of it. So the anchor cannot be one
whole share. Trading 212 does hold **fractional** quantities (row g: a position of
12.5711224 shares), so the anchor should be the smallest quantity the broker
accepts — roughly a pound in each name, about £50 in total, which prices all 50
just as well. **The minimum order the broker accepts is NOT on record** (no FACTS
row), so it must be established before S4 builds this.

*Enforcer:* a test that the anchor list covers every bot name, a test that flatten
and the results both exclude anchors, a units test that a pence-quoted name does
not read as a 100x mismatch, and a test that a missing comparison blocks rather
than passes.

*Addendum, 2026-10-04 — the anchors are bought by the program (QT-12).* The
operator's words, verbatim: *"write the anchor-buyer box (QT-12) — P20 anchors
bought by the program, practice only, fenced; S3 close becomes QT-13"*, and from
the session before: *"Can't the algorithm do this? this is what we a building
for"*. So:

- **An anchor is the smallest practical fractional amount — a target of about £1
  — not a whole share.** Measured: whole shares of all 50 cost £14,032, more than
  the £10,000 account.
- **Anchors are bought and topped up by the program, on the practice server
  only,** through one fenced module, `qb2/execution/anchors.py`, which is not the
  bot's sender: it can only buy, it uses its own order key, it buys only while that
  name's own market is in its regular session, and it never resends an order whose
  outcome is unknown. Its caps are the £1 target, £3 per order, £100 lifetime
  (every anchor buy and top-up together) and 50 orders a day, and a cap is never
  raised without the operator's GO. It is the only order path that exists before
  S10, and the bot cannot import it.
- **The anchor reserve sits outside BOTH pots** — neither the bot's 30% nor the
  advisor's 70% — so it changes neither pot's size nor either part's results.
- **Real-money anchors are decided at S14.** Until then the module refuses the
  live server outright, before any network call is made.
- What this does not change: the cross-check rule above is still built in S4, and
  buying an anchor arms nothing — the bot's sender stays disarmed.

*Addendum, 2026-10-10 — the lines scaled for the measured delay (QT-14A).*
STARTING FIGURES, applied under the STANDING GO of 2026-10-07. The warn and block lines above were written
for a 1.6-minute feed delay; row o measured US 1.25 and London 16.66 minutes, so
each market's lines are multiplied by √(delay ÷ 1.6), the ATR term included:

| market | scale | warn | block |
|---|---|---|---|
| US | ×0.884 | over **0.221%** | over max(**0.442%**, 0.884 × 5-minute ATR ÷ price) |
| London | ×3.227 | over **0.807%** | over max(**1.613%**, 3.227 × 5-minute ATR ÷ price) |

The 5% single-name stop and the 3-names rule are **not** scaled: they bound a feed
error, not a drift, so they stay on the strict side. Built in
`qb2/execution/xcheck.py`, wired into the sender's chain (disarmed), and running
in **SHADOW** in every in-session recorder run (`data/raw/xcheck/`) so the false
alarm rate is measured before the check guards a trade.

*Addendum, 2026-11-10 — one more anchor, VWRL, on its own pinned list (QT-31).*
The operator's words, verbatim, 2026-11-09: *"Yes, write it"* (his answer to "Shall
I write the box for a VWRL anchor at a London session?"); *"change this for 6am"*;
and *"Do not ask for permission to do things, i will be gone after i paste it"*.
Those asked for this box, its timing and its running alone. **None of them is the
GO for the buy**, which reads: *"GO on VWRL anchor: add VWRL to a separate pinned
anchor list and buy one practice-account anchor of about £1 through the anchor
buyer, inside the £100 cap."* It was not typed when QT-31 was pasted (Tue 10 Nov,
06:05 UK), so it is still needed. So:

- **VWRL is the ADVISOR's fund (ADV-0), not one of the bot's 50**, so it cannot go
  in the agreed 50-name file, whose bytes, hash and exactly-50 check do not change.
  It gets its own list, `docs/universe/anchor-extras-v1-2026-11.json`: exactly one
  entry, copied from the advisor list (VWRL.L, VWRLl_EQ, ISIN IE00B3RBWM25, London
  Stock Exchange, GBP), its bytes pinned by hash in `qb2/execution/anchor_extras.py`.
  A changed file, or any name but that one, is refused. A second name is a new
  decision.
- **It serves P22.** Trading 212 prices only what we hold (FACTS row h), so until
  VWRL is held its stop-driving close is checked by the backup feed alone.
- **Unchanged:** the caps (£1 target, £3 an order, £100 lifetime for every anchor
  together, 50 orders a day), the practice-only host, and every fence F1–F13; only
  F4's wording changes, to name both files. Like every anchor, VWRL's sits outside
  both pots and every result, and flatten leaves it alone.
- **The order is his own command**, typed by him in his own terminal
  (`python -m qb2.execution.anchors --live`, inside the cap) on a weekday during
  London's session. No session places it, and nothing is scheduled to place it.
  **Not a trial; the trial count N is unchanged.**

**P21 — Until a bot strategy survives, the bot's 30% follows the index fund, as if
(G3, option (c); QT-29).** The operator's decision of 2026-10-29 07:42 UK. He
CHOSE it from a question, he did not type the GO line. The mentor asked "what
should the bot's 30% do?" and he chose, verbatim: *"(c) Follow index
(Recommended)"*. The option text shown to him, verbatim: *"Until a bot strategy
passes, the bot's 30% follows the index fund with the 15% big-fall stop."* It is
recorded as QT-28's option (c) (docs/reports/QT-28.md, 5a3683e, DECISION REQUESTED
G3), whose GO line reads: *"GO on bot to index: until a bot strategy survives, the
bot's 30% follows ADV-0 with the big-fall stop."* Both are cited here and in
docs/reports/QT-29.md.

*What it is.* A bot pot beside the advisor's, scored by P9's method: a notional
**£3,000**, 30% of the notional £10,000, so the two pots read 70/30. Results are
in percent at 1× and 2× costs, against the same benchmark (D3). It is **paper
only**. Nothing is sent to Trading 212, the sender stays DISARMED and no order
object is built. **It is NOT a trial and NOT a strategy**, so the trial count N is
unchanged. It is the bot's resting state while no bot strategy has survived. P17's
"the bot stays off" still holds for trading. **S6 stays OPEN**, and a future
survivor replaces this pot only on his words.

*The mapping, written before any code (B2):*
- **Instrument: VWRP**, Vanguard FTSE All-World, accumulating (ISIN IE00BK5BQT80,
  `VWRPl_EQ`, London, GBP). It is already on the bot's list and is D3 itself. The
  advisor holds VWRL. The two are kept apart on purpose (QT-23: no overlap), so
  the pots never hold the same line. VWRP reinvests its dividends inside the fund,
  so its price is its total return. Against D3, the pot's result then shows only
  its costs and its timing.
- **Timing: ADV-0's own signal.** The pot is in when ADV-0 is in, and out when
  ADV-0 is out. On each session it processes, the run right after the advisor's
  issues the bot pot's BUY or SELL whenever its state differs from ADV-0's. That
  BUY or SELL fills by P9's rule, at the open of the first London session that
  opens after it, which is the same open as ADV-0's own. Arm date = the first
  session processed after the deploy. On that day the pot follows whatever ADV-0
  then holds. No back-fill is counted as results.
- **Its own stop on VWRP's closes.** It sits **15%** below the highest close since
  the fill, or **10%** when unsettled: its own brake on, ^VIX's previous close
  above 30, or no ^VIX close within 5 days. The stop only moves up. It uses the
  same rule as ADV-0 (`stops.fall_level`, the one copy). A close at or below it →
  the pot sells at the next open. The bot is automatic, so this is a sale, not an
  alert. After its own stop, while ADV-0 still holds, it buys back by ADV-0's own
  re-buy rule (R6) on VWRP's closes, or on ADV-0's next buy, whichever comes first.
- **Its brake: the bot's own, as built (P12), unchanged.** At 10% below its peak:
  no new buys, and the stop tightens to 10%. At 15%: PAUSED until his words
  (`clear_pause`, pot bot). The bot's-brake decision stays open.
- **Costs** come from costs.py at 1× and 2×: a London ETF in GBP pays the spread
  and slippage, with no stamp duty and no FX. The pot is marked as if sold at each
  close and reconciled to the penny every run. The record is kept in
  `data/qb2/bot_pot/`, with its brake lines in `data/qb2/brakes.jsonl` (pot
  `bot`). Its block sits under the advisor's on the status page.
- The alternative, PROPOSED and not chosen: the bot pot holds VWRL too. That would
  be one line for both pots and simpler, but the pots would overlap.

*Enforcer:* tests/qb2/test_qt29_bot_pot.py checks each rule, written fail-first:
it follows ADV-0's day, both in and out; the stop only moves up and is 10% when
unsettled; the brake applies; it reconciles to the penny; and no order object can
be built, with the sender's DISARMED state asserted. The qb2/advisor wall adds
that no order path is imported.

**P22 — A second price check on every closing price that drives a stop (QT-30).**
The operator's words, verbatim: 2026-11-08 00:41 *"cant you find the closing price
to confirm it elsewhere?"*; 01:09 *"it could use a secondary confirmation,
thoughts?"*; 02:38 *"Alright give me QT-30, and tell me when to paste it"*; 02:39
*"ok. update this QT-30 for 6pm"*. He accepted the mentor's proposal by replying
"Alright give me QT-30"; he did not type its suggested GO line, which reads: *"GO on
second price check: confirm every closing price that drives a stop with Trading
212, with a practice-account VWRL anchor inside the £100 cap."* Both are cited here
and in docs/reports/QT-30.md. **Not a trial; the trial count N is unchanged.** Paper
only: nothing here can trade.

*The second prices, defined before any code.*
- **Trading 212's closing price** for a London session is the broker's
  `currentPrice`, read by the newest recorder run from 10 minutes after that
  session's close until the next London open. Trading 212 gives a live price only,
  never a stored close, and only for a name we hold (FACTS row h): VWRP is held (an
  anchor, 0.0070 shares), VWRL is not. Read at any other time, it is not that
  session's close and does not count.
- **The backup feed** is CNBC's daily bars, independent of Yahoo: read for 68
  sessions (3 Aug to 5 Nov 2026) for each fund, every close matched the store to
  the penny. Both probably carry the exchange's own official close, so this catches
  a fault in a feed, not an error at the exchange. Stooq, the first choice, now
  sits behind a browser check, which is not to be got round. The feed is
  undocumented; see the report's "Decided while you were away".
- Trading 212 comes first. The backup is used only when Trading 212 has no close
  for that session. Until VWRL's anchor exists it is checked by the backup alone,
  and its status line says "backup feed only — Trading 212 anchor pending".

*The rule.* `gap` = |store's close − second price| ÷ second price, both in pounds.
- Each stop-driving close gets one status: **CONFIRMED** (gap ≤ 0.5%), **DISAGREE**
  (gap > 0.5%), or **UNCONFIRMED** (no second price).
- **The stop is RAISED only on a CONFIRMED close.**
- **A stop HIT is never suppressed.** A store close at or below the stop issues the
  SELL whatever the status; if not CONFIRMED it is marked "UNCONFIRMED — check the
  price yourself". On DISAGREE, if ANY price we hold for that session is at or
  below the stop, the SELL is issued, flagged: missing a real crash is worse than a
  false alarm.
- One line per stop-driving close in an append-only journal
  (`data/qb2/price_check/journal.jsonl`): the prices, gap %, source, fetch time.

*Enforcer:* tests/qb2/test_qt30_price_check.py, written fail-first: confirmed
raises; unconfirmed does not; a hit on an unconfirmed close still SELLs, flagged;
disagree with one source at or below the stop SELLs; the 0.5% edge on both sides;
pence against pounds; a missing feed is never CONFIRMED; the journal only appends.

**P23 — The forward path: chart-strategy hunting ends, the bot is removed, the advisor's as-if pot sells by itself (QT-36).**
The operator's words, verbatim (Thu 3 Dec 01:52 UK): *"go with the forward path, auto-sell, remove the bot"*.
Recorded on Fri 4 Dec 2026 by QT-36, before any code, as the six decisions the mentor's box set out for
those words (the box was moved from Thu 3 Dec, when usage was full and nothing ran):
1. **Forward path.** Hunting for chart/price trading strategies ENDS. **N stays 62** and **S6 CLOSES as
   "no survivor"**. New ideas will later run FORWARD on paper only (Stage 3), never backtested.
2. **Structure:** about **85% CORE** (the world index fund, the advisor) and about **15% IDEAS pot** (paper,
   Stage 3; not built in QT-36).
3. **Remove the bot:** the same-day bot and the P21 bot pot are retired. The bot pot's record freezes at its
   last row; its ledger and history files are kept, readable. Bot code leaves every scheduled path and is
   marked RETIRED; it is deleted only at Stage 2's trim, after tests prove nothing calls it.
4. **Auto-sell:** when the advisor's safety exit triggers, the **as-if** pot SELLS into the cash fund
   (**CSH2**) by itself and BUYS BACK by rule, with no waiting for him. As-if/paper only: no Trading 212 order
   of any kind; the sender stays **DISARMED**. Which exit and buy-back rule is chosen by the pre-registered
   safety test docs/research/S5b_failsafe_prereg.md (a safety test under S5, not a strategy trial: N
   unchanged); if no option passes, today's rule stays.
5. **Go-live gate (real money only after he is SURE), ALL of:** (a) **at least 3 months** of the as-if core
   and failsafe with no faults; (b) the real Trading 212 stop order has triggered correctly in the **PRACTICE
   account** (Stage 2); (c) **his own words**. Nothing in the code may arm without all three. The standing
   rule that real money needs his own words is unchanged.
6. **2% a month is his STRETCH TARGET**, shown on the weekly page beside the actual result. It is a
   **display line only**: it must **never change sizing**, risk or any rule.

*The stages of the forward path:* Stage 1 = QT-36 (this decision registered, the failsafe test, the bot
retired, auto-sell as-if). Stage 2 = the real stop order proven in the practice account, and the retired
code trimmed. Stage 3 = the ideas pot, forward on paper.

*Enforcer:* tests/plan/test_plan_v3.py (these words, the gate, the display-only target, S6 CLOSED);
tests/qb2/test_qt36_failsafe.py (the known-answer checks, the auto-sell, a missing signal never exits by
itself, the 2% line unreadable by sizing or risk code); tests/qb2/test_qt36_bot_retired.py (no scheduled
path imports retired bot code; the bot pot's record frozen, not deleted).

**P24 — Back-testing ENDS; it starts again only on his own fresh words (QT-37A).**
The operator's words, verbatim (Fri 4 Dec 2026, 19:50–19:52 UK): *"why am i still having backtests run?
remove them please"* · *"some are still running and started just now, please remove them"* · *"Lets run the
removal part right now."*
1. **Back-testing ENDS.** No replay of history runs, of any kind, unless he says so. P23 already ended the
   hunt for chart/price strategies; P24 ends the rest.
2. **DROPPED:** S5c (testing today's rule with its R6 re-buy and CSH2 cash), the weather gauge's 2025/26
   replay, and the news trial (docs/research/news_trial_prereg_DRAFT.md, marked DROPPED and kept). News may
   return only as a **forward paper test in Stage 3**, never back-tested.
3. **The live rule stays as it is:** ADV-0 holds VWRL; a 15% stop below the highest close (10% unsettled),
   raise-only; a crossed stop is an URGENT-EXIT alert, counted as sold at the next open in the as-if record;
   R6 buys back. The weather gauge stays **display only**.
4. **A lock, not a promise.** Every back-test entry point (each `main()` in qb2/research, and the firewall's
   `load` and `score`) refuses to start, in one plain line and a non-zero exit, unless
   data/research/BACKTEST_GO.json exists and holds his own words with a date within 24 hours. No code writes
   that file; only a box quoting his words creates it. The daily forward work (the recorder, the status push,
   the advisor's daily step, shadow-rule scoring on live prices, the weather gauge) never asks for it.

*Enforcer:* tests/plan/test_plan_v3.py (these words); tests/qb2/test_qt37a_backtest_lock.py (each door
refuses without the GO, red first; nothing else asks for it; nothing writes the file; the forward work never
reaches a locked door).


**P25 — The switch-off: the paper money comes out, and stays out until his own words (QT-37).**
The operator's words, verbatim (Fri 4 Dec 2026, UK): 23:31 *"That being said, if the checker goes offline, its
best if we take out the paper trades we put in."* · 23:32 *"well yes? just for that we are turning everything
off for the moment of change, lets take our paper money out."* · 23:34 *"B."* (= switch everything off
completely, not keep recording) · 23:37 *"At the moment, No tests or checks need to be conducted untill we
actually have something to test on them."* · 19:51 *"it keeps opening console line everytime. any way to get
it to stop?"*
1. **The paper money comes out.** ADV-0's whole as-if advisor pot is recorded as SOLD at Fri 4 Dec's close
   (the store's CONFIRMED close; 1x and 2x costs), into cash at 0% (CSH2's rate is not known; P23's CSH2
   cash is not modelled). Paper only: no Trading 212 order, no anchor ledger write.
2. **Everything is switched off for the change** — done by his own hand, Mon 7 Dec 07:29 UK: QB2-Recorder,
   QB2-StatusPush, QuantBot-Daily and QuantBot-Monthly DISABLED in Task Scheduler. No code enables, deletes
   or changes a scheduled task.
3. **Nothing buys back until his own words.** A HOLD-CASH flag (data/qb2/advisor/hold_cash.jsonl): while it is
   set, every as-if BUY is refused at the one door (engine.issue), R6 and the weekly review included. Only
   `python -m qb2.tools.clear_pause --hold-cash --words "..."` clears it, with his words recorded verbatim.
4. **The dead-man switch** (agreed Fri 4 Dec 23:31–23:32): one whole weekday 07:00–20:00 UK with no successful
   recorder run (weekends and UK/US market holidays excluded) = an as-if exit to cash at the next CONFIRMED
   close, reason "dead-man: missed <date>"; buy-back by the normal rule (R6) unless HOLD-CASH is set. **Built
   now, disarmed; armed only at switch-on** (`python -m qb2.tools.switch_on`, dry run by default;
   docs/runbooks/SWITCH_ON.md). Switching on re-enables the two QB2 tasks only; v1 stays off.
5. **P24 stands:** no tests or checks run until there is a candidate to test them on. The console windows are
   fixed in code (CREATE_NO_WINDOW on every scheduled launch); the live proof waits for switch-on.

*Enforcer:* tests/plan/test_plan_v3.py (these words); tests/qb2/test_qt37_switch_off.py (the sale at a close,
HOLD-CASH set → R6 cannot fire, cleared → R6 works; the dead-man: missed weekday → exit, weekend, holiday and
disarmed → none; switch_on's dry run changes nothing; every scheduled launch carries the no-window flag).

**P26 — One run a day, no real money without his express words, and the paper pot buys back in (QT-38).**
The operator's words, verbatim (Tue 8 Dec 2026, UK), with what each answered: *"so no leaving the PC on all day,
just a small part of the day"* (one run a day) · *"having a moving stop is something i want"* (the stop stays
exactly as built) · *"if the market moves too much downwards in a small timetrame, like an investor stop catch
that catches peoples stops. we need to avoid and know about this."* (the fast-fall alert) · *"Please make sure
there is no Real money involved at all untill i give express permission"* (the real-money lock) · *"alright give
me the box to paste"* (his yes to QT-38: switch back on, and buy the core paper pot back in). Mon 21 Dec 2026,
22:30 UK: *"Give me the Next Thing."* (the re-issue).
1. **Real money: none until his express words**, enforced by a lock: every door that could reach a real account
   refuses unless data/REAL_MONEY_GO.json holds his words, dated within 24 hours. No code writes that file. The
   practice-host-only checks stay; the lock is an extra layer, never a way round them.
2. **Wording he reads:** "paper money" / "paper trade", never "cash" alone.
3. **One run a day:** 10:20 UK on weekdays, or when the PC is next turned on. The hourly schedule ends: it served
   the retired bot. No 1-minute, 5-minute or hourly recording.
4. **The moving stop is unchanged:** 15% below the highest close, 10% when unsettled, raise-only, judged on the
   close.
5. **The dead-man switch, gentler** (replaces P25.4's one-day rule): 1 missed working day = an alert only; 3 in a
   row = the as-if pot comes out, at the next CONFIRMED close. A working day counts as run if a daily run started
   on that UK day and finished with its advisor step completed; it is judged only once the day is over.
6. **Buy-back.** R6 (a close at least 10% above the lowest close since the exit) stays the ONLY way back after an
   URGENT-EXIT. It does not govern a switch-off or dead-man exit, because those are not market signals: they buy
   back at the next London open after QuantBot is running again, never back-dated. Why it is recorded: under R6 the
   4 Dec switch-off sale (£135.99) could not be bought back until about £148 or higher.
7. **Stage 2 idea, PLAN ONLY, nothing built:** the main stop in the program on closes, plus a wider (about 25%,
   STARTING FIGURE) backstop order held at Trading 212 for a crash while the PC is off. How Trading 212's stop
   orders behave must be confirmed first.

*Enforcer:* tests/plan/test_plan_v3.py (these words); tests/qb2/test_qt38_real_money_lock.py (each door refuses
without the GO; nothing writes the file); tests/qb2/test_qt38_dead_man.py (1 missed day alerts, 3 exit);
tests/qb2/test_qt38_buy_back.py (a switch-off buys back once at the next open; after an urgent exit R6 governs);
tests/qb2/test_qt38_daily_run.py (one entry, no intraday recording).

---

## Carried from V2

Unchanged and inherited, not rebuilt: the data layer (RAW kept separate from
CLEAN, quarantine-never-delete, point-in-time reads); the three-layer firewall
with `trials.jsonl` and Deflated Sharpe; the killswitch; the journal; the
monitors; the installer; **v1 left running untouched as the baseline**; decisions
made once a day with orders batched near the open; the Trading 212 throttle;
yfinance treated as the brake rather than the accelerator; many signals combined
into **one calibrated probability** (*calibrated* = when it says 60%, it is right
about 60% of the time); a machine search that stops on CORRECT or EXHAUSTED;
inverse-ETF hedging as a test only; demo-only execution; the fill recorder
comparing expected price with actual; `qb2` plus its single fresh environment;
and v2's forward clock starting at its first demo order.

## Superseded in V2

| V2 said | V3 says |
|---|---|
| US shares traded by the bot for slower edges | the advisor's territory, not the bot's (P6) |
| D1, "what is the operator's role?" | settled: the advisor only ever suggests (P1) |
| stages S2–S11 | replaced by the stages below |
| one front end with a bot tab | one app with advisor screens **and** bot screens |
| "extend the fingerprint as v2 moves" | the v1 fingerprint stays scoped to v1's nine folders (pinned by a test); qb2 gets its own fingerprint once it is more than a skeleton |
| the bot **holds days** (V3's own first P4) | replaced 2026-09-27: same day, flat overnight (new P4) |
| v1's locked "daily horizon, short horizons rejected as cost-fatal" | **reopened by the operator.** It is not overturned by preference: P17 decides it by test, at 2× costs, with every attempt counted. If the costs win, the bot stays off and we say so |
| "GBP London ETFs only" for the bot | reopened: P17 tests US shares, London (shares and ETFs costed separately) and a mix |

---

## Stages

One box each. S1 is done; S2 onward are provisional and get their detail in their
own box. Every stage carries three lines: an **Exit gate** (how you know it is
finished, and it must have been seen to fail on something broken), an **Enforcer**
(what keeps it finished afterwards), and **Built/Wired/Armed** — built means the
code exists, wired means it is connected to whatever runs it, armed means it is
actually switched on. Built-but-never-armed is the commonest way a system quietly
does nothing.

### S0 — The plans and their gates
PLAN_V2 and this plan, each pinned by a test holding the operator's own words.
- Exit gate: both plan gates green, each having been seen red first; D1–D3 answered.
- Enforcer: `tests/plan/test_plan_v2.py` and `tests/plan/test_plan_v3.py`.
- Built/Wired/Armed: plans written · gates collected by the default test run · red-before-green recorded in the session log.

### S1 — `qb2` skeleton and its single environment — **DONE** (commit `22c67f7`)
Eight importable, empty subpackages; one fresh pinned environment holding the
engine libraries and the GUI toolkit together; the wall extended so v1 and qb2
cannot import each other.
- Exit gate: v1's fingerprint identical before and after; neither side imports the other; existing suites unchanged; new wall rules proven red on a planted violation. **Met.**
- Enforcer: `tools/engine_fingerprint.py` and `tests/wall/test_qb2_separation.py`.
- Built/Wired/Armed: package and pins written · `.venv-qb2` created and its suite runs in it (18 tests) · wall rules collected by the default run (52 tests).

### S2a — The facts, and a read-only doorway — **DONE 2026-09-27**
Read Trading 212's documentation and write down what it actually says
([docs/t212/FACTS.md](../t212/FACTS.md)), then build a demo client that can only
**read** — no method on it can place, amend or cancel anything — with the
per-endpoint throttle those facts describe.
- Exit gate: every fact carries a source URL, the date checked and a VERIFIED / UNVERIFIED / CONTRADICTED verdict; the client refuses any HTTP method except GET, proven by a test that plants one; the live base URL appears nowhere in qb2; the throttle backs off on a rate-limited reply without crashing; no key or auth header can reach a log. **Met.**
- Enforcer: wall tests for the live URL and for key-shaped strings; a fake server that returns 429; the GET-only refusal test.
- Built/Wired/Armed: facts written and client written · wired to the demo base URL only, keys read from `.env` · armed only as far as reading — the live smoke test is off unless keys exist.

### S2b — Costs, fills, the killswitch, and pricing without a quote
The cost model, the fill recorder (expected price against actual), qb2's
killswitch, and the pre-trade price check of P14 — which now needs designing
around a hard limit: **the API cannot price a share we do not already hold**
(FACTS.md row h). `currentPrice` exists only inside a position, so a new buy has
no broker price to check against and must lean on our own data plus a staleness
rule. This stage also gives qb2 its own fingerprint, separate from v1's, now that
it holds more than a skeleton.
- Exit gate: costs are inside the backtest by construction and a test proves a zero-cost path cannot be taken; the killswitch halts a dry run; the pre-trade check has a written, tested answer for the no-quote case; qb2's fingerprint exists and v1's still covers only v1's nine folders.
- Enforcer: a wall test that no order-placing call exists outside the execution doorway; a cost-model test against a hand-computed example; the two fingerprints, checked in every later box.
- Built/Wired/Armed: cost model, recorder and killswitch written · wired into the backtester and a dry-run loop · killswitch armed and fire-drilled.

### S3 — Both universes, and the data behind them — **DONE 2026-10-10** (QT-13b; census taken 2026-10-09)
The bot's list (proposed, then agreed before use) and the advisor's filtered list,
with the no-overlap rule enforced. Ingest for prices plus **dividends, currency
rates and earnings dates**, because P3, P13 and P15 cannot be honest without them.

**The intraday recorder is built FIRST in this stage**, before anything else,
because intraday history is short and does not wait: FACTS.md row n measured it —
minute bars come only 8 days at a time, and 5- and 15-minute bars reach back
about 60 trading days. **Every day we do not record is a day we can never test
on.** It records both markets from the first run. This stage also captures FX
rates, and **measures the quote delay that row o could not** (the markets were
shut when it was attempted).
- Exit gate: both lists agreed; the two lists provably disjoint; at least 95% of the active universe passes the data census; every instrument asserted to be the GBP line where one exists; a chart renders from clean data. **S3 is DONE (QT-13b, 2026-10-10).** The promise this stage made, "measures the quote delay that row o could not", is KEPT: FACTS row o is VERIFIED for both markets (US median 1.25 min, London 16.66 min, each over 5 sessions). QT-13 found the census RED because nothing on the schedule ran the front door (raw to clean); the clean store had stopped on 2 Oct. QT-13b wired it: the recorder's after-hours step (qb2/data/clean_step.py) now runs the front door, the 5-minute and 1-minute censuses and the minute labels once per finished trading day, writes a daily digest, and goes RED when a census is below its gate or the clean store is older than the last finished session. Started through QB2-Recorder (the scheduled path) on 2026-10-09 at 23:04 UK, it cleaned 7,217 files and the 5-minute census on the REAL store read 217 of 221 (98.2%; uk_etf 95.7%, uk_share 97.0%, us_liquid 100%), fresh to 2026-10-09.
- Exit check (QT-13b, 2026-10-10, each item on evidence): bot list agreed GREEN · advisor list agreed (by P6's rule) GREEN · lists disjoint GREEN · census at 95% or more GREEN · sterling line by ISIN GREEN · chart from clean data GREEN · quote delay measured (row o) GREEN · ingest wired to the scheduler GREEN · census armed in the daily digest GREEN
- Enforcer: the front-door ingest checks, the universe test, the census meter.
- Built/Wired/Armed: universe files written · ingest wired to the scheduler with catch-up · census armed in the daily digest.

### S4 — Firewall v2 — **DONE 2026-10-10** (QT-14)
The existing firewall pointed at the new universes, plus **pre-registration** (the
candidate written down before it is tested), the benchmark (D3), and a
**survivorship mark-down**: historic lists quietly omit companies that failed, so
an untouched backtest of "today's shares" flatters itself, and the result is
marked down for it.
- Exit gate: the known-null gate re-proved — a coin-flip strategy is REJECTED and a deliberately exploitable pattern PASSES; an unregistered candidate cannot be scored; the benchmark appears in every report; **costs inside the backtest — the cost model (qb2 S2b) applied to every simulated fill, gross AND net reported, 2× stress available**. (Carried from S2b, which built the cost model before any backtest existed to put it inside.) **AND the bot's universe is AGREED, not merely proposed: the versioned bot file says AGREED and carries the operator's own words granting it, with the date.** (Carried from S3b, which proposed a list of 50 names across three tagged sleeves and deliberately left it unagreed; S3's own gate requires both lists agreed, and a backtest run on a list nobody chose would have to be thrown away.)
- Enforcer: the firewall tests, extended to the new universes, plus the pre-registration check.
- Built/Wired/Armed: pre-registration format written · wired so every scoring path refuses unregistered candidates · trial logging armed on the search path.
- **Built in QT-14 (2026-10-10)** — `qb2/research/`: firewall.py (the one scoring path), preregister.py (register `docs/research/preregistered.json`, committed `21b154b`: P19's 18 trials + 6 drills), holdout.py, fills.py (delay rule (c) + P4), simulate.py (costs.py on every fill; gross, net, 2× = `stress=2`), walk_forward.py, monte_carlo.py, deflation.py, trial_log.py (`data/qb2/trials.jsonl`, drills excluded; backed up with the anchor ledger, staleness checked after hours), bet_groups.py (`docs/research/bet_groups.json` v1), benchmark.py, verdict.py, report.py, known_null.py. Ported from v1's research/ (each header names its source and SHA-256); v1 untouched.
- **Fixed under the STANDING GO, 2026-10-10 (starting figures):** holdout — daily sealed from 2025-10-10 (last 12 months to 2026-10-09), 5-minute sealed from 2026-09-21 (last 15 trading days to 2026-10-09) plus everything after 2026-10-10; D3 = VWRP; survivorship mark-down 1.0%/yr held on single shares, 0 on ETFs (published averages, not measured on these names); INSUFFICIENT under 30 out-of-sample trades or 30 bars; stake GBP 300 per order; walk-forward 252/63 daily bars, 10/5 sessions on 5-minute; coin-flip null 200 runs.
- **Known-null gate, two halves, each seen RED on broken code first (real clean store, 2026-10-10):** Gate 1 (the worthless are rejected: coin-flip 5m and daily, an instant-only pattern) went RED with the delay removed; Gate 2 (a planted trend passes at 1× and 2×, the same trend shrunk below its costs is rejected) went RED with costs switched off. On honest code both GREEN — `docs/research/known_null_2026-10-10.md`.
- Exit check (QT-14, 2026-10-10, each item on evidence): known-null re-proved GREEN · unregistered candidate cannot be scored GREEN · benchmark in every report GREEN · costs inside, gross and net, 2× stress GREEN · bot universe AGREED GREEN · delay rule (c) inside fills GREEN · pre-registration armed on every scoring path GREEN · trial logging armed GREEN
- Reported, not holding S4 open: the T212 London freshness meter (row o2) is armed and counting; reopening London trading on its evidence is a later GO.
- **Delay rule, decided 2026-10-09** (operator: *"GO on S4 delay: (c), measure T212 freshness"*; options in QT-13 §3). (c): the bot acts only on bars it can see complete, each market at its measured delay (row o: US 1.25 min, London 16.66 min). This is P17's own rule, now with numbers. Also in S4, read-only: measure how fresh Trading 212's own `currentPrice` is for anchored London names, so London can be reopened on evidence. Same bar as row o: 20 counted over 3 full sessions. Adds no trials to P19's list.

### S5 — The safety layer, before anything trades — **DONE 2026-10-12** (QT-16)
**Includes the laptop phase.** The flat-on-shutdown rules of P4 are designed here
and built at S10, and they apply from the **first demo trade**, not from the move
to the home PC: shutdown, sleep, lid-close and losing AC power all flatten the
bot, and waking always reconciles against the broker before anything else. The
laptop's own battery is its UPS, which is the one advantage it has over a desktop.

Stops (P10), brakes (P12), pot limits (P2), the age check (P13) and the earnings
check (P15) — built and tested together, ahead of any strategy, so that nothing
later gets to run without them.
- Exit gate: a stop can never be lowered, proven by a test that tries; brakes fire on replays of 2008, 2020 and 2022 and are counted against false alarms on ordinary dips; the age and earnings checks block what they should; every check proven red-on-broken.
- Enforcer: the stop ledger, the brake check, the pot-limit check, each with its own planted-violation fixture.
- Built/Wired/Armed: checks written · wired ahead of every order and suggestion path · armed with the figures S5's own tests chose.
- **Built in QT-16 (2026-10-12)** — `qb2/guard/`: stops.py (P10 stop ledger, append-only, raise-only; crossed bot stop → SELL through the sender, advisor/manual → URGENT-EXIT alert only), brakes.py (P12, saved state, missing = no buys; the bot's 15% pause clears only with his words via `qb2/tools/clear_pause.py`, which restart its peak), pots.py (P2), age.py (P13; bot past its session = incident + STOP_NEW_TRADES), earnings_window.py (P15; knowable_time only), suggestion.py (`check_suggestion`, the advisor's front door). Sender checks 6–9 on every BUY (brake · pot · earnings · stop plan); sells skip them. Earnings refreshed daily after the daily top-up (`qb2/data/earnings_step.py`, status-page line). Flat-on-shutdown designed: `docs/plan/FLAT_ON_SHUTDOWN.md` (S10 builds; a plan wall test holds S10 open until its tests exist).
- **Starting figures under the STANDING GO of 2026-10-07:** stop k = 3 × Wilder ATR(14) (bot 5m, advisor/manual daily); k = 2 when unsettled (pot's 10% brake on, or VIX close > 30; no VIX figure = unsettled); brake clears back within 5% of peak; bot pot = 30% of the account's value at the check (the reading of "not shrunk"), advisor 70%, anchors and manual holdings in neither; age flag 11 months; bot earnings block = the session before through the session after, unknown date blocks, ETF N/A; advisor warns 5 trading days ahead; earnings coverage RED under 90%. P12's 10% / 15% NOT changed.
- **Replays (docs/research/brake_replay_2026-10.md):** on ^GSPC, ^NDX, ^FTSE, URTH in pounds, 2004 → 2026, the 10% brake fired in all three windows and the 15% in 2008 and 2020 (and 2022 on three paths; ^FTSE's 2022 fall was 13.3%). False alarms counted per path. Stop behaviour described, not tuned: docs/research/stop_description_2026-10.md.
- Exit check (QT-16, 2026-10-12, each item on evidence): a stop can never be lowered — every writing path tried, plus a planted ledger line, GREEN · brakes fire on the 2008/2020/2022 replays (10% in all three, 15% in 2008 and 2020) and false alarms counted per path GREEN · age and earnings checks block what they should GREEN · every check red-on-broken (31 mutants; removing any sender call goes RED) GREEN · written GREEN · wired (sender checks 6–9; check_suggestion with its S9 wall; stop exits via the sender; earnings refresh in the after-hours step) GREEN · armed with these starting figures (no brake state saved = no buys; the sender itself stays disarmed until S10) GREEN

### S6 — The bot's signals, one at a time — **CLOSED 2026-12-04: no survivor, N = 62** (P23, QT-36)
Small patterns, each pre-registered, each through the full firewall alone before
joining anything, plus the moving buys from P11. A recorded failure is a result.
- Exit gate: at least one signal passes both gates and survives 2× costs; every attempt appears in the trial log; failures written up rather than discarded.
- Enforcer: the firewall, plus the trial count feeding Deflated Sharpe.
- Built/Wired/Armed: signals written · wired into the feature builder · armed only after their own firewall pass.
- **QT-17 (2026-10-12): the 1h bench built; batch 1 NOT registered, not run.** Part A: the seal has one door (tests/wall/test_sealed_doors.py; two sealed reads found and logged, SCARS #25); Gate 1 also needs a positive net mean per bar; 1-hour bars testable; known-null on 1h (docs/research/known_null_2026-10-12_QT17_1h.md): both halves GREEN on honest code and Gate 1 seen RED with the delay removed, but Gate 2's red-first did NOT show (costs off, the below-cost drill still failed on the benchmark: P15 leaves 39 of 47 bets in cash). Batch 1 (8 same-day rules × 3 arms = 24) stopped before its register: run exactly as the sender runs it, P15 blocks EVERY share on every unsealed hour, because no earnings date in the store was knowable before 2026-10-02 — the US arm could not trade at all and London/Mix would be the same 9 ETFs. DECISION REQUESTED (STATE). No trial was added to the count (N stays 18). **S6 stays OPEN.**
- **QT-18 (2026-10-16): batch 1 registered (c89f2fd) and run exactly as registered — 24 of 24 FAIL, 0 PASS, so no holdout run (docs/research/S6_batch1_results_2026-10.md).** P15 via the history rule (operator GO 2026-10-16). Every rule loses to costs: the best before costs, S6-08-US, made +9.2% gross and −55.8% after 2× costs; at 2× costs the 24 range from −13.4% to −94.9% against VWRP's +47–51% over the same dates; no trial's net mean per bar was positive, no Deflated Sharpe above 0.000 (N = 42). No survivor, so no CANDIDATE for S7 and nothing wired to trade. Results are slightly optimistic for shares (the history rule always dodges the real date). Trial count N = 42. **S6 stays OPEN** (SCARS #21: we say so plainly).
- **QT-19 (2026-10-16): the bot's stage is PAUSED, not closed, in favour of the advisor, at the operator's word** (*"lets go with option 1."* — option 1 = build the advisor next; the bot's stage stays open and nothing is lost). **S6 stays OPEN.**
- **QT-27 (2026-10-28): S6 batch 2 — the combined model — registered alone (6be96dad) and built (ef4fcd0); the six trials NOT run: the model's known-null was NOT PROVEN, so the STOP rule held (docs/reports/QT-27.md).** The operator's words, verbatim (PLAN_V2, 2026-09-20/21): *"I want to combine them, not just add more features"*; on 2026-09-21 he accepted PLAN_V2 change 3, "One model, not a folder of strategies". Treated as S6 signals in their own right, each model × arm ONE trial: CM-L (ridge) and CM-G (gradient-boosted trees) × US / LON / MIX — 17 features known at bar 1's close forecast the trade's gross return; buy the top 3 bets whose forecast exceeds 2× their own 1× round trip; batch 1's fill, exit and stop. Known-null on LON (docs/research/known_null_2026-10-28_QT27_cm.md): the planted edge PASSED 4/4 and the null and below-cost edges were never PASS (8/8), but the gate words registered that morning were stricter than the firewall's own (a luck p < 0.05 on a LOSING null; a below-cost edge ending +0.73%) and the costs-off red-first did not show (the leak red-first did). Nothing counted: **N = 56**. The cost wall (docs/research/cost_wall_2026-10-28.md, description only): fill→E moves are mostly below 2× costs; VWRL 2014–2025 gained +797% overnight and lost 59% in the daytime. Next: drills re-registered before running, then the six trials as registered. **S6 stays OPEN.**
- **QT-28 (2026-10-28): S6 batch 2 RUN — the six combined-model trials, 0 of 6 PASS (docs/research/S6_batch2_results_2026-10.md; docs/reports/QT-28.md).** Run unattended the evening before the operator's absence, at his word (verbatim in the report). Drills v2 registered first, alone (787d4a27): gates = the firewall's own verdicts (Gate 1 = luck AND a positive net mean; rejected = not PASS), BELOW sized by a written rule (k = 0.9 x the 1x round trip), written after v1's results were seen and said so. Birth certificate PROVEN (docs/research/known_null_2026-10-28_QT28_cm.md): null and below-cost never PASS, planted edge PASS 4/4, both red-firsts seen. Then the six exactly as registered in 6be96dad (trial code = ef4fcd0's): CM-L-US/LON/MIX (ridge) INSUFFICIENT, 10-18 trades in two years; CM-G-US/LON/MIX (gbt) FAIL, -2.82% / -1.99% / -2.15% net at 2x costs against VWRP's +37.58% / +36.82% / +38.49%. Nothing survives: no holdout opened, nothing wired to trade; G3's default (a) holds (the bot stays off) until the operator decides. **N = 62.** **S6 stays OPEN.**
- **QT-29 (2026-10-29): G3 answered, option (c) — P21.** The operator chose "(c) Follow index (Recommended)" from the mentor's question (verbatim in P21 and docs/reports/QT-29.md), recorded as QT-28's option (c). Until a bot strategy survives, the bot's 30% follows the index AS IF: VWRP, timed by ADV-0, its own 15% big-fall stop (10% unsettled), the bot's brake as built, a notional £3,000 (qb2/advisor/bot_pot.py, armed from 2026-10-29). Paper only; the sender stays DISARMED. NOT a trial: **N = 62.** **S6 stays OPEN**, and a future survivor replaces the pot only on his words. Same box: ^VIX's daily row waits for Cboe's settle (16:20 New York); the holdout opens only on "GO on holdout for <trial id>"; `capped --clear-of-schedule`; the US clock change replayed run by run before 1 Nov.
- **QT-30 (2026-11-09): the second price check — P22.** Every closing price that drives a stop now gets a second price: Trading 212's, read after the close, or a free backup (CNBC) when it has none. Within 0.5% = CONFIRMED; the stop rises only on a CONFIRMED close; a hit is never suppressed (flagged instead). VWRL is checked by the backup alone until an anchor exists; no order was placed and no buying step built (branch C3: DECISION REQUESTED). News, step 1: US filings recorded only, no trial. Not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-30.md.
- **QT-31 (2026-11-10): VWRL's anchor — built, not bought (P20 addendum 2026-11-10).** VWRL, the advisor's fund, now sits on its own one-name hash-pinned list (docs/universe/anchor-extras-v1-2026-11.json, read by qb2/execution/anchor_extras.py) beside the agreed 50, whose file, hash and count are unchanged; every fence and cap applies to it; anchors.py still 1,422 lines. No order placed. The dry run shows exactly one BUY (VWRLl_EQ, est £1.07), but the live run would halt at F13: Trading 212 booked CSH2's 27 Oct split as two orders the anchor ledger lacks, so the buy waits for his words (DECISION REQUESTED). Tuesday's 07:00 run processed no session: Yahoo served Monday's London close blank, so no price-check line yet. Not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-31.md.
- **QT-32 (2026-11-11): the daily store never calls a day done while a close is missing (S9 note 2026-11-11); the CSH2 split tool built, not used.** His words: "QT-32, no GO". A market or a stop-driving name (VWRL.L, VWRP.L) behind its last finished session is BEHIND: named in the marker, retried every run, RED in the "Daily store:" line, and fetched_through (the advisor's and bot pot's one door) held before it; the existing catch-up then processes each late session once, in order (proved, not rebuilt); a close that never comes is named a gap, never filled (qb2/data/behind.py). Live from 08:22 UK; the 09:00 run held both pots at Mon 9 Nov while VWRL's and VWRP's Tuesday closes were still blank, and at 10:00 they came and both pots processed Tuesday once (the old code would have waited until Thursday). The first P22 lines: Mon 9 Nov VWRL and VWRP both CONFIRMED, no stop moved. qb2/tools/record_split.py records Trading 212's own split bookings in the anchor ledger only on his GO words; its dry run shows CSH2 0.0008 -> 0.2 and F13 passing; nothing written. No order; not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-32.md.
- **QT-33 (2026-11-13): when London's closes arrive, now logged every run; the advisor's RED names a held-back close; CSH2.L's store split stopped (Yahoo has no split record) (S9 note 2026-11-13).** His words: "Update this for Today (Friday) i ran out of useage. its currently 07:42" (no GO). Every recorder run appends one line to data/clean/arrival.jsonl (present / blank / refused / absent / not fetched, for London, the US, VWRL.L, VWRP.L; qb2/data/arrival.py; people only), back-filled from the logs for Tue 10 to Fri 13 Nov: each weekday London's newest day came blank at ~07:04, was withdrawn by ~08:00, and VWRL's and VWRP's closes were present by the ~10:05 fetch. SMEA.L accepted in writing (marked in the line). The advisor's RED says "held back: <name> <date> not delivered yet; retrying each run" when the top-up held a close back (qb2/advisor/held_back.py). Fri 13 Nov: the PC slept through 07:00 (unattended wake NOT working) and Windows skipped 08:00 while the catch-up ran. No order; not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-33.md (written Fri 13 Nov, committed by QT-34 on Mon 16 Nov: the session ended before its last commit).
- **QT-34 (2026-11-16): QT-33's paperwork committed; five mornings read; a week of London arrival times; CSH2.L's store split stopped again (the broker's record gives the ratio, not the date).** His words: "Give me something for Monday 16th for 6am" (no GO). QT-33's report, STATE and close, left uncommitted on Fri 13, were re-checked against the logs, completed and committed first (3d9af4b). Fri 13 19:00 and 20:00: the cap's memory guard stopped two recorder runs part-way (the PC 98-99% full from other programs; nothing needed lost). Mon 16 07:00: Friday's closes present at the first fetch (07:10), each pot processed Friday once, P22 VWRL and VWRP CONFIRMED 0.00%, no stop moved; the weekly HOLD was issued Fri 13 10:05. After a weeknight VWRL's and VWRP's closes came at ~10:05 every time (Wed-Fri), never by 09:05; PROPOSE: WAITING, not RED, before 10:00 (his words). CSH2.L: Trading 212's bookings give 1:250 but are dated Tue 27 Oct while Yahoo's unit changes Mon 26 Oct, and lifting the quarantine is his; nothing built (DECISION REQUESTED). No code changed; no order; not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-34.md.
- **QT-35 (2026-11-17): the evening "Daily store" false RED fixed; news-trial groundwork (S9 note 2026-11-17).** His words: "Give me something for today" (no GO). daily_step.py judges the line strictly only after a real new-day top-up (did = fresh_day), so short-name retries no longer turn it RED 17:00-20:00; a missing VWRL/VWRP close stays BEHIND, RED and held (tests/qb2/test_qt35_evening_store.py, red first). One stored 8-K acceptance time matched its EDGAR index page (UTC); data/ref/sec_cik.json holds the 98 US share lines with their SEC ids; docs/research/news_trial_prereg_DRAFT.md awaits his GO. No order; not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-35.md.
- **Fixed under the STANDING GO, 2026-10-12 (starting figures):** 1h bars sealed from 2026-07-13 (the last 13 weeks to 2026-10-09) for ever; a 1h fill = the open of the first bar starting at or after the deciding bar's close + the market's delay (two bars later); a bar held only if it ends by the P4 cut-off (1h: sold at the open of US 15:30 / London 16:00; half days by the exchange calendar); 1h walk-forward 63 / 21 sessions; 1h FX = the open of the latest FX hour started by the moment, 3 h tolerance; an intraday benchmark = VWRP's closes at the same bar size; brakes (P12) are a live layer, not applied inside back-tests — maximum drawdown is reported instead.
- **QT-36 (2026-12-04): S6 CLOSED, no survivor (P23).** His words, verbatim (Thu 3 Dec 01:52 UK): *"go with the forward path, auto-sell, remove the bot"*. Every attempt is in the trial log: S6 0/30 (batch 1 24, batch 2 6), with S9's 0/12 and P19's 0/18, **N = 62**. Hunting for chart/price strategies ends; new ideas run forward on paper only (Stage 3), never backtested. S7 and S8 (the bot's model and evolution) are not pursued while P23 stands.

### S7 — The bot's combined model
The surviving signals combined into one calibrated probability, with sizing (D2)
and the inverse-ETF test.
- Exit gate: the combined model beats the best single signal, beats v1, and beats the benchmark out-of-sample at 2× costs; a calibration test shows a "60% sure" call is right about 60% of the time within a stated tolerance.
- Enforcer: the calibration test and the three-way out-of-sample comparison, re-run on every change to the model.
- Built/Wired/Armed: model written · wired to the signal library · armed only when calibration passes.

### S8 — The bot evolves
The challenger mechanism of P5 and the machine search that feeds it.
- Exit gate: the loop stops on CORRECT or EXHAUSTED and demonstrably not on a profitable result — a planted "jackpot" candidate does not stop it early; a challenger cannot be promoted without beating the incumbent on unseen data.
- Enforcer: the loop-termination test with its jackpot fixture, and the challenger gate.
- Built/Wired/Armed: loop and gate written · wired to the firewall and the trial log · armed on a schedule with a spending ceiling.

### S9 — The advisor
The engine that produces hold / exit / new-buy suggestions with plain-word
reasons, and the scorecard of P9.
- Exit gate: every suggestion carries a reason a beginner can read and a stop level; the scorecard reproduces a known week by hand; the weekly and daily jobs both proven red-on-broken.
- Enforcer: the scorecard reconciliation and the two scheduled jobs.
- Built/Wired/Armed: engine and scorecard written · wired to the universes and the journal · armed on the weekly and daily schedules.

*Note, 2026-11-11 — the daily store never calls a day done while a close is missing (QT-32).*
The operator's words, verbatim: 2026-11-10 18:08 *"QT-32, no GO"* (his answer to "type the
CSH2 GO and/or the VWRL GO, or say 'QT-32, no GO' and the box will only fix the blank-price
bug": neither GO is given, so the CSH2 split is not recorded and VWRL is not bought); and
2026-11-10 19:27 *"give me a time and day to paste QT-32, also make sure it doesnt ask anything
during the day and is ready to be pasted at 6:00 am"*. Why: on Tue 10 Nov Yahoo served
Monday's London closes blank, the store rightly refused them, and the daily step still wrote
`fetched_through: 2026-11-09`, so nothing retried until Wednesday and at 08:00 the line read
"fresh to 2026-11-06 · OK" while London was a day behind (QT-31 A2, PROPOSE 1). The rule:

- After any top-up, each market (London, US) is compared with its last finished session on
  its real calendar (a holiday is never missing), and so is each stop-driving name, VWRL.L and
  VWRP.L (^VIX keeps its QT-24/QT-29 rules). One that is behind is **BEHIND**: named in the
  marker by name and session with when it was first seen; retried on every recorder run (the
  behind names only, at most once a run, inside the cap); and the "Daily store:" line is RED
  and names it on every run until it arrives.
- `fetched_through` never lets the advisor or the bot pot treat a session as final for a
  stop-driving name, or a market, whose close for it is missing. When the close arrives, each
  session is processed exactly once, in date order, never skipped, and a stop hit on it is
  never suppressed. A single minor name's blank is named but does not hold back the stop path.
- A close that never arrives stays RED and BEHIND; once the next session has arrived, the line
  says "gap: <name> <date> never delivered". It is never filled from another feed or invented;
  what to do with it is the operator's decision.

This changes no stop formula, no brake, no threshold, and no trial: N stays 62. It decides only
when a stored session counts as final. Work item QT-32 (S9).

*Note, 2026-11-13 — when London's closes arrive; CSH2.L's split in the daily store; SMEA.L; the
advisor's RED wording (QT-33).* The operator's words, verbatim: 2026-11-13 07:42 *"Update this
for Today (Friday) i ran out of useage. its currently 07:42"*, said of QT-32, which had already
run and closed on Wed 11 Nov. No GO is given: the CSH2 ledger split and the VWRL buy stay
DECISION REQUESTED, their words unchanged. The rules:

- **C, measure only.** Every recorder run appends one line to data/clean/arrival.jsonl: for each
  market (London, US) and each stop-driving name (VWRL.L, VWRP.L), the newest finished session
  the daily step wants, and whether its close is in the store, came blank, or did not come in
  this run's fetch, with the time. Tue 10 to Fri 13 Nov are back-filled from the logs, marked
  so. No schedule change: if 07:00 proves too early, that is a PROPOSE for his words.
- **D, the daily store only.** A split is applied to CSH2.L's stored history only from the
  price provider's own split record (ratio and date), never inferred from prices: recorded,
  reversible, its source named, the old rows and the quarantine kept. A jump with no split
  record still quarantines; a wrong ratio is refused. No record: nothing is done and it goes to
  the operator. Read 07:46 UTC: Yahoo's split record for CSH2.L is empty, so D does nothing.
  The anchor ledger is not touched (QT-32 DECISION 1).
- **E.** SMEA.L is accepted in writing as known-quarantined since 24 Nov 2023 (QT-20's unit
  break; a thin ETF no rule has used since QT-21). It stays on the advisor list (the universe
  is unchanged), and the "Daily store:" line keeps naming it, marked accepted.
- **F, words only.** When the top-up ran but held a close back, the advisor's RED says so
  ("held back: <name> <date> not delivered yet; retrying each run"), not "the daily top-up is
  overdue".

None changes a stop formula, a brake, a threshold, universe membership or the trial count: N
stays 62. Work item QT-33 (S9).

- **QT-19 (2026-10-16): S9 begun — advisor signals batch 1 registered (6332880; A-01..A-06, six slow monthly stock-picking rules × one arm, the 171-name list, out of sample 2014-03-31 → 2025-10-09) and built, but NOT run: the known-null gate on this monthly book went RED (docs/research/known_null_2026-10-16_QT19_advisor.md).** Gate 1 GREEN (random picks and an un-catchable jump both rejected) but its red-first did not show; Gate 2 RED: a planted edge of +33,655% after 2× costs (D3 +265%) FAILED on the Deflated Sharpe alone (0.000) — on this fully-invested slot book the coin-flip null's per-bar Sharpe spread (0.071 at 1×, 0.151 at 2×, vs ~0.013 sampling noise) lifts SR0 to 0.16 / 0.34, above any edge. A DEFECT in the bench for this set-up: STOP (box rule). Daily store now from 2010-01-01; bench extended (slots, dividends, D3 before VWRP, daily fingerprints). Trial count stays N = 42. **S9 stays OPEN.**
- **QT-20 (2026-10-16): STOPPED in Part A on a DATA DEFECT (box rule) — nothing built or run, N stays 42 (docs/reports/QT-20.md; docs/research/coin_spread_2026-10-16_QT20.md).** The coin-flip null's wide spread is not cost noise (< 1%): the coin ignores the book's eligibility, and SMEA.L's stored open on 2023-11-27 is ×114.6 its previous close (a unit break); the 102 of 200 coins that held it into that open booked +344% of the pot in one bar — 99.9% of the spread. Random-rank books built by the book's own rules (the box's fix (i), measured as a description) never touch it (SMEA.L fails the 90% coverage test all through 2023): spread 0.005 at 1× and 2×, SR0 ≈ 0.012, far below the planted book. STOP because the census found broken rows a real book can hold (EDV.L's pre-listing filler ending in a fake −41% day). QT-21: front-door quarantine + a unit-break check first, then (i), re-prove both gates both ways, then A-01..A-06. **S9 stays OPEN.**
- **QT-21 (2026-10-17): S9 batch 1 RUN — none of 6 survived; N = 48 (docs/reports/QT-21.md; docs/research/A_batch1_results_2026-10.md).** Data first: the daily front door now quarantines unit breaks (open ≥ 3× or ≤ ⅓ the previous close) and filler (rows before a line's first traded bar), sticky, on every write (qb2/data/cross_bar.py): 6,685 rows, 27 names, reconciled, real moves kept; the coin spread fell to 0.0028 / 0.0039 as projected. Bench: one bar > 25% of the variance = INSUFFICIENT; the advisor's luck bar from random-rank books built by each trial's own rules (rank_null.py; S6/P19 keep the coin, their 42 verdicts unchanged); both gates proved both ways (docs/research/known_null_2026-10-17_QT21_advisor.md). A-01..A-06 exactly as registered, net 2× vs D3 +265.1%: +24.7%, +12.4%, +34.8%, +5.4%, +2.1%, +19.5% — all FAIL (luck p 1.000, DSR 0.26–0.57); no holdout opened. The advisor's default stays "hold the index fund". **S9 stays OPEN.**
- **QT-22 (2026-10-17): S9 batch 2 RUN — batch 1's six with the P10 stop widened to a big-fall stop; none of 6 survived; N = 54 (docs/reports/QT-22.md; docs/research/A_batch2_results_2026-10.md).** Operator GO for batch 2 only: 15% below the highest price since the fill, 10% when VIX > 30 or missing — S5's crash-test figures (QT-16) — on every holding, raise-only; registered alone (196fd49, A2-01..A2-06 + KN-A2 drills) before the code (35a6e51); batch 1's books identical bar for bar; both gates re-proved both ways. Net 2× vs D3 +265.1%: +256.8%, +197.0%, +284.6%, +143.2%, +152.1%, +131.3% — all FAIL the luck test (p 0.74–1.00); A2-03 beat D3 but not luck. Stopped < 1 month 4–16% (was 40–43%). Live advisor stop unchanged (3 × ATR). The advisor's default stays "hold the index fund". **S9 stays OPEN.**
- **QT-23 (2026-10-20): the advisor BUILT and ARMED (arm date 2026-10-20), after QT-23R's resource cap (docs/reports/QT-23.md).** ADV-0 = "hold the index fund" live: VWRL (IE00B3RBWM25, GBP, London), the whole advisor pot; the live ADVISOR stop is now the big-fall stop (15% below the highest close, 10% when unsettled; one copy, guard/stops.fall_level, shared with the books — batches 1 and 2 re-proved byte-identical); crossed = URGENT-EXIT, never a sale; the 10% re-buy; P13 re-justified, no trade. Every suggestion through check_suggestion; P9's scorecard as if followed, reconciled daily to the penny; S-01..S-06 scored from the arm date only; the daily job and Friday's review ride the after-hours step, inside the cap. Exit gate: reasons + stop level GREEN · a known week reproduced by hand GREEN · both jobs red-on-broken GREEN. First review: BUY VWRL (allowed). ADV-0 described (counted, N 54 → 55), 2014–2025 at 2×: +173.3% vs plain VWRL +268.7% — the stop cost 95 points (a DECISION for the operator). No pick survived: **S9 stays OPEN.**
- **QT-36 (2026-12-04): the forward path, stage 1 (P23).** His words: "go with the forward path, auto-sell, remove the bot". P23 and S6 CLOSED registered first (8794c3f), then the S5b safety test pre-registered and run as registered (docs/research/S5b_failsafe_results_2026-12.md): at 2x costs on ^GSPC, ^NDX, ^FTSE in pounds 2004-2026, OPT-B (sell, stay in cash) and OPT-C (the three-layer failsafe) each passed on 0 of 3 paths, so nothing was picked: today's rule stays and no auto-sell was wired (D1 skipped). The bot pot no longer runs (page frozen at Tue 1 Dec); 15 bot modules marked RETIRED, none reachable from a scheduled path (tested). Display only: the weather gauge (Fri 4 Dec CALM) and the 2% stretch line on the advisor's page (qb2/advisor/weather_page.py). No order; not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-36.md.
- **QT-37A (2026-12-04 evening): back-testing ENDS (P24).** His words: "why am i still having backtests run? remove them please". No back-test had run after QT-36 closed at 07:18 (the :50 window was the status push's `git`). Every back-test entry point (the 14 qb2/research `main()`s, firewall.load and firewall.score) now refuses in one line unless data/research/BACKTEST_GO.json holds his words dated within 24 hours; nothing writes that file; the daily forward work never asks for it (tested). S5c, the gauge replay and the news trial DROPPED. No order; not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-37A.md.
- **QT-37 (2026-12-08): the switch-off (P25).** His words (Mon 7 Dec 23:32 UK): "lets take our paper money out." All four scheduled tasks Disabled by his hand (read back, unchanged). The advisor's as-if pot sold at Fri 4 Dec's CONFIRMED close £135.99 = £6,865.35 at 1x, £6,851.61 at 2x, cash at 0%; HOLD-CASH refuses every as-if BUY until clear_pause --hold-cash with his words. Built, not run: switch_on.py + docs/runbooks/SWITCH_ON.md; the dead-man switch (disarmed); no console window from a scheduled launch (qb2/tools/quiet.py). No order; not a trial; N stays 62. **S9 stays OPEN.** docs/reports/QT-37.md.

### S10 — Demo execution, and the moment the clock starts
Batched orders near the open, stops placed at Trading 212 and raised daily, daily
reconciliation against the broker's own record, and a killswitch fire-drill.
- Exit gate: our book and the broker's record agree to a stated tolerance for five consecutive days; every open position has a stop at the broker; expected-versus-actual price recorded for every fill; **the killswitch halts a demo dry run — STOP_NEW_TRADES set mid-run, no new buy leaves the process, and flatten-bot empties the bot's holdings while leaving the advisor's alone**. (Carried from S2b, which had no dry-run loop to halt.)
- Enforcer: the daily reconciliation monitor and the stop ledger, both proven red-on-broken on doctored copies.
- Built/Wired/Armed: client upgraded to place demo orders · wired to the scheduler · armed with throttle, brakes and killswitch live. **The forward clock starts here.**

### S11 — One app
TradeScout rebuilt as the single interface: advisor screens and bot screens
together, plain words, numbers in tooltips, an age on every figure.
- Exit gate: every screen opens offscreen and closes clean; no screen can change a strategy setting; the staleness warning goes red on an old fixture and green on a fresh one.
- Enforcer: the interface smoke tests and the existing read-only wall rules.
- Built/Wired/Armed: screens written · wired to the read path and the suggestion feed · armed as the operator's default way of looking at the system.

### S12 — The forward run, then the rubric
Run both parts forward on the demo account, then judge against the graduation
rubric. No real money at this stage.
- Exit gate: every rubric condition met, including Deflated Sharpe ≥ 0.95 at the then-current trial count, and both parts ahead of the benchmark out-of-sample at 2× costs.
- Enforcer: the monthly health report and the rubric checklist in `docs/MANIFEST.md`.
- Built/Wired/Armed: forward run under way · wired to monitors and verified backups · armed on the demo account only.

### S13 — Move to the always-on home PC
He asked for this at "the very end of development", and P10 makes it a
precondition for real money rather than a convenience: our code holds the stops,
so it can only watch prices while the machine is awake. Every check is re-proved
on the new machine — a system that passed on the laptop has not passed here.

Four additions, because an always-on machine is only as honest as what happens
when it stops being on:

- **Power-off detection.** Windows gives notice of a shutdown or sleep: take it,
  flatten the bot, record the time. A power CUT gives no notice, so the program
  writes a **heartbeat file** as it runs; a gap in that file found at restart
  means it died unwatched, which triggers a reconcile, sells anything still held,
  and writes an incident.
- **A UPS for the PC and the router**, at least **10 minutes** (*starting figure,
  tested first*). Its low-battery signal flattens the bot and shuts down cleanly,
  rather than waiting to be cut off mid-order.
- **Auto-restart.** BIOS set to power on when mains returns, and the program
  starts at boot with **no login and nobody driving the desktop**.
- **An outside watchdog.** A heartbeat to a check service that is not this
  machine; silence means an email. This is the one alert that exists before S15,
  because it is safety rather than convenience — if the machine is dead, nothing
  on the machine can tell you.

- Exit gate: the full suite green on the home PC; scheduled runs fire there; the killswitch drilled there; exactly ONE machine has the scheduled tasks registered, because two writers would corrupt the journal; and **four drills, one each: unplug the mains with the UPS carrying it · let the UPS run flat · kill the program outright · drop the network** — each ending with the bot flat, the incident recorded and the watchdog having noticed.
- Enforcer: the installer's verify command run on the new machine, a single-writer check that fails if tasks exist on two machines, the heartbeat-gap reconcile, and the external watchdog.
- Built/Wired/Armed: installed on the home PC · wired to its scheduler, its backups, the UPS signal and the outside watchdog · armed only after the laptop's tasks are decommissioned.

### S14 — The Stocks ISA, at a size that does not matter
Only after S13. Real money, smallest sensible size, everything else unchanged.
- Exit gate: the rubric still passes on the home PC's own forward record; the first real order is reconciled by hand against the broker's own record; the killswitch is drilled against the live account before the first order, not after; **and FACTS.md row c is settled** — whether stop orders can be placed on a real-money account is currently UNRESOLVED, and going live on an unresolved order-type question is exactly the kind of guess this project does not make. One tiny live test, or a written answer from Trading 212 support.
- Enforcer: the daily reconciliation monitor and the stop ledger, both already proven, now watched against real fills.
- Built/Wired/Armed: live keys held only in `.env` on the home PC · wired with the live base URL enabled for the first time · armed at a size he would not mind losing entirely.

### S15 — Phone alerts
Last, as he asked. If Trading 212's own mobile app can carry the message, that is
preferred over building anything.
- Exit gate: an alert arrives on the phone for a real event and not for noise; nothing in the alert path can place or cancel an order; a silent failure is impossible because the absence of a heartbeat is itself alerted.
- Enforcer: an alert-path test proving it is read-only, plus a heartbeat monitor.
- Built/Wired/Armed: alert path written · wired to the brake, stop and reconciliation events only · armed last, after S12.

---

## Premortem

Each of these has already gone wrong somewhere. The guard goes in first.

| What goes wrong | The guard |
|---|---|
| Both parts hold the same share, and one part's stop sells the other's position | P6's no-overlap rule, enforced by a universe test |
| The bot sells a holding he bought himself | P1's `bot`/`advisor` tags; the bot may only sell its own |
| A bug lowers a stop and quietly widens the loss | P10's stop ledger: a stop may only ever be raised |
| The API turns out not to support the stop orders we need | a daily raise-the-stop job instead, catching up when the laptop wakes, and the protection honestly labelled weaker |
| The brake is too twitchy and sells every ordinary dip | false-alarm counting in S5, on real history, before the figures are fixed |
| A challenger wins by fitting luck | unseen data, a period fixed in advance, and every attempt counted into Deflated Sharpe |
| Survivorship flatters the advisor's backtest | the S4 mark-down, and the forward scorecard treated as the real test |
| He buys something by hand and the system never sees it | the daily broker sync flags any position with no stop as RED |
| An untested number gets believed | the "starting figure, tested first" label, and S5 is where they stop being guesses |
| A resend creates **duplicate orders** — the order endpoints are **not idempotent** in Trading 212's own words (FACTS.md row e) | S10 reads **pending orders** before any resend, and never retries a send blindly |
| A stop goes unwatched while the laptop is asleep, because our code holds it rather than the broker | the stop is checked and acted on when the machine wakes, and that gap is logged; real money waits for the always-on home PC (S13 before S14) |
| We try to price a share we do not hold, and there is no quote to be had (FACTS.md row h) | S2b designs the pre-trade check around it: age, band and size cap (P14), never a pretend broker price |
| The bot is holding something when the PC goes off | P4: flat before close, before shutdown, before sleep — and a wake-reconcile that sells anything found still held, then records an incident |
| The power is cut with no warning | a UPS that carries PC and router, a heartbeat file whose gap is noticed at restart, and an outside watchdog that emails when the machine goes silent (S13) |
| London prices arrive late and the bot acts on a stale one | the delay is measured (row o, at S3) and built into P17's test, so a strategy that only works on prices we never had cannot pass |
| Stamp duty quietly eats a same-day UK share strategy — 0.5% on every buy | costs are per instrument, not per market: UK shares carry duty, UK ETFs and AIM shares do not (rows m1–m3), and P17 costs them separately |
| Intraday history is too thin to test honestly | the recorder starts first (S3), and the trial count feeds Deflated Sharpe so a short sample cannot flatter itself |

---

## DECISION REQUESTED

Three decisions. The recommended default is in brackets; "yes to all three" is a
complete answer.

**D1 — The advisor's risk rule.** A 25% primary holding is 17.5% of the whole
account, and a stop 15% below the entry price would cost about 2.6% of the
account if it were hit — well over the 1% risk-per-trade rule the system
currently obeys. [Recommended: for the advisor, replace the 1% rule with a cap on
*how much the account can lose if the stop is hit* per holding, with the figure
chosen by S5's crash tests rather than picked now.] The bot keeps a stricter
rule; this changes the advisor only.

**D2 — How the bot sizes a position.** [Recommended: size by how much each
instrument normally moves, so a jumpy instrument gets a smaller position, tested
at S7; until that is proven, the 1% rule stays as the ceiling.]

**D3 — The benchmark to be judged against.** [Recommended: a GBP-priced global
all-world tracker available on Trading 212, chosen at S4 by proposal and
agreement.] It has to be something he could genuinely have bought instead, or
beating it means nothing.

*D3 answered 2026-10-10 (QT-14), under the STANDING GO of 2026-10-07:* **Vanguard
FTSE All-World, accumulating sterling line — VWRP** (Trading 212 `VWRPl_EQ`, ISIN
IE00BK5BQT80, GBP), total return in pounds via `qb2/research/total_return.py`.
Verified the way S3 verified every name (resolved on Trading 212's saved
instrument list, pinned by ISIN). Fallback, if that ever fails: VWRL with its
dividends added back; the report says which was used.

---

## Sources

- Every Trading 212 figure and behaviour now lives in
  **[docs/t212/FACTS.md](../t212/FACTS.md)**, one row each, with its source URL,
  the date checked, and a VERIFIED / UNVERIFIED / CONTRADICTED verdict. S2a did
  the first pass on 2026-09-27. Rows still open there include whether one share
  can hold two positions (strong indirect evidence, not stated), the exact
  rate-limit headers beyond `x-ratelimit-reset`, the status code returned when a
  limit is exceeded, fees and stamp duty, and whether inverse products need a
  knowledge check. Nothing above relies on an open row. The API is in beta, so
  every row is re-checked in any box that places an order.
- yfinance is treated as unreliable by design: delayed, occasionally wrong, and
  rate-limited. It is handled with a local cache, exponential back-off and a
  second-source check, not trusted.
- Repo facts cited here — the firewall, the trial log, Deflated Sharpe, the
  graduation rubric, the 1% rule, v1's frozen baseline, the fingerprint's scope —
  come from `STATE.md`, `docs/MANIFEST.md`, `docs/FRAMEWORK.md`, `docs/SCARS.md`
  and `tests/wall/` as they stood at commit `22c67f7` on 2026-09-26.

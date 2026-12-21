"""RETIRED 2026-12-04 (P23): The one place an order could ever be sent from -- and it is DISARMED.

Nothing in this file can reach Trading 212. Two independent reasons:

1. ``ARMED`` is ``False`` and **there is no code path in qb2 that sets it True.**
   Arming is S10's job, deliberately not this box's. A wall test asserts that no
   assignment turning it on exists anywhere in qb2.
2. The function that would do the placing is ``_not_built_yet``, which raises.
   Even if something armed it, there is nothing behind the door.

So why write it at all? Because the REFUSALS are the valuable part, and they are
worth having tested long before anything can trade. The checks run in a fixed
order, cheapest and most certain first, and each one says why in words the
operator can read:

1. not armed;
2. the killswitch is on (buys only -- sells must always be possible);
3. the market for that instrument is shut;
4. there is already a pending bot order, or an unresolved intent, for that ticker;
5. the P20 price cross-check (qb2/execution/xcheck.py) blocks it, or never ran --
   buys only. Wired in QT-14 so that arming at S10 is a switch, not new code.

QT-16 (S5), BUYS only, after those five -- each fails closed, each refusal recorded:

6. the bot pot's brake (qb2/guard/brakes.py) is on, or was never measured;
7. the bot's pot limit (qb2/guard/pots.py): 30% of the account at the check;
8. the earnings window (qb2/guard/earnings_window.py), or the check never ran;
9. no stop plan came with the order (qb2/guard/stops.py): no stop, no position.

SELLS skip all four: getting out is never blocked. A crossed BOT stop becomes a
SELL here through :func:`sell_crossed`; an advisor or manual crossing never does.

That last one exists because the order endpoints are **not idempotent**
(docs/t212/FACTS.md row e): sending again because we are unsure is how one
intended trade becomes two real ones.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from qb2.execution import safety, xcheck
from qb2.execution.fill_recorder import FillRecorder
from qb2.guard import brakes, earnings_window, pots, stops
from qb2.tools import real_money_go

# DISARMED. Nothing in qb2 may set this True; arming is S10, under its own box.
ARMED = False

BUY = "BUY"
SELL = "SELL"


class NotArmed(RuntimeError):
    """The sender is disarmed. This is the expected state until S10."""


@dataclass(frozen=True, slots=True)
class OrderRequest:
    """A market order -- the only kind the bot ever sends.

    Market orders only, because our stops are ours to run (FACTS.md rows d1/d2)
    and the bot is same-day (PLAN_V3 P4): there is never a resting order to
    manage, so there is never a reason for a type we cannot amend.
    """

    ticker: str
    side: str
    quantity: float
    market: str
    expected_price: float
    quote_age_seconds: float
    extended_hours: bool = False
    consideration_gbp: float | None = None    # what a buy spends, in pounds (check 7)


def _not_built_yet(request: OrderRequest) -> str:
    """The door with nothing behind it. Replaced in S10, not here."""
    raise NotImplementedError(
        "placing orders is S10's work; S2b builds only the refusals")


def send(request: OrderRequest, *,
         market_is_open: bool,
         pending_bot_tickers: Sequence[str] = (),
         recorder: FillRecorder | None = None,
         price_check: xcheck.Rating | None = None,
         root: Path | None = None,
         place: Callable[[OrderRequest], str] = _not_built_yet,
         brake: brakes.State | None = None,
         pot: pots.View | None = None,
         earnings: earnings_window.Verdict | None = None,
         stop_plan: stops.StopPlan | None = None) -> str:
    """Refuse for the right reason, or hand over to ``place``.

    Every refusal is recorded against its intent, so a blocked trade can never be
    mistaken later for a trade that vanished.
    """
    if request.side not in (BUY, SELL):
        raise ValueError(f"side must be {BUY} or {SELL}, not {request.side!r}")
    if request.quantity <= 0:
        raise ValueError("quantity must be positive; a sell is still a positive "
                         "quantity with side=SELL")

    intent_id = f"{request.ticker}-{request.side}-{request.quote_age_seconds:.0f}"

    def refuse(reason: str) -> None:
        if recorder is not None:
            recorder.record_refusal(intent_id=intent_id, ticker=request.ticker,
                                    side=request.side, reason=reason)

    # 1. Disarmed. First, because it is the reason that always applies today.
    if not ARMED:
        refuse("sender is disarmed (S10 arms it)")
        raise NotArmed(
            "the order sender is disarmed: S2b builds the refusals, S10 builds "
            "the sending. Nothing was sent.")
    real_money_go.require("the order sender's arming path")              # P26: armed is not enough

    # 2. The killswitch stops buying, never selling.
    if request.side == BUY:
        try:
            safety.check_buying_allowed(root)
        except safety.Blocked as blocked:
            refuse(str(blocked))
            raise

    # 3. A buy into a shut market would queue and fill unwatched (P4).
    if request.side == BUY and not market_is_open:
        reason = (f"{request.market} is closed -- a queued buy would fill with "
                  f"nothing watching it")
        refuse(reason)
        raise safety.Blocked(reason)

    # 4. Never two orders for one intention (FACTS.md row e).
    if request.ticker in pending_bot_tickers:
        reason = f"a bot order for {request.ticker} is already pending"
        refuse(reason)
        raise safety.Blocked(reason)
    if recorder is not None and recorder.has_open_intent(request.ticker):
        reason = (f"an earlier intent for {request.ticker} has no outcome yet -- "
                  f"reconcile with the broker, never resend")
        refuse(reason)
        raise safety.Blocked(reason)

    # 5. P20: no cross-check, or a blocking one, refuses a buy (sells stay possible).
    if request.side == BUY:
        try:
            xcheck.guard(request.ticker, price_check)
        except safety.Blocked as blocked:
            refuse(str(blocked))
            raise

    # 6-9. S5: brake, pot limit, earnings window, a stop plan -- buys only.
    if request.side == BUY:
        try:
            brakes.check_buy(brake, safety.BOT)
            pots.check(safety.BOT, request.consideration_gbp, pot)
            earnings_window.guard(request.ticker, earnings)
            stops.check_plan(request.ticker, stop_plan, request.expected_price)
        except safety.Blocked as blocked:
            refuse(str(blocked))
            raise

    return place(request)


def sell_crossed(actions: Sequence[stops.Action], holdings: Sequence[safety.Holding], *,
                 market_of: Mapping[str, str], recorder: FillRecorder | None = None,
                 place: Callable[[OrderRequest], str] = _not_built_yet) -> list[str]:
    """P10: a crossed BOT stop becomes a market SELL through :func:`send`.

    Only ``bot`` positions, and only the bot's own quantity: an advisor or manual
    crossing is an URGENT-EXIT alert (stops.py) and never reaches an order (P1).
    Disarmed today, so each intent is refused and recorded -- nothing is sent.
    """
    said = []
    for action in actions:
        if action.kind != stops.SELL or action.pot != safety.BOT or action.price is None:
            continue
        quantity = sum(h.quantity for h in holdings
                       if h.owner == safety.BOT and h.ticker == action.ticker)
        if quantity <= 0:
            said.append(f"{action.ticker}: no bot quantity held -- nothing to sell")
            continue
        request = OrderRequest(action.ticker, SELL, quantity, market_of[action.ticker],
                               action.price, 0.0)
        try:
            said.append(send(request, market_is_open=True, recorder=recorder, place=place))
        except NotArmed as why:
            said.append(f"{action.ticker}: SELL intent refused -- {why}")
    return said

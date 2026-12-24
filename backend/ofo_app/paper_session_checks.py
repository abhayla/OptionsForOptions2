"""ADR-330 (67) (owner 27 Nov): the two paper-order checks that need Zerodha, at the door every user's paper order
passes (``paper_limit.place_checked``).
Freeze quantity and whole lots need no broker (``paper_limit.check_order_size``).

``read`` asks Zerodha BEFORE the strategy row lock (no connection or lock is held over a wait); ``refuse`` judges the
answers inside the door. Nothing here places or prepares an order. THE RULE ABOVE ALL: an exit is never refused by
these checks, except for a price outside a band Zerodha did state.

Answer states:
- session: asked for only here (never as a request dependency), so a repeat of a stored request, a held position and a
  real position's records never touch it. None stored -> one circuit line, and one margin line when the basket opens or
  adds. Unreadable -> a basket that opens or adds is refused (``paper_session_unreadable``); exits pass with the line.
- circuit band: price inside (the edges included) passes; outside -> ``gate_price_outside_circuit``; unknown (absent,
  refused, failed, not in time) with a session connected: an order that opens or adds is refused
  (``paper_circuit_band_unknown``), as Execute blocks an entry or adjustment (paper rehearses real); an exit passes and
  one line says the band was not checked and why. No session: everything passes with that line.
- margin (a basket that opens or adds): of the RESULTING paper position, every paper leg open after the basket, since
  Zerodha does not know the paper legs. Zerodha's funds (``equity.net``) against its basket figure for those legs plus
  the ADR-094 top-up (``margin_gate``). Covered -> passes; short -> ``paper_margin_short``;
  a figure unreadable or a leg the call cannot express -> ``paper_margin_unreadable``; not in time ->
  ``paper_margin_no_answer``. A basket of exits needs no margin (REQ-059) and says nothing.
- time: the three reads run together under one wait of ``ZERODHA_WAIT_S``, less when the request's commit deadline is
  near.
- a position held at the user's broker (ADR-292): its typed fills already happened there; neither check runs.
"""
from __future__ import annotations

import asyncio
import datetime
import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, InvalidOperation
from typing import Any

from ofo.engine.executable_price import round_to_tick
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.orderbook import TYPED_PRICE_TICK
from ofo.engine.product import Product
from ofo.errors import UserFacingError, render
from ofo.errors.explanations import render_explanation
from ofo.errors.gate_slots import LegValue
from ofo.instruments.models import ZERODHA
from ofo.money import PAISE
from ofo.order_checks import circuit_block
from ofo.tracking.orderbook import net_positions

from ofo_app import live_market, paper_store
from ofo_app.errors import Failure
from ofo_app.kite_margin import BasketOrder, KiteMargin, KiteMarginError, verdict_of
from ofo_app.kite_reads import TOKEN_CODE, KiteReadError, KiteReads
from ofo_app.outcome_margin import EXCHANGE_OF_SEGMENT, ORDER_TYPE
from ofo_app.strategy_refused import StrategyRefused

_LOG = logging.getLogger(__name__)
#: the longest a paper order waits for Zerodha, all reads together
ZERODHA_WAIT_S = 3.0
#: the part of the request's commit deadline kept for storing the orders
STORE_RESERVE_S = 4.0
#: the shortest wait a basket that needs margin still gets; an exit near the deadline waits not at all
_LEAST_MARGIN_WAIT_S = 0.5

_NOT_CONNECTED = "paper_circuit_not_connected"
_NO_ANSWER = "paper_circuit_no_answer"
_SESSION_REFUSED = "paper_circuit_session_refused"
_SESSION_UNREADABLE = "paper_circuit_session_unreadable"
_READ_FAILED = "paper_circuit_read_failed"
_NO_BAND = "paper_circuit_no_band"


@dataclass(frozen=True)
class PaperBroker:
    reads: KiteReads
    margin: KiteMargin


#: reads the owner's session when called; None = not connected; raises when the stored session cannot be read
Connect = Callable[[], Awaitable[PaperBroker | None]]
#: reads (the stored rows of the strategy's book, the contracts of the basket and of the book), and leaves no
#: database connection checked out
Position = Callable[[], Awaitable[tuple[Sequence[Any], Mapping[int, Any]]]]


async def _connect() -> PaperBroker | None:
    session = await live_market.owner_session()
    return None if session is None else PaperBroker(session[1], session[2])


def get_paper_broker() -> Connect:
    """The dependency reads nothing: ``read`` calls the answer only for a request that has something to check."""
    return _connect


@dataclass(frozen=True)
class BrokerAnswers:
    """What Zerodha said for one basket. ``bands``: the band of each contract that stated one; ``margin`` = the refusal
    (code, message), None when it allowed or was not asked; ``margin_checked`` (ADR-372: Zerodha worked it out and
    it was covered) / ``margin_not_checked`` / ``circuit_why`` = the reply's lines.
    ``connected``: a session was read, so an unknown band refuses an order that opens or adds."""

    bands: Mapping[int, tuple[Decimal, Decimal] | None] | None = None
    margin: tuple[str, UserFacingError] | None = None
    margin_not_checked: bool = False
    margin_checked: bool = False
    circuit_why: str | None = None  # the explanation id of the circuit line
    connected: bool = False

    @property
    def note(self) -> str | None:
        if self.margin_checked:
            return render_explanation("paper_margin_checked")
        return render_explanation("paper_margin_not_checked") if self.margin_not_checked else None

    @property
    def circuit_note(self) -> str | None:
        return None if self.circuit_why is None else render_explanation(self.circuit_why)

    def stored(self) -> dict[str, Any]:
        """The lines as a repeat of the request key must say them again (the request key's stored result)."""
        out: dict[str, Any] = {"margin_not_checked": True} if self.margin_not_checked else {}
        if self.margin_checked:
            out["margin_checked"] = True
        return out if self.circuit_why is None else out | {"circuit_why": self.circuit_why}


NOT_ASKED = BrokerAnswers()  # a held position (ADR-292): nothing to check


def _symbol(found: Any) -> tuple[str, str] | None:
    """(Zerodha exchange, trading symbol) of a stored contract, or None when it has no Zerodha row."""
    listed = found.stored.listed
    if not any(r.broker == ZERODHA for r in listed.broker_refs):
        return None
    exchange = EXCHANGE_OF_SEGMENT.get(listed.contract.exchange_segment)
    return None if exchange is None else (exchange, listed.ref(ZERODHA).broker_symbol)


async def _within(until: float, *calls: Awaitable[Any]) -> list[asyncio.Task]:
    """The calls run together until ``until`` (loop time). A call not done by then is left to finish on its own (its
    answer is not used): cancelling would not stop the thread, and could break a database read half way."""
    tasks = [asyncio.ensure_future(c) for c in calls]
    await asyncio.wait(tasks, timeout=max(0.0, until - asyncio.get_running_loop().time()))
    for task in tasks:
        task.add_done_callback(lambda t: t.cancelled() or t.exception())
    return tasks


async def _bands(broker: PaperBroker, found: Mapping[int, Any], ids: Sequence[int],
                 until: float) -> tuple[dict[int, tuple[Decimal, Decimal]], str | None]:
    """(the bands Zerodha stated, why the circuit line is shown or None). Never raises: an unknown band is a line."""
    async def fetch() -> tuple[dict, dict]:
        names = {cid: f"{s[0]}:{s[1]}" for cid in ids if (s := _symbol(found[cid])) is not None}
        return names, await asyncio.to_thread(broker.reads.fetch_circuit_bands, list(names.values()))
    (task,) = await _within(until, fetch())
    if not task.done():
        return {}, _NO_ANSWER
    error = task.exception()
    if error is not None:
        _LOG.warning("paper order: price band read failed: %s", type(error).__name__)  # never the text
        refused = isinstance(error, KiteReadError) and error.code == TOKEN_CODE
        return {}, _SESSION_REFUSED if refused else _READ_FAILED
    names, got = task.result()
    bands = {cid: got[names[cid]] for cid in ids if names.get(cid) in got}
    return bands, None if len(bands) == len(ids) else _NO_BAND


def resulting_position(book: Sequence[Any], drafts: Sequence[Any], found: Mapping[int, Any],
                       today: datetime.date) -> list[tuple[int, str, int, Decimal]]:
    """(contract, side, units, price) of every paper leg open after ``drafts`` are stored on ``book`` (the stored
    rows), in the order the store writes them. The price is the engine's average of the leg, rounded up to the tick. A
    contract that expired is left out (nothing of it can be margined)."""
    orders = [*(r.order for r in book), *(paper_store.buys_first(drafts) if book else drafts)]
    legs = []
    for p in net_positions([o.as_paper() for o in orders], {}).positions:
        cid = int(p.instrument_id)
        if not p.net_quantity or found[cid].stored.listed.contract.expiry < today:
            continue
        price = round_to_tick(p.average, TYPED_PRICE_TICK, Action.SELL)  # SELL ceils: up, for either side
        legs.append((cid, "BUY" if p.net_quantity > 0 else "SELL", abs(p.net_quantity), price))
    return sorted(legs, key=lambda leg: leg[1] != "BUY")


def _unreadable(code: str = "paper_margin_unreadable") -> tuple[str, UserFacingError]:
    return code, render(code)


async def _margin(broker: PaperBroker, found: Mapping[int, Any], legs: Sequence[tuple[int, str, int, Decimal]],
                  until: float) -> tuple[str, UserFacingError] | None:
    """The refusal of the margin check of ``legs``, or None when the funds cover them (no open leg needs none)."""
    wanted = []
    try:  # NRML and a LIMIT, as the Execute basket sends it (ADR-080)
        for cid, side, quantity, price in legs:
            exchange, symbol = _symbol(found[cid])  # type: ignore[misc] - None raises: unreadable
            wanted.append(BasketOrder(exchange, symbol, side, Product.NRML.value, ORDER_TYPE, quantity, price))
    except (ValueError, TypeError):
        return _unreadable()
    if not wanted:
        return None
    funds, basket = await _within(until, asyncio.to_thread(broker.margin.fetch_available_funds),
                                  asyncio.to_thread(broker.margin.fetch_basket_margin, wanted))
    if not (funds.done() and basket.done()):
        return _unreadable("paper_margin_no_answer")
    return _verdict(funds, basket)


def _verdict(funds: asyncio.Task, basket: asyncio.Task) -> tuple[str, UserFacingError] | None:
    """The refusal of the two finished reads, or None when the funds cover the legs."""
    errors = [t.exception() for t in (funds, basket) if t.exception() is not None]
    if errors:
        if not all(isinstance(e, KiteMarginError) for e in errors):
            _LOG.warning("paper order: margin read failed: %s", type(errors[0]).__name__)
        return _unreadable()
    available, required = funds.result(), basket.result().required_total
    if verdict_of(available, required).allowed:  # the real path's own comparison
        return None
    try:
        return "paper_margin_short", render(
            "paper_margin_short", available=available.quantize(PAISE, rounding=ROUND_FLOOR),
            required=required.quantize(PAISE, rounding=ROUND_CEILING))
    except (InvalidOperation, ValueError):
        return _unreadable()


async def read(connect: Connect | None, found: Mapping[int, Any], orders: Sequence[Any], *,  # noqa: PLR0913
               position: Position | None = None, today: datetime.date | None = None,
               time_left: float | None = None) -> BrokerAnswers:
    """Zerodha's answers for ``orders`` (``.contract_id``, ``.kind``; a basket that opens or adds also needs the fields
    of ``paper_store.NewOrder``, ``position`` and ``today``). ``found`` resolves the contracts of ``orders``.
    ``position`` is called only when a session is connected and the basket opens or adds.
    ``time_left``: seconds left of the request's commit deadline, None = no deadline."""
    opens = any(o.kind not in paper_store.REDUCING_KINDS for o in orders)
    wait = ZERODHA_WAIT_S
    if time_left is not None:
        wait = max(_LEAST_MARGIN_WAIT_S if opens else 0.0, min(wait, time_left - STORE_RESERVE_S))
    until = asyncio.get_running_loop().time() + wait
    broker = None
    why = _NOT_CONNECTED
    if connect is not None:
        (session,) = await _within(until, connect())
        if not session.done():
            return BrokerAnswers(margin=_unreadable("paper_margin_no_answer") if opens else None,
                                 circuit_why=_NO_ANSWER)
        if session.exception() is not None:  # never the text: a stored token is never in a message
            _LOG.warning("stored broker session unreadable: %s", type(session.exception()).__name__)
            if opens:
                raise StrategyRefused("paper_session_unreadable", Failure.CONFLICT,
                                      message=render("paper_session_unreadable"))
            why = _SESSION_UNREADABLE
        else:
            broker = session.result()
    if broker is None:
        return BrokerAnswers(margin_not_checked=opens and why == _NOT_CONNECTED, circuit_why=why)

    book, known = await position() if opens and position is not None else ((), found)

    checked = False

    async def margin() -> tuple[str, UserFacingError] | None:
        nonlocal checked
        if not opens:
            return None
        try:
            legs = resulting_position(book, orders, known, today)  # type: ignore[arg-type] - a basket that opens
        except ValueError:  # an order the book cannot take: the store refuses it first, with its own reason
            return _unreadable()
        refused = await _margin(broker, known, legs, until)
        checked = bool(legs) and refused is None  # no open leg: Zerodha was not asked
        return refused

    (bands, circuit_why), refused = await asyncio.gather(
        _bands(broker, found, sorted({o.contract_id for o in orders}), until), margin())
    return BrokerAnswers(bands, refused, margin_checked=checked, circuit_why=circuit_why, connected=True)


def refuse(answers: BrokerAnswers, orders: Sequence[Any], found: Mapping[int, Any],
           identity: Callable[[Any], tuple]) -> None:
    """Raises ``StrategyRefused`` (422 always, #855: nothing was stored) for the first order priced outside the band
    Zerodha stated or, on a connected session, the first that opens or adds with no band stated; then for the margin.
    ``orders`` in the order sent; ``identity(found)`` -> (underlying, instrument,
    strike, expiry)."""
    for number, o in enumerate(orders, start=1):
        band = None if answers.bands is None else answers.bands.get(o.contract_id)
        unknown = band is None and answers.connected and o.kind not in paper_store.REDUCING_KINDS
        if not unknown and (band is None or o.price <= 0 or band[0] <= o.price <= band[1]):  # no price: no compare
            continue
        underlying, instrument, strike, expiry = identity(found[o.contract_id])
        leg = LegValue(number, Leg(Action(o.side), Instrument(instrument), strike, expiry, o.quantity, o.price),
                       underlying)
        if band is None:
            raise StrategyRefused("paper_circuit_band_unknown", Failure.UNPROCESSABLE,
                                  message=render("paper_circuit_band_unknown", leg=leg))
        blocked = circuit_block(o.price, band[0], band[1], leg)
        raise StrategyRefused("gate_price_outside_circuit", Failure.UNPROCESSABLE, message=blocked)
    if answers.margin is not None:
        code, message = answers.margin
        raise StrategyRefused(code, Failure.UNPROCESSABLE, message=message)

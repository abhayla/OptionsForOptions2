"""ADR-330 (67) (owner 27 Nov): the two paper-order checks that need Zerodha, at the door every user's paper order
passes (``paper_limit.place_checked``). Freeze quantity and whole lots need no broker (``paper_limit.check_order_size``).

``read`` asks Zerodha BEFORE the strategy row lock (no connection or lock is held over a wait); ``refuse`` judges the
answers inside the door. The checks and their sentences are the real path's own: ``order_checks.circuit_block`` and the
margin gate (``kite_margin.margin_verdict``). Nothing here places or prepares an order.

Answer states:
- session: none stored -> not connected: no margin check, one line in the reply; no circuit check either (the day's
  band is only in Zerodha's quote). Unreadable stored session -> ``gate_broker_unconfirmed`` (as Execute).
- circuit band (connected): price inside (the edges included) passes; outside -> ``gate_price_outside_circuit``; band
  absent, unusable or the read failed -> ``gate_price_band_unknown`` (as Execute, exits too).
- margin (connected, a basket that opens or adds): funds cover it -> passes; short -> ``margin_basket_insufficient``;
  either figure unreadable or a leg Zerodha's call cannot express -> ``gate_margin_unconfirmed``. A basket of exits
  only needs no margin (REQ-059, as Execute) and says nothing.
- a position held at the user's broker (ADR-292): its typed fills already happened there; neither check runs.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.product import Product
from ofo.errors import UserFacingError, render
from ofo.errors.explanations import render_explanation
from ofo.errors.gate_slots import LegValue
from ofo.instruments.models import ZERODHA
from ofo.order_checks import circuit_block

from ofo_app import live_market
from ofo_app.errors import Failure
from ofo_app.kite_margin import BasketOrder, KiteMargin, margin_verdict
from ofo_app.kite_reads import KiteReadError, KiteReads
from ofo_app.outcome_margin import EXCHANGE_OF_SEGMENT
from ofo_app.strategy_refused import StrategyRefused

#: the paper book's reducing kinds that a user can send: a basket of these only needs no margin
_NO_MARGIN_KINDS = frozenset({"exit"})


@dataclass(frozen=True)
class PaperBroker:
    reads: KiteReads
    margin: KiteMargin


async def get_paper_broker() -> PaperBroker | None:
    """The owner's Zerodha session, or None when not connected (the same meaning Execute uses)."""
    try:
        session = await live_market.owner_session()
    except Exception:  # noqa: BLE001 - never the text: a stored token is never in a message
        raise StrategyRefused("gate_broker_unconfirmed", Failure.CONFLICT,
                              message=render("gate_broker_unconfirmed")) from None
    return None if session is None else PaperBroker(session[1], session[2])


@dataclass(frozen=True)
class BrokerAnswers:
    """What Zerodha said for one basket. ``bands`` None = not asked (no circuit check); ``margin`` = the gate's
    refusal message, None when it allowed or was not asked; ``margin_not_checked`` = the reply carries the line."""

    bands: Mapping[int, tuple[Decimal, Decimal] | None] | None = None
    margin: tuple[str, UserFacingError] | None = None
    margin_not_checked: bool = False

    @property
    def note(self) -> str | None:
        return render_explanation("paper_margin_not_checked") if self.margin_not_checked else None


NOT_ASKED = BrokerAnswers()  # a held position (ADR-292): nothing to check


def _symbol(found: Any) -> tuple[str, str] | None:
    """(Zerodha exchange, trading symbol) of a stored contract, or None when it has no Zerodha row."""
    listed = found.stored.listed
    if not any(r.broker == ZERODHA for r in listed.broker_refs):
        return None
    exchange = EXCHANGE_OF_SEGMENT.get(listed.contract.exchange_segment)
    return None if exchange is None else (exchange, listed.ref(ZERODHA).broker_symbol)


async def _bands(broker: PaperBroker, found: Mapping[int, Any],
                 ids: Sequence[int]) -> dict[int, tuple[Decimal, Decimal] | None]:
    names = {cid: f"{s[0]}:{s[1]}" for cid in ids if (s := _symbol(found[cid])) is not None}
    try:
        got = await asyncio.to_thread(broker.reads.fetch_circuit_bands, list(names.values()))
    except KiteReadError:
        got = {}
    return {cid: got.get(names.get(cid, "")) for cid in ids}


async def _margin(broker: PaperBroker, found: Mapping[int, Any],
                  orders: Sequence[Any]) -> tuple[str, UserFacingError] | None:
    unconfirmed = ("gate_margin_unconfirmed", render("gate_margin_unconfirmed"))
    wanted = []
    for o in orders:
        symbol = _symbol(found[o.contract_id])
        if symbol is None:
            return unconfirmed
        try:  # NRML and a LIMIT at the order's price, as the Execute basket sends it (ADR-080)
            wanted.append(BasketOrder(*symbol, o.side, Product.NRML.value, "LIMIT", o.quantity, o.price))
        except (ValueError, TypeError):
            return unconfirmed
    verdict = await asyncio.to_thread(margin_verdict, broker.margin, wanted)
    if verdict.allowed is True:
        return None
    short = verdict.available is not None and verdict.required is not None
    return ("margin_basket_insufficient" if short else "gate_margin_unconfirmed", verdict.message)


async def read(broker: PaperBroker | None, found: Mapping[int, Any], orders: Sequence[Any]) -> BrokerAnswers:
    """Zerodha's answers for ``orders`` (``.contract_id``, ``.side``, ``.quantity``, ``.price``, ``.kind``); ``found``
    resolves their contracts. ``price`` is the price the order will be stored at."""
    opens = any(o.kind not in _NO_MARGIN_KINDS for o in orders)
    if broker is None:
        return BrokerAnswers(margin_not_checked=opens)
    bands = await _bands(broker, found, sorted({o.contract_id for o in orders}))
    return BrokerAnswers(bands, await _margin(broker, found, orders) if opens else None)


def _refused(code: str, message: UserFacingError) -> StrategyRefused:
    """422 always (#855: the paper door's status): these sentences are market-data errors, whose own status is a 5xx,
    which the page reads as "the outcome is unknown". Nothing was stored."""
    return StrategyRefused(code, Failure.UNPROCESSABLE, message=message)


def refuse(answers: BrokerAnswers, orders: Sequence[Any], found: Mapping[int, Any],
           identity: Callable[[Any], tuple]) -> None:
    """Raises ``StrategyRefused`` for the first order outside its band (or with no band), then for the margin.
    ``orders`` in the order sent; ``identity(found)`` -> (underlying, instrument, strike, expiry)."""
    for number, o in enumerate(orders, start=1):
        if answers.bands is None:
            break
        underlying, instrument, strike, expiry = identity(found[o.contract_id])
        leg = LegValue(number, Leg(Action(o.side), Instrument(instrument), strike, expiry, o.quantity, o.price),
                       underlying)
        band = answers.bands.get(o.contract_id)
        if band is None:
            raise _refused("gate_price_band_unknown", render("gate_price_band_unknown", leg=leg))
        blocked = circuit_block(o.price, band[0], band[1], leg)
        if blocked is not None:
            raise _refused("gate_price_outside_circuit", blocked)
    if answers.margin is not None:
        raise _refused(*answers.margin)

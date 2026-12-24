"""A real Zerodha strategy's book as tracking reads it (ADR-275, ADR-276): READ ONLY, and it imports no order module.

REQ-073 AC-6: the background worker, the paper book and the tracking routes reach no order door (pinned by
``tests_app/test_order_closure_all_routes.py`` and ``tests_app/test_paper_order_door.py``). So this module does not
import ``execution_plan_store``, ``order_book_store`` or ``execute_plan``: it reads the stored trades and adopted
holdings with plain SELECTs and checks every value itself (the stores' own checks are not on this path).

- ``real_book``: the owner check, then one row per stored Zerodha trade and per adopted holding, as the paper book's
  ``NewOrder`` rows, so the ONE netter (``net_positions``) answers for paper and real alike. Not this user's strategy
  (or no such strategy, or deleted) -> None; nothing traded -> ().
- ``real_orders`` (pure): a trade is placed at its plan's creation time (a trade row has no time of its own); the
  strategy's first filled ENTRY plan opens, a later ENTRY adds, an EXIT exits; an adopted holding opens at its
  adoption time. Fails closed (``RealBookUnreadable``, tracking answers "not available", never a guessed leg): a
  contract with no live id, a row that is not exact (side, whole positive quantity, Decimal price), or an adopted
  average finer than a paisa (ADR-126 keeps Zerodha's decimals; the netter takes whole paise, #673).
"""
from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from ofo.instruments.models import InstrumentId
from ofo.money import PAISE
from sqlalchemy import text

from ofo_app import catalogue_store, strategy_store
from ofo_app.paper_book import NewOrder

_SIDES = ("BUY", "SELL")
_FILLS = text(
    "SELECT p.plan_number, p.action, p.created_at, o.instrument_id, o.transaction_type, f.quantity, f.price "
    "FROM public.execution_plan_fills f JOIN public.execution_plan_orders o ON o.tag = f.tag "
    "JOIN public.execution_plans p ON p.strategy_id = o.strategy_id AND p.plan_number = o.plan_number "
    "WHERE o.strategy_id = :s ORDER BY p.plan_number, f.tag, f.broker_order_id, f.trade_id")
_HELD = text("SELECT instrument_id, transaction_type, quantity, average_price, reference, adopted_at "
             "FROM public.adopted_holdings WHERE strategy_id = :s ORDER BY id")
#: ``real_books``: the same two reads for many strategies, the owner check (not deleted) inside each query
_OWNED_JOIN = "JOIN public.strategies s ON s.id = {t}.strategy_id AND s.user_ref = :u AND s.deleted_at IS NULL "
_FILLS_MANY = text(
    "SELECT o.strategy_id, p.plan_number, p.action, p.created_at, o.instrument_id, o.transaction_type, f.quantity, "  # noqa: S608 constants only; values are bound
    "f.price FROM public.execution_plan_fills f JOIN public.execution_plan_orders o ON o.tag = f.tag "
    "JOIN public.execution_plans p ON p.strategy_id = o.strategy_id AND p.plan_number = o.plan_number "
    + _OWNED_JOIN.format(t="o") +
    "WHERE o.strategy_id = ANY(CAST(:ids AS BIGINT[])) "
    "ORDER BY p.plan_number, f.tag, f.broker_order_id, f.trade_id")
_HELD_MANY = text(
    "SELECT h.strategy_id, h.instrument_id, h.transaction_type, h.quantity, h.average_price, h.reference, "  # noqa: S608 constants only; values are bound
    "h.adopted_at FROM public.adopted_holdings h " + _OWNED_JOIN.format(t="h") +
    "WHERE h.strategy_id = ANY(CAST(:ids AS BIGINT[])) ORDER BY h.id")


class RealBookUnreadable(ValueError):
    """A real strategy's book cannot become orders exactly (tracking answers "not available", no leg guessed)."""


@dataclass(frozen=True)
class FillRow:
    """One stored Zerodha trade with its plan's number, action and creation time."""

    plan_number: int
    action: str
    placed_at: datetime.datetime
    instrument_id: str
    side: str
    quantity: int
    price: Decimal


@dataclass(frozen=True)
class HeldRow:
    """One adopted holding (ADR-096)."""

    instrument_id: str
    side: str
    quantity: int
    average_price: Decimal
    reference: str
    adopted_at: datetime.datetime | None


def instrument_key(text_id: str) -> InstrumentId:
    """A stored plan / adopted ``instrument_id`` ("NSE_FO:51392") as the exchange identity."""
    segment, token = text_id.split(":")
    return InstrumentId(segment, int(token))


def _exact(side: object, quantity: object, price: object, what: str) -> None:
    if side not in _SIDES or type(quantity) is not int or quantity <= 0 \
            or not isinstance(price, Decimal) or not price.is_finite() or price <= 0:
        raise RealBookUnreadable(f"{what}: a stored row is not exact")


def real_orders(fills: Sequence[FillRow], held: Sequence[HeldRow],
                contract_of: Mapping[str, int]) -> tuple[NewOrder, ...]:
    """The rows as the paper book's orders, oldest first (module docstring)."""
    def contract(instrument_id: str) -> int:
        if instrument_id not in contract_of:
            raise RealBookUnreadable(f"{instrument_id} has no live contract")
        return contract_of[instrument_id]

    entries = [f.plan_number for f in fills if f.action == "ENTRY"]
    first = min(entries) if entries else None
    out: list[NewOrder] = []
    for f in fills:
        _exact(f.side, f.quantity, f.price, f"plan {f.plan_number}")
        kind = "exit" if f.action == "EXIT" else "open" if f.plan_number == first else "add"
        out.append(NewOrder(contract(f.instrument_id), f.side, f.quantity, f.price, kind, f.placed_at))
    for h in held:
        _exact(h.side, h.quantity, h.average_price, f"adopted {h.reference}")
        if h.average_price != h.average_price.quantize(PAISE) or h.adopted_at is None:
            raise RealBookUnreadable(f"adopted {h.reference}: average {h.average_price} or its time is not usable")
        out.append(NewOrder(contract(h.instrument_id), h.side, h.quantity, h.average_price, "open", h.adopted_at))
    return tuple(sorted(out, key=lambda o: o.placed_at))


async def real_book(conn: Any, user_ref: str, strategy_id: int) -> tuple[NewOrder, ...] | None:
    """``real_orders`` over the strategy's stored trades and adopted holdings; None when not this user's strategy."""
    if not await strategy_store.owns(conn, user_ref, strategy_id):
        return None
    fills = [_fill_row(r) for r in (await conn.execute(_FILLS, {"s": strategy_id})).all()]
    held = [_held_row(r) for r in (await conn.execute(_HELD, {"s": strategy_id})).all()]
    ids = {f.instrument_id for f in fills} | {h.instrument_id for h in held}
    live = await catalogue_store.live_contract_ids(conn, [instrument_key(i) for i in ids])
    return real_orders(fills, held, {i: live[instrument_key(i)] for i in ids if instrument_key(i) in live})


def _fill_row(r: Any) -> FillRow:
    return FillRow(int(r.plan_number), r.action, r.created_at, r.instrument_id, r.transaction_type, r.quantity,
                   r.price)


def _held_row(r: Any) -> HeldRow:
    return HeldRow(r.instrument_id, r.transaction_type, r.quantity, r.average_price, r.reference, r.adopted_at)


async def real_books(conn: Any, user_ref: str,
                     strategy_ids: Sequence[int]) -> dict[int, tuple[NewOrder, ...] | ValueError]:
    """``real_book`` for many strategies in THREE statements whatever the count (fills, adopted holdings, live ids).
    A strategy with no stored trade or holding that is ``user_ref``'s is absent. One whose own rows cannot become
    orders answers the error ``real_book`` would raise for it (never its neighbours'). A failed read PROPAGATES."""
    if not strategy_ids:
        return {}
    bound = {"ids": list(strategy_ids), "u": user_ref}
    fills: dict[int, list[FillRow]] = {}
    held: dict[int, list[HeldRow]] = {}
    keys: dict[str, InstrumentId] = {}
    out: dict[int, tuple[NewOrder, ...] | ValueError] = {}
    for query, into, row in ((_FILLS_MANY, fills, _fill_row), (_HELD_MANY, held, _held_row)):
        for r in (await conn.execute(query, bound)).all():
            into.setdefault(int(r.strategy_id), []).append(row(r))
    for sid in fills.keys() | held.keys():
        try:
            for x in (*fills.get(sid, ()), *held.get(sid, ())):
                keys[x.instrument_id] = instrument_key(x.instrument_id)
        except ValueError as exc:  # a stored instrument id that does not parse: this strategy only
            out[sid] = exc
    live = await catalogue_store.live_contract_ids(conn, keys.values())
    contract_of = {i: live[k] for i, k in keys.items() if k in live}
    for sid in (fills.keys() | held.keys()) - out.keys():
        try:
            out[sid] = real_orders(fills.get(sid, ()), held.get(sid, ()), contract_of)
        except ValueError as exc:  # RealBookUnreadable and any other bad value of this strategy's rows
            out[sid] = exc
    return out


__all__ = ["FillRow", "HeldRow", "RealBookUnreadable", "instrument_key", "real_book", "real_books", "real_orders"]

"""ADR-330 (71): on paper, an exit that would leave a sold lot without its bought lot is refused, naming it."""
from __future__ import annotations

import datetime
import json
from http import HTTPStatus

import pytest
from ofo.engine.legs import Instrument
from ofo.errors.templates import render
from ofo.timeutil import IST
from ofo_app.paper_limit import cannot_be_traded
from sqlalchemy import text
from test_held_entry import _held_body, _setup
from test_real_held_condor_1222 import _order, _position, _post_orders, broker  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client


async def _paper(db):  # noqa: F811 - the fixture, passed in
    """A paper condor of one lot a leg."""
    app, stored, *_ = await _setup(db)
    reply = await _send_body(app, stored.id, _held_body(stored, None))
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    return app, stored, stored.saved.contract_ids


async def _send_body(app, sid, body):
    async with _client(app) as c:
        return await c.post(f"/paper/strategies/{sid}/orders", json=body)


def _legs(stored):
    """(sold leg index, the bought leg of the same option type) for the put side of the condor."""
    legs = stored.saved.definition.legs
    sold = next(i for i, x in enumerate(legs) if x.action.value == "SELL")
    bought = next(i for i, x in enumerate(legs) if x.action.value == "BUY" and x.instrument == legs[sold].instrument)
    return sold, bought


async def _send(app, sid, orders):
    return await _send_body(app, sid, {"orders": orders})


async def test_exit_of_a_bought_leg_alone_is_refused_and_names_the_sold_leg(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    _, bought = _legs(stored)
    before = await _post_count(app, stored.id)
    reply = await _send(app, stored.id, [_order(stored, ids, bought, "exit")])
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]
    assert "without a bought option protecting them: NIFTY" in reply.text
    assert await _post_count(app, stored.id) == before


async def _post_count(app, sid):
    async with _client(app) as c:
        return (await c.get(f"/paper/strategies/{sid}")).json()["positions"]


async def test_exit_of_the_sold_leg_first_or_both_together_is_stored(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    sold, bought = _legs(stored)
    await _post_orders(app, stored.id, [_order(stored, ids, sold, "exit"), _order(stored, ids, bought, "exit")])


async def test_a_typed_in_position_records_the_exit_it_is_given(db, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    _, bought = _legs(stored)
    await _post_orders(app, stored.id, [_order(stored, ids, bought, "exit")])


async def test_the_tracking_exit_of_a_bought_leg_alone_is_refused(db, broker):  # noqa: F811
    app, stored, _ids = await _paper(db)
    _, bought = _legs(stored)
    async with _client(app) as c:
        reply = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [bought]})
    assert "without a bought option protecting them" in reply.text, reply.text[:400]


async def test_a_new_sale_in_the_same_order_does_not_hide_a_dropped_wing(db, broker):  # noqa: F811
    """One request: buy back the sold leg, sell another strike, drop the bought leg. The new sale ends up bare."""
    app, stored, ids = await _paper(db)
    sold, bought = _legs(stored)
    wing = (await db.execute(text(
        "SELECT id FROM public.catalogue_contracts c WHERE EXISTS (SELECT 1 FROM public.catalogue_contracts s "
        "WHERE s.id = :sold AND c.name = s.name AND c.expiry = s.expiry AND c.instrument_type = s.instrument_type) "
        "AND c.id <> ALL(:ids) ORDER BY c.strike LIMIT 1"), {"sold": ids[sold], "ids": list(ids)})).scalar_one()
    sale = {**_order(stored, ids, sold, "add"), "contract_id": int(wing)}
    before = await _post_count(app, stored.id)
    reply = await _send(app, stored.id, [_order(stored, ids, sold, "exit"), sale, _order(stored, ids, bought, "exit")])
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]
    assert await _post_count(app, stored.id) == before


def test_the_refusal_names_as_many_sold_contracts_as_one_order_can_leave():
    names = tuple(f"NIFTY 13 Oct {22000 + 50 * i} CE" for i in range(64))
    assert names[-1] in render("paper_exit_leaves_sold_bare", legs=names).what_happened


async def test_reselling_the_wings_own_strike_as_it_is_exited_is_refused(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    _, bought = _legs(stored)
    before = await _post_count(app, stored.id)
    resold = {**_order(stored, ids, bought, "exit"), "kind": "add"}
    reply = await _send(app, stored.id, [_order(stored, ids, bought, "exit"), resold])
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]
    assert await _post_count(app, stored.id) == before


async def test_closing_one_spread_beside_a_sale_that_was_already_bare_is_stored(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    sold, bought = _legs(stored)
    other = (await db.execute(text(
        "SELECT id FROM public.catalogue_contracts c WHERE EXISTS (SELECT 1 FROM public.catalogue_contracts s "
        "WHERE s.id = :sold AND c.name = s.name AND c.expiry = s.expiry AND c.instrument_type = s.instrument_type) "
        "AND c.id <> ALL(:ids) ORDER BY c.strike LIMIT 1"), {"sold": ids[sold], "ids": list(ids)})).scalar_one()
    await _post_orders(app, stored.id, [{**_order(stored, ids, sold, "add"), "contract_id": int(other)}])
    await _post_orders(app, stored.id, [_order(stored, ids, sold, "exit"), _order(stored, ids, bought, "exit")])


@pytest.mark.parametrize("kind", ["held", "sent"])
async def test_an_exit_already_made_is_warned_with_the_leg_and_lots_then_stored(db, broker, kind):  # noqa: F811
    app, stored, ids = await _position(db, kind)
    sold, bought = _legs(stored)
    wing = [_order(stored, ids, bought, "exit")]
    async with _client(app) as c:
        url = f"/paper/strategies/{stored.id}/exit-risk"
        warned = (await c.get(url, params={"orders": json.dumps(wing)})).json()
        safe = (await c.get(url, params={"orders": json.dumps([_order(stored, ids, sold, "exit"), *wing])})).json()
    assert warned["state"] == "yes", warned
    assert "no bought option protecting them: 1, on NIFTY" in warned["warning_text"]
    assert "recorded" not in warned["warning_text"]  # a sent exit can still be refused on price: no promise
    assert ("No fixed maximum" in warned["warning_text"]) is (kind == "held"), warned["warning_text"]
    assert "no bought option protecting" not in (safe.get("warning_text") or "")
    await _post_orders(app, stored.id, wing)  # warned, never refused


@pytest.mark.parametrize("gone", [f"{flag} = TRUE, currently_listed = FALSE" for flag in ("delisted", "retired")])
async def test_a_sold_leg_that_can_no_longer_be_traded_never_blocks_its_wing(db, broker, gone):  # noqa: F811
    """A calendar's near leg past its expiry, waiting for settlement: the user cannot exit it, only the far one."""
    app, stored, ids = await _paper(db)
    sold, bought = _legs(stored)
    await db.execute(text(f"UPDATE public.catalogue_contracts SET {gone} WHERE id = :id"),  # noqa: S608 - two literals
                     {"id": ids[sold]})
    await _post_orders(app, stored.id, [_order(stored, ids, bought, "exit")])


async def test_a_new_bare_sale_of_one_type_does_not_refuse_an_exit_of_the_other(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    sold, bought = _legs(stored)
    other_sold = next(i for i, x in enumerate(stored.saved.definition.legs)
                      if x.action.value == "SELL" and i != sold)
    strike = (await db.execute(text(
        "SELECT id FROM public.catalogue_contracts c WHERE EXISTS (SELECT 1 FROM public.catalogue_contracts s "
        "WHERE s.id = :sold AND c.name = s.name AND c.expiry = s.expiry AND c.instrument_type = s.instrument_type) "
        "AND c.id <> ALL(:ids) ORDER BY c.strike LIMIT 1"),
        {"sold": ids[other_sold], "ids": list(ids)})).scalar_one()
    sale = {**_order(stored, ids, other_sold, "add"), "contract_id": int(strike)}
    await _post_orders(app, stored.id, [sale, _order(stored, ids, sold, "exit"), _order(stored, ids, bought, "exit")])


def test_a_contract_past_its_expiry_cannot_be_traded_even_while_the_catalogue_still_holds_it():
    key = ("NIFTY", Instrument.CE, None, datetime.date(2026, 10, 13))
    assert cannot_be_traded("live", key, datetime.datetime(2026, 10, 14, 10, 0, tzinfo=IST))
    assert not cannot_be_traded("live", key, datetime.datetime(2026, 10, 13, 10, 0, tzinfo=IST))
    assert cannot_be_traded("contract_delisted", key, datetime.datetime(2026, 10, 12, 10, 0, tzinfo=IST))


async def test_two_weeks_in_one_order_cannot_leave_one_more_lot_bare(db, broker):  # noqa: F811
    """Issue 1029: the per-week counts each stay at one lot while the total goes from one to two."""
    app, stored, ids = await _paper(db)
    sold, bought = _legs(stored)
    later = (await db.execute(text(
        "SELECT c.id FROM public.catalogue_contracts c JOIN public.catalogue_contracts s ON s.id = :sold "
        "AND c.name = s.name AND c.instrument_type = s.instrument_type AND c.expiry > s.expiry "
        "AND c.currently_listed ORDER BY c.expiry, abs(c.strike - s.strike) LIMIT 1"),
        {"sold": ids[sold]})).scalar_one()
    await _post_orders(app, stored.id, [_order(stored, ids, sold, "add")])
    before = await _post_count(app, stored.id)
    sale = {**_order(stored, ids, sold, "add"), "contract_id": int(later)}
    reply = await _send(app, stored.id, [_order(stored, ids, sold, "exit"), _order(stored, ids, bought, "exit"), sale])
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]
    assert await _post_count(app, stored.id) == before

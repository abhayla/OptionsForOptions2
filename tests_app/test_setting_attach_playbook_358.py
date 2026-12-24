"""ADR-358, ADR-295 (1), ADR-330 (9), (11): a user who turned it on gets his active playbook of the type, unchanged, as
the plan of a NEW paper trade. Off (the default) saves no plan, as before. Real paper order route, real stores."""
from __future__ import annotations

import itertools
from http import HTTPStatus
from types import SimpleNamespace

import pytest
from ofo_app import auto_plan, playbook_store
from ofo_app import user_preferences_store as store
from test_strategy_store import _client
from test_strategy_tracking import _paper_body, _setup
from test_user_preferences import db  # noqa: F401

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.attach_active_playbook"


async def _place(app, stored) -> None:
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json=_paper_body(stored))
    assert reply.status_code == HTTPStatus.CREATED, reply.text


@pytest.mark.parametrize("mine", [None, "1"])
async def test_off_saves_no_plan(db, mine):  # noqa: F811
    app, stored, *_ = await _setup(db)
    if mine:
        await store.set_preference(db, stored.user_ref, KEY, mine)
    await store.set_preference(db, "someone-else", KEY, "2")  # another user's choice changes nothing here
    await _place(app, stored)
    assert await playbook_store.plan_for(db, stored.user_ref, stored.id) is None


async def test_on_gives_the_new_trade_the_active_playbook_unchanged(db):  # noqa: F811
    app, stored, *_ = await _setup(db)
    system = await playbook_store.active_for(db, stored.user_ref, "ic")
    await store.set_preference(db, stored.user_ref, KEY, "2")
    await _place(app, stored)
    plan = await playbook_store.plan_for(db, stored.user_ref, stored.id)
    assert (plan.playbook_id, plan.strategy_type, plan.body) == (system.id, "ic", system.body)


async def test_a_trade_placed_before_it_was_turned_on_gets_no_plan_from_a_later_order(db):  # noqa: F811
    app, stored, *_ = await _setup(db)
    await _place(app, stored)
    await store.set_preference(db, stored.user_ref, KEY, "2")
    leg = stored.saved.definition.legs[0]
    order = {"contract_id": stored.saved.contract_ids[0], "side": "BUY" if leg.action.value == "SELL" else "SELL",
             "quantity": leg.quantity, "price": "10.00", "kind": "exit"}
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [order]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert await playbook_store.plan_for(db, stored.user_ref, stored.id) is None


async def test_a_failure_to_attach_never_stops_the_order(db, monkeypatch):  # noqa: F811
    app, stored, *_ = await _setup(db)
    await store.set_preference(db, stored.user_ref, KEY, "2")

    async def broken(*_a, **_k):
        raise RuntimeError("database")

    monkeypatch.setattr(playbook_store, "active_for", broken)
    await _place(app, stored)
    assert await playbook_store.plan_for(db, stored.user_ref, stored.id) is None


async def test_a_condor_entered_leg_by_leg_passes_all_four_orders_and_gets_no_plan(db):  # noqa: F811
    app, stored, *_ = await _setup(db)
    await store.set_preference(db, stored.user_ref, KEY, "2")
    async with _client(app) as c:
        for n, order in enumerate(_paper_body(stored)["orders"]):
            order = order if n == 0 else {**order, "kind": "add"}
            reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [order]})
            assert reply.status_code == HTTPStatus.CREATED, (n, reply.text)
    assert await playbook_store.plan_for(db, stored.user_ref, stored.id) is None


@pytest.mark.parametrize("legs", [c for n in (1, 2, 3) for c in itertools.combinations(range(4), n)])
async def test_a_part_of_the_saved_condor_as_first_basket_gets_no_plan(db, legs):  # noqa: F811
    """Two sold legs are a whole strangle and one side a whole credit spread, but not the trade that was built."""
    app, stored, *_ = await _setup(db)
    await store.set_preference(db, stored.user_ref, KEY, "2")
    orders = _paper_body(stored)["orders"]
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [orders[i] for i in legs]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert await playbook_store.plan_for(db, stored.user_ref, stored.id) is None


@pytest.mark.parametrize(("saved", "placed", "whole"), [
    ([("SELL", 65)], [("SELL", 65)], False),  # one leg: the first leg of anything built leg by leg
    ([("SELL", 65), ("SELL", 65)], [("SELL", 65), ("SELL", 65)], True),
    ([("SELL", 65), ("SELL", 65)], [("SELL", 130), ("SELL", 130)], True),  # more lots, same shape
    ([("SELL", 65), ("BUY", 130)], [("SELL", 65), ("BUY", 65)], False),  # half the ratio
    ([("SELL", 65), ("BUY", 65)], [("SELL", 65)], False),
    ([("SELL", 65), ("BUY", 65)], [("SELL", 65), ("SELL", 65)], False),
])
def test_what_counts_as_the_complete_entry(saved, placed, whole):
    legs = [SimpleNamespace(action=SimpleNamespace(value=a), quantity=q) for a, q in saved]
    stored = SimpleNamespace(contract_ids=list(range(len(saved))), definition=SimpleNamespace(legs=legs))
    book = [SimpleNamespace(order=SimpleNamespace(contract_id=i, side=a, quantity=q))
            for i, (a, q) in enumerate(placed)]
    assert auto_plan.is_complete_entry(stored, book) is whole

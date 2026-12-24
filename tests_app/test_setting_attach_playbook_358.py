"""ADR-358, ADR-295 (1), ADR-330 (9), (11): a user who turned it on gets his active playbook of the type, unchanged, as
the plan of a NEW paper trade. Off (the default) saves no plan, as before. Real paper order route, real stores."""
from __future__ import annotations

from http import HTTPStatus

import pytest
from ofo_app import playbook_store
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

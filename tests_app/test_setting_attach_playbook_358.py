"""ADR-358, ADR-295 (1), ADR-330 (9), (11): a user who turned it on gets his active playbook of the type, unchanged, as
the plan of a NEW paper trade. Off (the default) saves no plan, as before. Real paper order route, real stores.
The setting is hidden today ("offered": false, ADR-358 OPEN): the ``offered`` fixture shows it for these tests."""
from __future__ import annotations

import dataclasses
import datetime
import itertools
from http import HTTPStatus
from types import SimpleNamespace

import pytest
from ofo import settings as registry_mod
from ofo_app import auto_plan, paper_limit, playbook_store
from ofo_app import user_preferences_store as store
from ofo_app.routes.outcome import get_answer_clock
from test_strategy_store import _client
from test_strategy_tracking import ANSWERED, _paper_body, _setup
from test_user_preferences import db  # noqa: F401

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.attach_active_playbook"
AS_SHIPPED = registry_mod.registry


@pytest.fixture(autouse=True)
def offered(monkeypatch):
    """The hidden entry, shown as the change that offers it will show it."""
    reg = dict(AS_SHIPPED())
    reg[KEY] = dataclasses.replace(reg[KEY], offered=True)
    monkeypatch.setattr(registry_mod, "registry", lambda: reg)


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


async def test_a_stored_on_does_nothing_while_the_setting_is_hidden(db, monkeypatch):  # noqa: F811
    app, stored, *_ = await _setup(db)
    await store.set_preference(db, stored.user_ref, KEY, "2")
    monkeypatch.setattr(registry_mod, "registry", AS_SHIPPED)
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
            sent = order if n == 0 else {**order, "kind": "add"}
            reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [sent]})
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


def _ticking(app) -> None:
    """Every order request gets a later time than the one before, as in life: one batch per basket (ADR-255)."""
    ticks = itertools.count()

    def at():
        return ANSWERED + datetime.timedelta(seconds=next(ticks))
    app.dependency_overrides[get_answer_clock] = lambda: at


async def _send(c, stored, *orders) -> int:
    reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": list(orders)})
    return reply.status_code


def _legs(stored) -> dict[str, list[dict]]:
    """The condor's orders as "add" orders, by side."""
    out: dict[str, list[dict]] = {"SELL": [], "BUY": []}
    for order in _paper_body(stored)["orders"]:
        out[order["side"]].append({**order, "kind": "add"})
    return out


async def test_a_second_lot_added_leg_by_leg_never_has_its_wings_refused(db):  # noqa: F811
    app, stored, *_ = await _setup(db)
    _ticking(app)
    await store.set_preference(db, stored.user_ref, KEY, "2")
    legs = _legs(stored)
    async with _client(app) as c:
        assert await _send(c, stored, *_paper_body(stored)["orders"]) == HTTPStatus.CREATED  # lot 1: plan, max 2
        assert await playbook_store.plan_for(db, stored.user_ref, stored.id) is not None
        for n, order in enumerate([*legs["SELL"], *legs["BUY"]]):
            assert await _send(c, stored, order) == HTTPStatus.CREATED, n


async def test_at_the_maximum_only_a_bought_leg_that_covers_goes_through(db):  # noqa: F811
    app, stored, *_ = await _setup(db)
    _ticking(app)
    await store.set_preference(db, stored.user_ref, KEY, "2")
    legs = _legs(stored)
    wing, sold = legs["BUY"][0], legs["SELL"][0]
    async with _client(app) as c:
        assert await _send(c, stored, *_paper_body(stored)["orders"]) == HTTPStatus.CREATED
        assert await _send(c, stored, wing) == HTTPStatus.CREATED  # adjustment 1: nothing uncovered
        assert await _send(c, stored, legs["BUY"][1]) == HTTPStatus.CREATED  # adjustment 2: the maximum
        assert await _send(c, stored, wing) == HTTPStatus.UNPROCESSABLE_ENTITY  # nothing uncovered
        assert await _send(c, stored, sold) == HTTPStatus.UNPROCESSABLE_ENTITY  # a sale adds risk
        buy_back = {**sold, "side": "BUY", "price": "10.00", "kind": "exit"}  # the store's only way to buy back
        assert await _send(c, stored, buy_back) == HTTPStatus.CREATED


def _option(kind: str, strike: int, day: int = 29, name: str = "NIFTY"):
    contract = SimpleNamespace(instrument_type=kind, strike=strike, expiry=datetime.date(2026, 10, day), name=name,
                               exchange_segment="NSE_FO" if name == "NIFTY" else "BSE_FO")
    return SimpleNamespace(stored=SimpleNamespace(listed=SimpleNamespace(contract=contract)))


#: contract id -> option: 1 sold 24000 CE, 2 24200 CE, 3 23800 CE, 4 next expiry CE, 5 PE, 6 sold 23000 PE, 7 22800 PE,
#: 8 earlier expiry CE, 9 a SENSEX CE
_FOUND = {1: _option("CE", 24000), 2: _option("CE", 24200), 3: _option("CE", 23800), 4: _option("CE", 24200, 30),
          5: _option("PE", 24200), 6: _option("PE", 23000), 7: _option("PE", 22800), 8: _option("CE", 24200, 22),
          9: _option("CE", 24200, 29, "SENSEX")}


@pytest.mark.parametrize(("held", "orders", "reduces"), [
    ({1: -65}, [(2, "BUY", 65)], True),
    ({1: -65}, [(2, "BUY", 130)], False),  # one lot more than is uncovered
    ({1: -65, 2: 65}, [(2, "BUY", 65)], False),  # already covered
    ({1: -130, 2: 65}, [(2, "BUY", 65)], True),
    ({1: -65}, [(3, "BUY", 65)], True),  # nearer the money than the sold call: the loss is bounded all the same
    ({1: -65}, [(3, "BUY", 130)], False),  # never beyond the uncovered quantity
    ({1: -65}, [(4, "BUY", 65)], True),  # a later expiry
    ({1: -65}, [(8, "BUY", 65)], False),  # an earlier expiry
    ({1: -65}, [(9, "BUY", 65)], False),  # another underlying
    ({1: -65, 4: -65, 2: 65}, [(8, "BUY", 65)], False),
    ({1: -65, 8: -65, 4: 65}, [(3, "BUY", 65)], True),  # the later long moves to the later sale it can cover
    ({1: -65}, [(5, "BUY", 65)], False),  # the other type
    ({6: -65}, [(7, "BUY", 65)], True),
    ({6: -65}, [(5, "BUY", 65)], True),  # a put above the sold put
    ({1: -65}, [(1, "BUY", 65)], True),  # buy back
    ({1: -65, 2: 65}, [(1, "BUY", 65)], True),  # buy back of a covered sale
    ({1: -65, 2: 65}, [(1, "BUY", 130)], False),  # buy back, then 65 that cover nothing
    ({1: -65}, [(2, "SELL", 65)], False),
    ({1: -65}, [(2, "BUY", 65), (1, "SELL", 65)], False),  # a sale in the basket
    ({1: -65}, [(2, "BUY", 65), (2, "BUY", 65)], False),  # the second unit covers nothing
])
def test_which_baskets_only_reduce_risk(held, orders, reduces):
    had = [SimpleNamespace(contract_id=c, side="BUY" if q > 0 else "SELL", quantity=abs(q)) for c, q in held.items()]
    new = [SimpleNamespace(contract_id=c, side=s, quantity=q) for c, s, q in orders]
    assert paper_limit.only_reduces_risk(had, new, _FOUND) is reduces

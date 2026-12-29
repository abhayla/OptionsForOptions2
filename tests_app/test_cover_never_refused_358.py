"""ADR-358 (3b): a bought leg that only lowers risk always goes through the plan's adjustment limit, on any structure.
Real paper order route, real stores, the playbook attached by the user's setting (max 2 adjustments), every order a
second later than the one before."""
from __future__ import annotations

from http import HTTPStatus

import pytest
from ofo.engine.legs import Action
from ofo.strategy import stored_form as sf
from ofo_app import paper_limit, playbook_store, strategy_store
from ofo_app import user_preferences_store as store
from sqlalchemy import text
from test_setting_attach_playbook_358 import KEY, _send, _ticking
from test_strategy_store import _client as _client_of
from test_strategy_tracking import _setup
from test_user_preferences import db  # noqa: F401

pytestmark = pytest.mark.real_preferences

#: second lot of the check, leg by leg: (strike, side, lots) in the order sent; sales first, so each buy covers them
SHAPES = {
    "butterfly": ([(22600, "BUY", 1), (22800, "SELL", 2), (23000, "BUY", 1)],
                  [(22800, "SELL", 2), (23000, "BUY", 1), (22600, "BUY", 1)]),
    "long_call_condor": ([(22600, "BUY", 1), (22800, "SELL", 1), (23000, "SELL", 1), (23200, "BUY", 1)],
                         [(22800, "SELL", 1), (23000, "SELL", 1), (23200, "BUY", 1), (22600, "BUY", 1)]),
    "bull_call_spread": ([(22600, "BUY", 1), (22800, "SELL", 1)],
                         [(22800, "SELL", 1), (22800, "SELL", 1), (22600, "BUY", 2)]),
}
_PRICE = {22600: "150.00", 22800: "82.75", 23000: "35.80", 23200: "12.95"}


async def _trade(db, user_ref, legs):  # noqa: F811
    ids = {}
    for strike in _PRICE:
        ids[strike] = (await db.execute(text(
            "SELECT c.id FROM public.broker_instruments b JOIN public.catalogue_contracts c ON c.id = b.contract_id "
            "WHERE b.broker = 'zerodha' AND b.broker_symbol = :s AND NOT c.retired AND NOT c.delisted"),
            {"s": f"NIFTY26O13{strike}CE"})).scalar_one()
    saved = await strategy_store.build_definition(
        db, "NIFTY", [sf.LegChoice(int(ids[k]), Action(side), 65 * lots) for k, side, lots in legs])
    return await strategy_store.save_draft(db, user_ref, saved), {k: int(v) for k, v in ids.items()}


def _order(ids, leg, kind):
    strike, side, lots = leg
    return {"contract_id": ids[strike], "side": side, "quantity": 65 * lots, "price": _PRICE[strike], "kind": kind}


@pytest.mark.parametrize("shape", list(SHAPES))
async def test_a_second_lot_added_leg_by_leg_is_never_left_with_bare_sold_calls(db, shape):  # noqa: F811
    app, base, *_ = await _setup(db)
    _ticking(app)
    await store.set_preference(db, base.user_ref, KEY, "2")
    first, second = SHAPES[shape]
    stored, ids = await _trade(db, base.user_ref, first)
    async with _client_of(app) as c:
        assert await _send(c, stored, *[_order(ids, leg, "open") for leg in first]) == HTTPStatus.CREATED
        assert await playbook_store.plan_for(db, stored.user_ref, stored.id) is not None
        for n, leg in enumerate(second):
            assert await _send(c, stored, _order(ids, leg, "add")) == HTTPStatus.CREATED, (n, leg)


async def test_a_buy_back_goes_through_when_the_plan_cannot_be_read(db, monkeypatch):  # noqa: F811
    app, base, *_ = await _setup(db)
    _ticking(app)
    await store.set_preference(db, base.user_ref, KEY, "2")
    first = SHAPES["butterfly"][0]
    stored, ids = await _trade(db, base.user_ref, first)

    async def broken(*_a, **_k):
        raise RuntimeError("database")

    async with _client_of(app) as c:
        assert await _send(c, stored, *[_order(ids, leg, "open") for leg in first]) == HTTPStatus.CREATED
        monkeypatch.setattr(paper_limit, "_plan_body", broken)
        buy_back = _order(ids, (22800, "BUY", 1), "exit")
        assert await _send(c, stored, buy_back) == HTTPStatus.CREATED
        # ADR-367: selling a bought wing is an exit, so the unread plan does not refuse it either; the other wing still
        # bounds the sold call, so ADR-330 (71) has nothing bare to refuse
        assert await _send(c, stored, _order(ids, (22600, "SELL", 1), "exit")) == HTTPStatus.CREATED

"""ADR-330 (67) (owner 27 Nov): a paper order gets the freeze-quantity, circuit-limit and lot-size checks always; the
margin check runs when a Zerodha session is connected, and when it is not the order goes through with one line. The
freeze check already stands at the door (test_paper_order_lots_limit.py). The session is faked at the ONE seam the real
path reads it from (``live_market.owner_margin_client`` / ``owner_kite_reads``), with the real Kite clients over a
recorded-shape transport. Real PostgreSQL; every test rolls back."""
from __future__ import annotations

import json
import re
from http import HTTPStatus

import pytest
from ofo_app import live_market
from ofo_app.kite_margin import KiteMargin
from ofo_app.kite_reads import KiteReads
from sqlalchemy import text
from test_strategy_store import _client
from test_strategy_tracking import _open_book, _paper_body, _setup

LOT = 65
UNPROCESSABLE = HTTPStatus.UNPROCESSABLE_ENTITY
NOT_CHECKED = "Margin not checked: Zerodha is not connected."
LEGS = 4
SESSION = {"api_key": "k", "access_token": "t"}  # made up: the transport below never leaves the process


@pytest.fixture
async def db(app_engine):
    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            yield conn
        finally:
            await outer.rollback()


class Zerodha:
    """The three reads: the quote (circuit bands), the funds and the basket margin. ``band=None``: no band stated."""

    def __init__(self, *, band=("0.05", "500"), funds="1000000", required="1000", fail=()) -> None:
        self.band, self.funds, self.required, self.fail = band, funds, required, fail
        self.calls: list[str] = []
        self.baskets: list[list[dict]] = []

    def __call__(self, method, url, headers, body):
        kind = "quote" if "/quote?" in url else "funds" if url.endswith("/user/margins") else "basket"
        self.calls.append(kind)
        if kind in self.fail:
            return 500, "{}"
        if kind == "quote":
            asked = re.findall(r"i=([^&]+)", url)
            data = {} if self.band is None else {
                i: {"lower_circuit_limit": float(self.band[0]), "upper_circuit_limit": float(self.band[1])}
                for i in asked}
        elif kind == "funds":
            data = {"equity": {"net": float(self.funds)}}
        else:
            sent = json.loads(body)
            self.baskets.append(sent)
            data = {"initial": {"total": float(self.required)}, "final": {"total": float(self.required)},
                    "orders": [{"tradingsymbol": o["tradingsymbol"], "exchange": o["exchange"], "total": 1,
                                "option_premium": 10_000_000} for o in sent]}
        return 200, json.dumps({"status": "success", "data": data})


def _connect(monkeypatch, zerodha: Zerodha) -> None:
    async def margin(*_a, **_k):
        return KiteMargin(**SESSION, transport=zerodha)

    async def reads():
        return "k", KiteReads(**SESSION, transport=zerodha)
    monkeypatch.setattr(live_market, "owner_margin_client", margin)
    monkeypatch.setattr(live_market, "owner_kite_reads", reads)


def _order(contract: int, quantity: int = LOT, kind: str = "open", side: str = "BUY", price: str = "10.00") -> dict:
    return {"contract_id": contract, "side": side, "quantity": quantity, "price": price, "kind": kind}


async def _post(app, stored, orders, **extra):
    async with _client(app) as c:
        return await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": orders, **extra})


async def _stored_rows(db, stored) -> int:
    return (await db.execute(text("SELECT count(*) FROM public.paper_orders WHERE strategy_id = :i"),
                             {"i": stored.id})).scalar_one()


# -- lot size ---------------------------------------------------------------------------------------------------------


async def test_lot_size_a_quantity_that_is_not_whole_lots_is_refused(db):
    app, stored, *_ = await _setup(db)
    reply = await _post(app, stored, [_order(stored.saved.contract_ids[0], 100)])
    assert reply.status_code == UNPROCESSABLE, reply.text
    assert "quantity 100 is not a whole number of lots. The NIFTY lot size for this expiry is 65" in reply.text
    assert await _stored_rows(db, stored) == 0


# -- circuit limit ----------------------------------------------------------------------------------------------------


async def test_circuit_a_price_outside_the_band_is_refused_with_the_real_sentence(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    _connect(monkeypatch, Zerodha(band=("1", "50")))
    reply = await _post(app, stored, [_order(stored.saved.contract_ids[0], price="60.00")])
    assert reply.status_code == UNPROCESSABLE, reply.text
    assert "is outside today's price band for this contract" in reply.text
    assert await _stored_rows(db, stored) == 0


async def test_circuit_a_price_on_the_band_passes(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    _connect(monkeypatch, Zerodha(band=("1", "50")))
    reply = await _post(app, stored, [_order(stored.saved.contract_ids[0], price="50.00")])
    assert reply.status_code == HTTPStatus.CREATED, reply.text


@pytest.mark.parametrize("zerodha", [Zerodha(band=None), Zerodha(fail=("quote",))], ids=["absent", "failed"])
async def test_circuit_a_connected_session_with_no_readable_band_refuses_like_real(db, monkeypatch, zerodha):
    app, stored, *_ = await _setup(db)
    _connect(monkeypatch, zerodha)
    reply = await _post(app, stored, [_order(stored.saved.contract_ids[0])])
    assert reply.status_code == UNPROCESSABLE, reply.text
    assert "We could not read today's price band" in reply.text
    assert await _stored_rows(db, stored) == 0


async def test_circuit_an_exit_outside_the_band_is_refused_on_the_tracking_door_too(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    async with _client(app) as c:
        await _open_book(c, stored)
        _connect(monkeypatch, Zerodha(band=("1000", "2000")))
        reply = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [0]})
    assert reply.status_code == UNPROCESSABLE, reply.text
    assert "is outside today's price band" in reply.text
    assert await _stored_rows(db, stored) == LEGS


# -- margin -----------------------------------------------------------------------------------------------------------


async def test_margin_short_of_funds_is_refused_with_the_real_sentence(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    zerodha = Zerodha(funds="100", required="5000")
    _connect(monkeypatch, zerodha)
    reply = await _post(app, stored, _paper_body(stored)["orders"])
    assert reply.status_code == UNPROCESSABLE, reply.text
    assert "of margin, counting the premium at your limit prices" in reply.text
    assert await _stored_rows(db, stored) == 0
    assert [(o["exchange"], o["product"], o["order_type"], o["quantity"]) for o in zerodha.baskets[0]] == [
        ("NFO", "NRML", "LIMIT", LOT)] * LEGS


async def test_margin_enough_funds_places_and_says_nothing(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    _connect(monkeypatch, Zerodha())
    reply = await _post(app, stored, _paper_body(stored)["orders"])
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert reply.json()["margin_note"] is None


@pytest.mark.parametrize("fail", ["funds", "basket"])
async def test_margin_unreadable_on_a_connected_session_refuses_like_real(db, monkeypatch, fail):
    app, stored, *_ = await _setup(db)
    _connect(monkeypatch, Zerodha(fail=(fail,)))
    reply = await _post(app, stored, _paper_body(stored)["orders"])
    assert reply.status_code == UNPROCESSABLE, reply.text
    assert "We could not confirm your available margin with Zerodha." in reply.text
    assert await _stored_rows(db, stored) == 0


async def test_margin_not_connected_places_the_order_with_one_line_and_a_repeat_says_it_again(db):
    app, stored, *_ = await _setup(db)
    body = _paper_body(stored)["orders"]
    key = "6f1f3f4e-6c7a-4d0e-9d55-0d9a4a0b6711"
    first = await _post(app, stored, body, client_request_id=key)
    assert first.status_code == HTTPStatus.CREATED, first.text
    assert first.json()["margin_note"] == NOT_CHECKED
    again = await _post(app, stored, body, client_request_id=key)
    assert again.json()["margin_note"] == NOT_CHECKED
    assert await _stored_rows(db, stored) == LEGS


async def test_margin_an_exit_needs_none_as_a_real_exit_needs_none(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    async with _client(app) as c:
        await _open_book(c, stored)
    leg = stored.saved.definition.legs[0]
    order = _order(stored.saved.contract_ids[0], kind="exit", price="0",
                   side="SELL" if leg.action.value == "BUY" else "BUY")
    unconnected = await _post(app, stored, [order])
    assert unconnected.status_code == HTTPStatus.CREATED, unconnected.text
    assert unconnected.json()["margin_note"] is None
    zerodha = Zerodha(funds="0", required="5000")
    _connect(monkeypatch, zerodha)
    other = stored.saved.definition.legs[1]
    reply = await _post(app, stored, [_order(stored.saved.contract_ids[1], kind="exit", price="0",
                                             side="SELL" if other.action.value == "BUY" else "BUY")])
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert zerodha.calls == ["quote"]


async def test_an_unreadable_stored_session_refuses_like_real(db, monkeypatch):
    app, stored, *_ = await _setup(db)

    async def broken(*_a, **_k):
        raise RuntimeError("store down")
    monkeypatch.setattr(live_market, "owner_margin_client", broken)
    reply = await _post(app, stored, _paper_body(stored)["orders"])
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text
    assert await _stored_rows(db, stored) == 0


# -- a position already held at the user's broker (ADR-292) is not an order ------------------------------------------


async def test_a_held_entry_is_recorded_with_no_circuit_or_margin_check_and_no_line(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    zerodha = Zerodha(band=("1000", "2000"), funds="0", required="5000")
    _connect(monkeypatch, zerodha)
    reply = await _post(app, stored, _paper_body(stored)["orders"], held={"entry_at": "2026-10-07T10:00:00+05:30"})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert reply.json()["margin_note"] is None
    assert zerodha.calls == []

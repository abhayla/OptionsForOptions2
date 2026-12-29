"""ADR-330 (67) (owner 27 Nov): a paper order gets the freeze-quantity, circuit-limit and lot-size checks always; the
margin check runs when a Zerodha session is connected, and when it is not the order goes through with one line. The
freeze check already stands at the door (test_paper_order_lots_limit.py). An exit is never refused by these checks,
except for a price outside a band Zerodha did state: an exit on an unknown band passes with one line. A connected
session and an unknown band refuses an order that opens or adds, as Execute does.
The session is faked at the ONE seam the real path reads
it from (``live_market.owner_margin_client`` / ``owner_kite_reads``), with the real Kite clients over a
recorded-shape transport. Real PostgreSQL; every test rolls back."""
from __future__ import annotations

import json
import re
import time
from http import HTTPStatus

import pytest
from ofo_app import live_market, paper_session_checks
from ofo_app.kite_margin import KiteMargin
from ofo_app.kite_reads import KiteReads
from sqlalchemy import text
from test_strategy_store import _client
from test_strategy_tracking import _open_book, _paper_body, _setup

LOT = 65
UNPROCESSABLE = HTTPStatus.UNPROCESSABLE_ENTITY
NOT_CHECKED = "Margin not checked: Zerodha is not connected."
CHECKED = "Margin worked out by Zerodha with your real holdings, not your paper ones."
NO_CIRCUIT = "Circuit limit not checked: "
NOT_CONNECTED = NO_CIRCUIT + "Zerodha is not connected."
NO_BAND = NO_CIRCUIT + "Zerodha gave no price band for every contract in this order."
READ_FAILED = NO_CIRCUIT + "we could not read the price band from Zerodha."
REFUSED_SESSION = NO_CIRCUIT + "Zerodha did not accept your session."
NO_ANSWER = NO_CIRCUIT + "Zerodha did not answer in time."
UNREADABLE = NO_CIRCUIT + "we could not read your stored Zerodha session."
NO_BAND_REFUSAL = "from Zerodha, so its price cannot be checked."
KEY = "6f1f3f4e-6c7a-4d0e-9d55-0d9a4a0b6711"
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

    def __init__(self, *, band=("0.05", "500"), funds="1000000", required="1000", fail=(),  # noqa: PLR0913
                 status=None, sleep=None) -> None:
        self.band, self.funds, self.required, self.fail = band, funds, required, fail
        self.status, self.sleep = status or {}, sleep or {}  # per kind: an HTTP status, seconds before the answer
        self.calls: list[str] = []
        self.baskets: list[list[dict]] = []

    def __call__(self, method, url, headers, body):
        kind = "quote" if "/quote?" in url else "funds" if url.endswith("/user/margins") else "basket"
        self.calls.append(kind)
        time.sleep(self.sleep.get(kind, 0))
        if kind in self.status:
            return self.status[kind], json.dumps({"status": "error", "error_type": "TokenException", "message": "x"})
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


BAND_UNKNOWN = {
    "absent": ({"band": None}, NO_BAND),
    "500": ({"fail": ("quote",)}, READ_FAILED),
    "403": ({"status": {"quote": 403}}, REFUSED_SESSION),
    "no_answer": ({"sleep": {"quote": 0.6}}, NO_ANSWER),
}


def _reverse(stored, leg: int, quantity: int = LOT, price: str = "0") -> dict:
    action = stored.saved.definition.legs[leg].action.value
    return _order(stored.saved.contract_ids[leg], quantity, kind="exit", price=price,
                  side="SELL" if action == "BUY" else "BUY")


def _more(stored, leg: int, quantity: int = LOT) -> dict:
    return _order(stored.saved.contract_ids[leg], quantity, kind="add", price="10.00",
                  side=stored.saved.definition.legs[leg].action.value)


@pytest.mark.parametrize("state", list(BAND_UNKNOWN))
async def test_circuit_an_unknown_band_refuses_an_add_and_lets_an_exit_pass_with_the_line(db, monkeypatch, state):
    """Paper rehearses real: connected and the band unknown -> an add is refused (as Execute blocks an entry or
    adjustment); an exit passes on both doors and says the band was not checked and why."""
    app, stored, *_ = await _setup(db)
    async with _client(app) as c:
        await _open_book(c, stored)
    zerodha, line = BAND_UNKNOWN[state]
    monkeypatch.setattr(paper_session_checks, "ZERODHA_WAIT_S", 0.3)
    _connect(monkeypatch, Zerodha(**zerodha))
    added = await _post(app, stored, [_more(stored, 0)])
    assert added.status_code == UNPROCESSABLE, added.text
    assert NO_BAND_REFUSAL in added.text
    rolled = await _post(app, stored, [_reverse(stored, 1), _more(stored, 0)])  # a roll opens or adds: refused whole
    assert rolled.status_code == UNPROCESSABLE, rolled.text
    assert NO_BAND_REFUSAL in rolled.text
    assert await _stored_rows(db, stored) == LEGS
    exited = await _post(app, stored, [_reverse(stored, 1)])
    assert exited.status_code == HTTPStatus.CREATED, exited.text
    assert (exited.json()["circuit_note"], exited.json()["margin_note"]) == (line, None)
    async with _client(app) as c:
        tracked = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [2]})
    assert tracked.status_code == HTTPStatus.OK, tracked.text
    assert tracked.json()["circuit_note"] == line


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
    assert CHECKED in reply.text  # ADR-372: the refusal is Zerodha's figure too
    assert await _stored_rows(db, stored) == 0
    assert [(o["exchange"], o["product"], o["order_type"], o["quantity"]) for o in zerodha.baskets[0]] == [
        ("NFO", "NRML", "LIMIT", LOT)] * LEGS


async def test_margin_enough_funds_places_and_says_whose_holdings_were_counted_again_on_a_repeat(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    zerodha = Zerodha()
    _connect(monkeypatch, zerodha)
    body = _paper_body(stored)["orders"]
    first = await _post(app, stored, body, client_request_id=KEY)
    assert first.status_code == HTTPStatus.CREATED, first.text
    assert first.json()["margin_note"] == CHECKED
    calls = list(zerodha.calls)
    again = await _post(app, stored, body, client_request_id=KEY)
    assert again.json()["margin_note"] == CHECKED
    assert zerodha.calls == calls  # the first request's line, not a second check


@pytest.mark.parametrize("fail", ["funds", "basket"])
async def test_margin_unreadable_on_a_connected_session_refuses_like_real(db, monkeypatch, fail):
    app, stored, *_ = await _setup(db)
    _connect(monkeypatch, Zerodha(fail=(fail,)))
    reply = await _post(app, stored, _paper_body(stored)["orders"])
    assert reply.status_code == UNPROCESSABLE, reply.text
    assert "We could not confirm your available margin with Zerodha." in reply.text
    assert CHECKED not in reply.text  # nothing was worked out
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
    assert reply.json()["margin_note"] is None  # connected, but no margin was asked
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


async def test_no_session_passes_with_both_lines_and_a_repeat_says_both_again(db):
    app, stored, *_ = await _setup(db)
    body = _paper_body(stored)["orders"]
    for _ in range(2):
        reply = await _post(app, stored, body, client_request_id=KEY)
        assert reply.status_code == HTTPStatus.CREATED, reply.text
        assert (reply.json()["margin_note"], reply.json()["circuit_note"]) == (NOT_CHECKED, NOT_CONNECTED)
    assert await _stored_rows(db, stored) == LEGS


# -- a lot revision never traps a position -----------------------------------------------------------------------------


@pytest.mark.parametrize("new_lot", [75, 50])
async def test_lot_size_revised_an_exit_of_the_held_quantity_passes_on_both_doors(db, new_lot):
    app, stored, *_ = await _setup(db)
    async with _client(app) as c:
        await _open_book(c, stored)
    await db.execute(text("RESET ROLE"))
    revised = await db.execute(text("UPDATE public.broker_instruments SET lot_size=:l WHERE contract_id = ANY(:ids)"),
                               {"l": new_lot, "ids": list(stored.saved.contract_ids)})
    assert revised.rowcount == LEGS
    added = await _post(app, stored, [_more(stored, 0)])
    assert added.status_code == UNPROCESSABLE, added.text  # an add is still held to whole lots
    exited = await _post(app, stored, [_reverse(stored, 0)])
    assert exited.status_code == HTTPStatus.CREATED, exited.text
    async with _client(app) as c:
        tracked = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [1]})
    assert tracked.status_code == HTTPStatus.OK, tracked.text


# -- an unreadable stored session --------------------------------------------------------------------------------------


def _break_session(monkeypatch) -> None:
    async def broken(*_a, **_k):
        raise RuntimeError("store down")
    monkeypatch.setattr(live_market, "owner_margin_client", broken)


async def test_an_unreadable_session_never_blocks_an_exit_or_a_repeat_of_a_stored_request(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    body = _paper_body(stored)["orders"]
    first = await _post(app, stored, body, client_request_id=KEY)
    assert first.status_code == HTTPStatus.CREATED, first.text
    _break_session(monkeypatch)
    again = await _post(app, stored, body, client_request_id=KEY)
    assert again.status_code == HTTPStatus.CREATED, again.text
    assert again.json()["circuit_note"] == NOT_CONNECTED  # the first request's answer
    exited = await _post(app, stored, [_reverse(stored, 0)])
    assert exited.status_code == HTTPStatus.CREATED, exited.text
    assert exited.json()["circuit_note"] == UNREADABLE
    async with _client(app) as c:
        tracked = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [1]})
    assert tracked.status_code == HTTPStatus.OK, tracked.text


async def test_an_unreadable_session_does_not_touch_a_held_entry(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    _break_session(monkeypatch)
    reply = await _post(app, stored, _paper_body(stored)["orders"], held={"entry_at": "2026-10-07T10:00:00+05:30"})
    assert reply.status_code == HTTPStatus.CREATED, reply.text


# -- margin is of the resulting paper position -------------------------------------------------------------------------


async def test_margin_is_asked_for_the_resulting_paper_position(db, monkeypatch):
    """Zerodha does not know the paper legs: the call carries every leg open after the basket, not the basket."""
    app, stored, *_ = await _setup(db)
    async with _client(app) as c:
        await _open_book(c, stored)
    zerodha = Zerodha()
    _connect(monkeypatch, zerodha)
    reply = await _post(app, stored, [_reverse(stored, 0), _more(stored, 1)])  # a roll: one leg out, one bigger
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    legs = stored.saved.definition.legs
    want = sorted((legs[i].action.value, LOT * (2 if i == 1 else 1)) for i in (1, 2, 3))
    assert sorted((o["transaction_type"], o["quantity"]) for o in zerodha.baskets[0]) == want
    assert all(o["price"] > 0 for o in zerodha.baskets[0])


# -- a slow Zerodha ----------------------------------------------------------------------------------------------------


async def test_the_three_reads_run_together_inside_one_wait(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    monkeypatch.setattr(paper_session_checks, "ZERODHA_WAIT_S", 0.9)
    _connect(monkeypatch, Zerodha(sleep={"quote": 0.5, "funds": 0.5, "basket": 0.5}))
    reply = await _post(app, stored, _paper_body(stored)["orders"])
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert (reply.json()["margin_note"], reply.json()["circuit_note"]) == (CHECKED, None)


@pytest.mark.parametrize("slow", ["funds", "basket"])
async def test_margin_no_answer_in_time_refuses_an_add_and_says_so(db, monkeypatch, slow):
    app, stored, *_ = await _setup(db)
    monkeypatch.setattr(paper_session_checks, "ZERODHA_WAIT_S", 0.3)
    _connect(monkeypatch, Zerodha(sleep={slow: 0.6}))
    reply = await _post(app, stored, _paper_body(stored)["orders"])
    assert reply.status_code == UNPROCESSABLE, reply.text
    assert "it did not answer in time" in reply.text
    assert await _stored_rows(db, stored) == 0


async def test_no_refusal_sentence_on_paper_speaks_of_execution_or_a_zerodha_basket(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    said = []
    said.append(await _post(app, stored, [_order(stored.saved.contract_ids[0], 100)]))
    for zerodha in (Zerodha(funds="100", required="5000"), Zerodha(fail=("funds",))):
        _connect(monkeypatch, zerodha)
        said.append(await _post(app, stored, _paper_body(stored)["orders"]))
    _connect(monkeypatch, Zerodha(band=None))
    said.append(await _post(app, stored, _paper_body(stored)["orders"]))
    _break_session(monkeypatch)
    said.append(await _post(app, stored, _paper_body(stored)["orders"]))
    for reply in said:
        assert reply.status_code >= HTTPStatus.BAD_REQUEST, reply.text
        assert not re.search(r"Execution|Zerodha basket|cannot be sent to Zerodha", reply.text), reply.text


# -- a roll after a lot revision keeps the old quantity (ADR-372: never worse off than without the check) -------------


async def _revised_book(db, new_lot: int):
    """A book opened at 65 units a leg, then the exchange's lot size changes to ``new_lot``."""
    app, stored, *_ = await _setup(db)
    async with _client(app) as c:
        await _open_book(c, stored)
    await db.execute(text("RESET ROLE"))
    await db.execute(text("UPDATE public.broker_instruments SET lot_size=:l WHERE contract_id = ANY(:ids)"),
                     {"l": new_lot, "ids": list(stored.saved.contract_ids)})
    return app, stored


def _roll(stored, leg: int) -> list[dict]:
    """The whole held quantity of ``leg`` closed and opened again, in one basket."""
    return [_reverse(stored, leg), _more(stored, leg)]


@pytest.mark.parametrize("new_lot", [75, 50])
@pytest.mark.parametrize("leg", [0, 1])
async def test_lot_size_revised_a_roll_of_the_held_quantity_passes(db, new_lot, leg):
    app, stored = await _revised_book(db, new_lot)
    before = await _stored_rows(db, stored)
    rolled = await _post(app, stored, _roll(stored, leg))
    assert rolled.status_code == HTTPStatus.CREATED, rolled.text
    assert await _stored_rows(db, stored) == before + 2


async def test_lot_size_revised_one_exit_carries_only_one_opening_order_of_its_quantity(db):
    app, stored = await _revised_book(db, 75)
    before = await _stored_rows(db, stored)
    for basket in ([_reverse(stored, 0), _more(stored, 0), _more(stored, 2)],  # a second odd order: nothing closed
                   [_reverse(stored, 0), _more(stored, 0, 100)],  # not the quantity that was closed
                   [_reverse(stored, 0), _more(stored, 1)]):  # the other side: not where the closed leg moved to
        reply = await _post(app, stored, basket)
        assert reply.status_code == UNPROCESSABLE, (basket, reply.text)
        assert "not a whole number of lots" in reply.text
    assert await _stored_rows(db, stored) == before


# -- a position that already exists at the broker is recordable whatever its quantity ----------------------------------


async def test_a_held_position_that_is_not_whole_lots_is_recorded_and_so_are_its_later_actions(db):
    app, stored, *_ = await _setup(db)
    await db.execute(text("RESET ROLE"))
    await db.execute(text("UPDATE public.broker_instruments SET lot_size=75 WHERE contract_id = ANY(:ids)"),
                     {"ids": list(stored.saved.contract_ids)})
    entry = await _post(app, stored, _paper_body(stored)["orders"], held={"entry_at": "2026-10-07T10:00:00+05:30"})
    assert entry.status_code == HTTPStatus.CREATED, entry.text
    added = await _post(app, stored, [_more(stored, 0, 100) | {"price": "40.00"}])
    assert added.status_code == HTTPStatus.CREATED, added.text
    assert await _stored_rows(db, stored) == LEGS + 1

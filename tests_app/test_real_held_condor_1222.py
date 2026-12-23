# ruff: noqa: F811 - the imported fixtures are used as test arguments
"""A condor the user typed in as "Held at my broker" (tag real) is ADJUSTED and EXITED in the app, and the three money
blockers of the 29 Nov review stay closed, all through the real doors (routes and the monitor), in separate presses, on
BOTH kinds of real position: held (its own book, ADR-292 (4)) and sent (a basket sent from the app, no book).

B1: exit of some legs then of the rest, in two presses, leaves no stop armed. B2: a fired stop disarms what it closed.
B3: an exit of a part of a leg keeps the leg's stop. Spec basis: ADR-330 (73), ADR-292 (4)/(5), ADR-281, ADR-016..019.
Real PostgreSQL on the recorded replay, rolled back. Nothing is ever sent to a broker (asserted on the egress seams).
"""
from __future__ import annotations

import datetime
from decimal import Decimal
from http import HTTPStatus

import httpx
import pytest
from ofo_app import paper_trigger_store as triggers
from ofo_app import real_action_store, strategy_store, tracked_contracts
from sqlalchemy import text
from test_exit_door_real_fd3 import _sent_basket
from test_held_entry import ENTERED, _held_body
from test_paper_monitor import INDEX, Market, _alerts, _monitor
from test_paper_triggers_routes import notified  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client
from test_strategy_tracking import _setup

SENT = "Not sent to Zerodha. Place it in Kite."
LOT = 65
KINDS = ("held", "sent")
_RECORDS = text("SELECT action FROM public.real_action_records WHERE strategy_id = :s ORDER BY id")
_ORDERS = text("SELECT count(*) FROM public.paper_orders WHERE strategy_id = :s")
_STATUS = text("SELECT status FROM public.strategies WHERE id = :s")


class _Calls(list):
    """Every (method, url) that reached an egress seam. ``sends``: the ones that could place or change anything."""

    @property
    def sends(self) -> list[tuple[str, str]]:
        return [(m, u) for m, u in self if m.upper() != "GET"]


@pytest.fixture
def broker(monkeypatch):
    """The stand-in for Zerodha: both allow-list seams every Kite call passes record it, and both real network
    transports of httpx record it and answer "no connection" (nothing leaves). A read (a quote the worker tries) is
    not a send; ``broker.sends`` is every other method."""
    calls = _Calls()

    def seam(method, url, *_args, **_kwargs):
        calls.append((str(method), str(url)))

    def transport(_self, request):
        calls.append((request.method, str(request.url)))
        raise httpx.ConnectError("the test stands in for the network", request=request)

    async def transport_async(self, request):
        transport(self, request)

    monkeypatch.setattr("ofo.broker.kite_http.check_call", seam)
    monkeypatch.setattr("ofo_app.kite_http._check_call", seam)
    monkeypatch.setattr("ofo_app.kite_reads.check_call", seam)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", transport)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", transport_async)
    return calls


async def _post_orders(app, sid: int, orders: list[dict]) -> dict:
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{sid}/orders", json={"orders": orders})
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    return reply.json()


def _order(stored, ids, i: int, kind: str, quantity: int = LOT) -> dict:
    """One order on leg ``i`` of the saved condor: an exit closes the leg, open / add goes with it."""
    side = stored.saved.definition.legs[i].action.value
    if kind == "exit":
        side = "BUY" if side == "SELL" else "SELL"
    return {"contract_id": ids[i], "side": side, "quantity": quantity, "price": "30.00", "kind": kind}


async def _position(db, kind: str):
    """A real condor of one lot a leg: typed in as held (through the order door's ``held`` block) or sent."""
    if kind == "sent":
        app, stored, ids = await _sent_basket(db)
        return app, stored, ids
    app, stored, *_ = await _setup(db)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders",
                             json=_held_body(stored, {"entry_at": ENTERED.isoformat(), "broker": "Zerodha"}))
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    return app, stored, stored.saved.contract_ids


async def _set_stop(app, sid: int, body: dict) -> int:
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{sid}/triggers", json=body)
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    return max(t["id"] for t in reply.json()["triggers"])


async def _leg_stop(app, sid: int, contract_id: int, level: str = "120.00") -> int:
    return await _set_stop(app, sid, {"kind": "leg_stop", "contract_id": contract_id, "direction": "above",
                                      "level": level})


async def _index_stop(app, sid: int) -> int:
    return await _set_stop(app, sid, {"kind": "conditional_exit", "below": "20000.00"})


async def _armed(db, sid: int) -> set[int]:
    return {r.trigger.id for r in await triggers.list_for(db, sid) if r.cancelled_at is None and r.fired_at is None}


async def _actions(db, sid: int) -> list[str]:
    return [r[0] for r in (await db.execute(_RECORDS, {"s": sid})).all()]


async def _watch(db, ids):
    market = Market()
    keys = [c.feed_key for c in await tracked_contracts.resolve(db, list(ids))]
    market.tick(INDEX, "22900.00")
    for key in keys:
        market.tick(key, "40.00")
    monitor = _monitor(db, market)
    await monitor.step()
    return market, keys, monitor


@pytest.mark.parametrize("kind", KINDS)
async def test_b1_two_presses_close_every_leg_and_leave_no_stop_armed(db, notified, broker, kind):
    app, stored, ids = await _position(db, kind)
    leg_a, leg_b = [await _leg_stop(app, stored.id, ids[i], "200.00") for i in (0, 2)]
    index = await _index_stop(app, stored.id)
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit"), _order(stored, ids, 1, "exit")])
    assert await _armed(db, stored.id) == {leg_b, index}, "leg A closed: its stop goes; the index stop stays"
    assert leg_a != leg_b
    await _post_orders(app, stored.id, [_order(stored, ids, 2, "exit"), _order(stored, ids, 3, "exit")])
    assert await _armed(db, stored.id) == set(), "B1: every leg closed in two presses: the index stop goes too"
    market, _keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() + await monitor.step() == 0
    assert "stop_fired" not in await _actions(db, stored.id) and await _alerts(db, stored.id) == []
    assert broker.sends == []


@pytest.mark.parametrize("kind", KINDS)
async def test_b2_a_fired_index_stop_disarms_the_leg_stops_and_nothing_fires_twice(db, notified, broker, kind):
    app, stored, ids = await _position(db, kind)
    leg_a = await _leg_stop(app, stored.id, ids[0])
    await _index_stop(app, stored.id)
    market, keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    assert leg_a not in await _armed(db, stored.id), "B2: the fire closed every leg: no other stop stays armed"
    market.tick(keys[0], "130.00")
    assert await monitor.step() == 0
    assert (await _actions(db, stored.id)).count("stop_fired") == 1 and len(await _alerts(db, stored.id)) == 1
    assert SENT in (await _alerts(db, stored.id))[0][1]
    assert (await strategy_store.kinds_of(db, [stored.id]))[stored.id] == "real"
    assert broker.sends == []


@pytest.mark.parametrize("kind", KINDS)
async def test_b3_an_exit_of_a_part_of_a_leg_keeps_its_stop(db, notified, broker, kind):
    app, stored, ids = await _position(db, kind)
    await _post_orders(app, stored.id, [_order(stored, ids, i, "add") for i in range(4)])  # two lots a leg
    leg_a = await _leg_stop(app, stored.id, ids[0])
    first = await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])  # one lot of two
    assert first["cancelled_stops"] == [] and await _armed(db, stored.id) == {leg_a}, "B3: one lot is still open"
    second = await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    assert [c["contract"] for c in second["cancelled_stops"]] == [ids[0]]
    assert await _armed(db, stored.id) == set()
    assert broker.sends == []


async def test_a_held_exit_after_its_stop_fired_leaves_the_rest_open_and_stoppable(db, notified, broker):
    """A fired stop says the leg should be closed; what the user then records is the truth: he closed one lot of two,
    so one lot is open and can carry a stop again."""
    app, stored, ids = await _position(db, "held")
    await _post_orders(app, stored.id, [_order(stored, ids, i, "add") for i in range(4)])
    await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "130.00")
    assert await monitor.step() == 1
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    again = await _leg_stop(app, stored.id, ids[0], "150.00")
    assert await _armed(db, stored.id) == {again}
    assert broker.sends == []


async def test_journey_held_condor_stops_roll_exit_all_closed_nothing_armed_nothing_sent(db, notified, broker):
    app, stored, ids = await _position(db, "held")  # recorded as held, through the door
    assert (await strategy_store.kinds_of(db, [stored.id]))[stored.id] == "real"
    leg_a = await _leg_stop(app, stored.id, ids[0])
    await _index_stop(app, stored.id)
    # a roll of the sold call: close it and sell it again (one basket of an exit and an add), as a roll posts
    rolled = await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit"), _order(stored, ids, 2, "add")])
    assert rolled["position_kind"] == "real" and rolled["stored_not_sent"] is True
    assert rolled["record"]["text"].endswith(SENT)
    assert [c["contract"] for c in rolled["cancelled_stops"]] == [ids[0]] and leg_a not in await _armed(db, stored.id)
    assert {p["contract_id"]: p["net_quantity"] for p in rolled["positions"]}.get(ids[0], 0) == 0
    assert await _actions(db, stored.id) == ["stop", "stop", "exit", "add"]
    closed = await _post_orders(app, stored.id, [_order(stored, ids, 1, "exit"), _order(stored, ids, 3, "exit"),
                                                 _order(stored, ids, 2, "exit", 2 * LOT)])
    assert closed["stored_not_sent"] is True and closed["record"]["text"].endswith(SENT)
    assert all(p["net_quantity"] == 0 for p in closed["positions"])
    assert (await db.execute(_STATUS, {"s": stored.id})).scalar_one() == "closed"
    assert closed["status_word"] != "Running"
    assert await _armed(db, stored.id) == set()
    assert (await strategy_store.kinds_of(db, [stored.id]))[stored.id] == "real"  # the tag never changed
    assert broker.sends == []


def test_the_broker_stand_in_sees_an_order_send(broker):
    """The assertion ``broker.sends == []`` above can go red: an order post through either seam is seen."""
    with pytest.raises(httpx.ConnectError), httpx.Client() as client:
        client.post("https://api.kite.trade/orders/regular")
    assert broker.sends == [("POST", "https://api.kite.trade/orders/regular")]


async def test_a_stored_record_is_evidence_that_an_unanswered_request_was_stored(db):
    """ADR-016/017 (the 590 block): an attempt whose request left only a record of a real position closes as stored,
    so the strategy is not held for the unknown-outcome window."""
    from ofo_app import order_outcome, real_action_store  # noqa: PLC0415

    _app, stored, ids = await _sent_basket(db)
    first = await order_outcome.open_attempt(db, stored.user_ref, stored.id, "paper")
    await real_action_store.record(
        db, user_ref=stored.user_ref, strategy_id=stored.id, action="exit",
        legs=[real_action_store.Leg(ids[0], "BUY", LOT, Decimal("30"))],
        stored_at=datetime.datetime(2026, 10, 8, 4, 0, tzinfo=datetime.UTC))
    stored_since = order_outcome._STORED_SINCE
    assert (await db.execute(stored_since, {"id": first})).scalar_one() is True


async def _fired_legs(db, sid: int) -> list[set[int]]:
    """The contracts each ``stop_fired`` record names, oldest first."""
    return [{leg.contract_id for leg in r.legs} for r in await real_action_store.load(db, sid)
            if r.action == "stop_fired"]


async def test_held_a_new_index_stop_after_a_fired_leg_stop_covers_every_leg_still_in_the_book(db, notified, broker):
    """Nothing was sent when the leg stop fired and the user recorded nothing: by his book (ADR-292 (4)/(5)) he still
    holds all four legs, so the new index stop covers all four."""
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "130.00")
    assert await monitor.step() == 1
    index = await _index_stop(app, stored.id)
    market.tick(keys[0], "40.00")
    await monitor.step()
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    assert await _fired_legs(db, stored.id) == [{ids[0]}, set(ids)]
    market.tick(INDEX, "19890.00")
    assert await monitor.step() == 0, "neither fired stop fires again"
    assert await _armed(db, stored.id) & {first, index} == set()
    assert broker.sends == []


async def test_held_after_a_fired_index_stop_and_two_exits_a_new_stop_is_set_and_covers_the_rest(db, notified, broker):
    app, stored, ids = await _position(db, "held")
    await _index_stop(app, stored.id)
    market, _keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    await _post_orders(app, stored.id, [_order(stored, ids, 1, "exit")])
    market.tick(INDEX, "22900.00")
    again = await _index_stop(app, stored.id)
    await monitor.step()
    assert await _armed(db, stored.id) == {again}
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    assert await _fired_legs(db, stored.id) == [set(ids), {ids[2], ids[3]}]
    assert await monitor.step() == 0 and broker.sends == []

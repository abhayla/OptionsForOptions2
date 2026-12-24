"""ADR-257 (defaults ADR-345, proposed): a stop on a sold leg may close its wing in ONE paper basket.

Proof on a NIFTY iron condor (BUY 24700 PE, SELL 24800 PE, SELL 24950 CE, BUY 25050 CE, 65 each), real PostgreSQL, the
real monitor and routes; every test rolls back.
"""
from __future__ import annotations

import datetime
from decimal import Decimal
from http import HTTPStatus

import pytest
from ofo.engine.legs import Instrument
from ofo_app import (
    monitoring_state,
    paper_leg_stops,
    paper_monitor,
    paper_store,
    paper_trigger_store,
    strategy_store,
    tracked_contracts,
)
from test_leg_exit_watch_fe_1128 import _bus, _Client
from test_paper_monitor import Market, _alerts, _monitor, _not_run, _stops, _trigger_state
from test_paper_routes import _new
from test_paper_triggers_routes import _open, _url
from test_strategy_store import WING, _client, _ids
from test_user_preferences import PREFS

D = Decimal
E = datetime.date(2026, 11, 17)
CONDOR = {1: (Instrument.PE, D(24700), E), 2: (Instrument.PE, D(24800), E),
          3: (Instrument.CE, D(24950), E), 4: (Instrument.CE, D(25050), E)}
LOT = 65
NEAREST = 5  # the contract id of the closest further-out CE added below
NET = {1: LOT, 2: -LOT, 3: -LOT, 4: LOT}


@pytest.fixture
async def db(app_engine):
    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            yield conn
        finally:
            await outer.rollback()


@pytest.fixture
def notified(monkeypatch):
    monkeypatch.setattr(paper_monitor, "notify", lambda: None)


@pytest.mark.parametrize(("sold", "wing"), [(3, 4), (2, 1), (1, None), (4, None)])
def test_the_wing_of_each_condor_leg(sold, wing):
    assert paper_leg_stops.wing_of(sold, NET, CONDOR) == wing


def test_the_nearest_further_out_strike_of_the_same_type_and_expiry_is_the_wing():
    legs = {**CONDOR, 5: (Instrument.CE, D(25000), E), 6: (Instrument.CE, D(24900), E),
            7: (Instrument.CE, D(25000), E + datetime.timedelta(days=7))}
    assert paper_leg_stops.wing_of(3, {3: -LOT, 4: LOT, NEAREST: LOT, 6: LOT, 7: LOT}, legs) == NEAREST


async def _ticked_by_preference(c) -> None:
    saved = await c.post(f"{PREFS}/adjustments.stop_closes_wing", json={"value": "1"})
    assert saved.status_code == HTTPStatus.OK, saved.text


async def _condor(db, *, call_wing: int = LOT):
    """The NIFTY iron condor open in paper: SELL 22800 CE, BUY 23000 CE, SELL 22400 PE, BUY 22200 PE, 65 each."""
    _, stored, ids = await _open(db)  # the call spread is already open
    await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[2], "SELL", 65, "82.75"),
                                                             _new(ids[3], "BUY", 65, "35.80")])
    if call_wing != LOT:  # sell the call once more (130 short against a 65 wing)
        await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[0], "SELL", 65, "39.15")])
    keys = [c.feed_key for c in await tracked_contracts.resolve(db, ids)]
    return stored, ids, keys


async def _arm(db, stored, contract: int, *, close_wing: bool) -> int:
    return await paper_trigger_store.add(db, stored.id, paper_trigger_store.NewTrigger(
        "leg_stop", "above", D("120.00"), contract_id=contract, close_wing=close_wing))


async def _cross(db, keys, *, wing_price: str | None = "12.95"):
    market = Market()
    monitor = _monitor(db, market)
    await monitor.step()
    if wing_price is not None:
        market.tick(keys[1], wing_price)
    market.tick(keys[0], "120.40")
    return await monitor.step()


def _filled(rows) -> list[tuple]:
    return sorted((cid, side, qty, price, trigger) for cid, side, qty, price, _, trigger in rows)


async def test_ticked_the_sold_call_and_its_wing_close_in_one_basket_and_the_puts_stay(db):
    stored, ids, keys = await _condor(db)
    tid = await _arm(db, stored, ids[0], close_wing=True)
    on_wing = await paper_trigger_store.add(db, stored.id, paper_trigger_store.NewTrigger(
        "leg_stop", "below", D("1.00"), contract_id=ids[1]))
    assert await _cross(db, keys) == 1
    assert _filled(await _stops(db, stored.id)) == sorted(
        [(ids[0], "BUY", 65, D("120.40"), tid), (ids[1], "SELL", 65, D("12.95"), tid)])
    assert await _trigger_state(db, on_wing) == (False, True)  # its leg is closed: the wing's own stop is cancelled
    [(_, body)] = await _alerts(db, stored.id)
    assert "22800 CE at 120.40" in body and "23000 CE at 12.95" in body and "exited 2 legs" in body


async def test_unticked_only_the_sold_leg_closes(db):
    stored, ids, keys = await _condor(db)
    tid = await _arm(db, stored, ids[0], close_wing=False)
    assert await _cross(db, keys) == 1
    assert _filled(await _stops(db, stored.id)) == [(ids[0], "BUY", 65, D("120.40"), tid)]


async def test_the_wing_closes_by_no_more_than_it_holds(db):
    stored, ids, keys = await _condor(db, call_wing=130)
    tid = await _arm(db, stored, ids[0], close_wing=True)
    assert await _cross(db, keys) == 1
    assert _filled(await _stops(db, stored.id)) == sorted(
        [(ids[0], "BUY", 130, D("120.40"), tid), (ids[1], "SELL", 65, D("12.95"), tid)])


async def test_a_wing_gone_by_fire_time_closes_the_sold_leg_only_and_says_so(db):
    stored, ids, keys = await _condor(db)
    tid = await _arm(db, stored, ids[0], close_wing=True)
    await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[1], "SELL", 65, "14.00", "exit")])
    assert await _cross(db, keys, wing_price=None) == 1
    assert _filled(await _stops(db, stored.id)) == [(ids[0], "BUY", 65, D("120.40"), tid)]
    [(_, body)] = await _alerts(db, stored.id)
    assert "Its wing was no longer open, so only the sold leg was closed." in body


async def test_a_wing_with_no_live_price_closes_nothing_and_stays_armed(db):
    stored, ids, keys = await _condor(db)
    tid = await _arm(db, stored, ids[0], close_wing=True)
    assert await _cross(db, keys, wing_price=None) == 0
    assert await _stops(db, stored.id) == []
    assert await _trigger_state(db, tid) == (False, False)
    [said] = await _not_run(db, stored.id)
    assert "23000 CE has no live price" in said


def _post(contract: int, **extra) -> dict:
    return {"kind": "leg_stop", "contract_id": contract, "direction": "above", "level": "5000", **extra}


def _row(reply, contract: int) -> dict:
    return next(r for r in reply.json()["triggers"] if r["contract_id"] == contract and r["state"] == "armed")


async def test_the_server_names_the_wing_of_each_sold_leg_and_the_armed_line_says_what_closes(db, notified):
    app, stored, ids = await _open(db)
    async with _client(app) as c:
        await _ticked_by_preference(c)
        got = (await c.get(_url(stored))).json()["wings"]
        assert [(w["contract_id"], w["default"]) for w in got] == [(ids[0], True)]  # the bought call: no box
        assert got[0]["label"] == "also close its wing (NIFTY 13 Oct 23000 CE)"
        reply = await c.post(_url(stored), json=_post(ids[0]))
        assert reply.status_code == HTTPStatus.CREATED, reply.text
        assert _row(reply, ids[0])["closes_text"] == "Closes NIFTY 13 Oct 22800 CE and its wing NIFTY 13 Oct 23000 CE."
        bought = await c.post(_url(stored), json=_post(ids[1], close_wing=True))
        assert _row(bought, ids[1])["closes_text"] is None
    assert {t.trigger.contract_id: t.trigger.close_wing
            for t in await paper_trigger_store.list_for(db, stored.id)} == {ids[0]: True, ids[1]: False}


async def test_saving_the_same_stop_unticked_replaces_the_ticked_one(db, notified):
    app, stored, ids = await _open(db)
    async with _client(app) as c:
        await _ticked_by_preference(c)
        await c.post(_url(stored), json=_post(ids[0]))
        reply = await c.post(_url(stored), json=_post(ids[0], close_wing=False))
        assert reply.json()["already_set"] is False
        assert _row(reply, ids[0])["closes_text"] == "Closes NIFTY 13 Oct 22800 CE only."
        again = await c.post(_url(stored), json=_post(ids[0], close_wing=False))
        assert again.json()["already_set"] is True
    rows = await paper_trigger_store.list_for(db, stored.id)
    assert [(r.trigger.close_wing, r.cancelled_at is not None) for r in rows] == [(True, True), (False, False)]


async def test_a_real_position_shows_no_box(db, notified, monkeypatch):
    app, stored, _ids = await _open(db)

    async def real(_db, ids):
        return dict.fromkeys(ids, "real")

    monkeypatch.setattr(strategy_store, "kinds_of", real)
    async with _client(app) as c:
        assert (await c.get(_url(stored))).json()["wings"] == []


async def test_the_shipped_default_is_not_ticked_and_a_stop_leaves_the_wing(db, notified):
    """ADR-358: the preference sets the box's starting state and the POST's omitted-field default, nothing else."""
    app, stored, ids = await _open(db)
    async with _client(app) as c:
        assert [w["default"] for w in (await c.get(_url(stored))).json()["wings"]] == [False]
        reply = await c.post(_url(stored), json=_post(ids[0]))
        assert reply.status_code == HTTPStatus.CREATED, reply.text
        assert _row(reply, ids[0])["closes_text"] == "Closes NIFTY 13 Oct 22800 CE only."
        ticked = await c.post(_url(stored), json=_post(ids[0], close_wing=True))  # the box still wins
        assert _row(ticked, ids[0])["closes_text"] == "Closes NIFTY 13 Oct 22800 CE and its wing NIFTY 13 Oct 23000 CE."


# --- the wing another sold leg needs stays (ADR-345 (2)) ------------------------------------------------------------

SHARED = {1: (Instrument.CE, D(22800), E), 2: (Instrument.CE, D(22900), E), 3: (Instrument.CE, D(23000), E)}


@pytest.mark.parametrize("sold", [1, 2])
def test_one_bought_call_behind_two_sold_calls_is_nobodys_spare_wing(sold):
    assert paper_leg_stops.wing_of(sold, {1: -LOT, 2: -LOT, 3: LOT}, SHARED) is None


def test_the_bought_units_the_other_sold_leg_does_not_need_are_spare():
    net = {1: -LOT, 2: -LOT, 3: 2 * LOT}
    assert paper_leg_stops.wing_of(1, net, SHARED) == 3  # noqa: PLR2004
    assert paper_leg_stops.wing_close_quantity(1, 3, net, SHARED) == LOT


async def _second_short(db, *, long_lots: int = 1):
    """SELL 22800 CE and SELL 23100 CE, BUY 23000 CE: the one bought call is behind both sold calls."""
    stored, ids, keys = await _condor(db)
    other = (await _ids(db))[WING]
    await paper_store.place(db, stored.user_ref, stored.id, [_new(other, "SELL", 65, "20.00")])
    if long_lots > 1:
        await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[1], "BUY", 65, "12.95")])
    return stored, ids, keys, other


async def test_a_wing_another_sold_leg_needs_is_kept_and_the_message_says_so(db):
    stored, ids, keys, _other = await _second_short(db)
    tid = await _arm(db, stored, ids[0], close_wing=True)
    assert await _cross(db, keys, wing_price=None) == 1
    assert _filled(await _stops(db, stored.id)) == [(ids[0], "BUY", 65, D("120.40"), tid)]
    [(_, body)] = await _alerts(db, stored.id)
    assert "Its hedge was kept because another sold leg needs it." in body


async def test_only_the_spare_bought_units_close_with_the_sold_leg(db):
    stored, ids, keys, _other = await _second_short(db, long_lots=2)
    tid = await _arm(db, stored, ids[0], close_wing=True)
    assert await _cross(db, keys) == 1
    assert _filled(await _stops(db, stored.id)) == sorted(
        [(ids[0], "BUY", 65, D("120.40"), tid), (ids[1], "SELL", 65, D("12.95"), tid)])


async def test_no_box_where_the_wing_is_not_spare_and_a_ticked_stop_says_the_hedge_stays(db, notified):
    app, stored, ids = await _open(db)
    async with _client(app) as c:
        await _ticked_by_preference(c)
        await c.post(_url(stored), json=_post(ids[0]))
        other = (await _ids(db))[WING]
        await paper_store.place(db, stored.user_ref, stored.id, [_new(other, "SELL", 65, "20.00")])
        got = (await c.get(_url(stored))).json()
    assert got["wings"] == []
    [row] = got["triggers"]
    assert row["closes_text"] == "Closes NIFTY 13 Oct 22800 CE only: its hedge is kept for another sold leg."


# --- the wing is priced by the same sources as the sold leg ---------------------------------------------------------

async def test_the_wing_is_priced_from_the_workers_reading_when_this_feed_has_no_quote(db, monkeypatch):
    stored, ids, keys = await _condor(db)
    tid = await _arm(db, stored, ids[0], close_wing=True)
    market = Market()
    client = _Client()
    now = market.at
    client.data[monitoring_state.key()] = monitoring_state.encode(
        [monitoring_state.Entry(stored.id, monitoring_state.ACTIVE, "", "", now)], now,
        {f"leg:{k}": (monitoring_state.IndexReading(k, D(v), now, "feed"), now)
         for k, v in ((keys[0], "120.40"), (keys[1], "12.95"))})
    _bus(monkeypatch, client)
    monitor = _monitor(db, market)
    assert await monitor.step() + await monitor.step() == 1
    assert _filled(await _stops(db, stored.id)) == sorted(
        [(ids[0], "BUY", 65, D("120.40"), tid), (ids[1], "SELL", 65, D("12.95"), tid)])


# --- saving the same stop again keeps the stored choice -------------------------------------------------------------

async def test_saving_an_identical_stop_without_the_box_keeps_the_stored_tick_while_the_wing_is_gone(db, notified):
    app, stored, ids = await _open(db)
    async with _client(app) as c:
        await c.post(_url(stored), json=_post(ids[0], close_wing=True))
        await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[1], "SELL", 65, "14.00", "exit")])
        again = await c.post(_url(stored), json=_post(ids[0]))
        assert again.json()["already_set"] is True
    rows = await paper_trigger_store.list_for(db, stored.id)
    assert [(r.trigger.close_wing, r.cancelled_at is not None) for r in rows] == [(True, False)]

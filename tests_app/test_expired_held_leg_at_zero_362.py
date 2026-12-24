# ruff: noqa: F811 - the imported fixture is used as a test argument
"""ADR-362 (proposed) (4): a position typed in from the user's broker: a leg that expired worthless is recorded at 0.00,
as the book's own settle order. Only an expired leg, never a live one, never a paper position. Real PostgreSQL, rolled
back: test_strategy_store's NIFTY iron condor, expiry 13 Oct 2026, 65 a leg; the user records it on 14 Oct."""
from __future__ import annotations

import datetime
from decimal import Decimal as D
from http import HTTPStatus

from ofo.timeutil import IST
from ofo.tracking.orderbook import net_positions
from ofo_app import held_entry_store, paper_settlement, paper_store, real_action_store
from ofo_app import paper_trigger_store as triggers
from ofo_app.routes.outcome import MarketContext, get_answer_clock, get_market_context
from ofo_app.routes.planned_entry import get_live_feed
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from test_exit_past_expired_leg_362 import MORNING_AFTER, OPENED, QTY, _strategy_51, _trade
from test_held_entry import _post, db  # noqa: F401 - fixture
from test_held_exit_price_330_79 import _counts, _exit, _held
from test_strategy_tracking import _app, _paper_body, _setup

DAY_AFTER = datetime.datetime(2026, 10, 14, 10, 0, tzinfo=IST)
EXPIRY_DAY = datetime.datetime(2026, 10, 13, 14, 0, tzinfo=IST)
ENTRIES = {0: D("39.15"), 1: D("12.95"), 2: D("82.75"), 3: D("35.80")}


def _at(app, at: datetime.datetime) -> None:
    app.dependency_overrides[get_answer_clock] = lambda: lambda: at


async def _calendar(db, extra: int = 0):
    """Paper strategy 51's shape typed in from the broker, looked at on 4 Nov 2026: the sold 3 Nov call has expired, the
    bought 9 Nov call still trades. ``extra``: more units sold of the near call."""
    _, _, provider, _, last = await _setup(db)
    t = await _trade(db, _strategy_51())
    if extra:
        await paper_store.place(db, t.stored.user_ref, t.sid, [
            paper_store.NewOrder(t.ids["near_ce"], "SELL", extra, D("194.40"), "open", OPENED)])
    await held_entry_store.record(db, t.sid, OPENED, None)
    app = _app(async_sessionmaker(bind=db, class_=AsyncSession, expire_on_commit=False,
                                  join_transaction_mode="create_savepoint"), t.stored.user_ref)
    app.dependency_overrides[get_market_context] = lambda: MarketContext(provider, lambda: last, D("0.065"), None)
    app.dependency_overrides[get_live_feed] = lambda: None
    _at(app, MORNING_AFTER)
    return app, t


def _row(t, name: str, side: str, price: str) -> dict:
    return {"contract_id": t.ids[name], "side": side, "quantity": QTY, "price": price, "kind": "exit"}


async def _book(db, stored):
    return net_positions([o.order.as_paper() for o in await paper_store.load(db, stored.id)], {})


async def test_core_an_expired_held_leg_is_recorded_at_zero_and_books_its_premium(db):
    app, stored = await _held(db)
    _at(app, DAY_AFTER)
    reply = await _post(app, stored, _exit(stored, "0.00"))  # the sold call: bought back at nothing
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    row = (await db.execute(text("SELECT price, kind, placed_at, reason FROM public.paper_orders "
                                 "WHERE strategy_id = :i ORDER BY id DESC LIMIT 1"), {"i": stored.id})).one()
    assert tuple(row) == (D("0.00"), "settle", datetime.datetime(2026, 10, 13, 15, 30, tzinfo=IST),
                          "Expired worthless: recorded at 0.00 by you")
    assert (await _book(db, stored)).booked == ENTRIES[0] * 65
    assert await _counts(db, stored) == (5, 0)  # no "place it in Kite" record: there is nothing to place


async def test_every_leg_recorded_at_zero_leaves_the_position_flat_and_a_later_close_books_nothing_more(db):
    app, stored = await _held(db)
    tid = await triggers.add(db, stored.id, triggers.NewTrigger("conditional_exit", "below", D("22000.00"),
                                                                underlying="NIFTY"))
    _at(app, DAY_AFTER)
    body = {"orders": [_exit(stored, "0.00", leg)["orders"][0] for leg in ENTRIES]}
    reply = await _post(app, stored, body)
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    book = await _book(db, stored)
    sold = {i for i, leg in enumerate(stored.saved.definition.legs) if leg.action.value == "SELL"}
    by_hand = sum((p if i in sold else -p) * 65 for i, p in ENTRIES.items())
    assert all(p.net_quantity == 0 for p in book.positions) and book.booked == book.total == by_hand

    async def read(_u, _e):
        return D("22533.25")
    await paper_settlement.settle_expired(db, DAY_AFTER, read)
    assert (await _book(db, stored)).booked == by_hand
    left = (await db.execute(text("SELECT count(*) FROM public.paper_triggers WHERE id = :i AND cancelled_at IS NULL"),
                             {"i": tid})).scalar_one()
    assert left == 0, "an exit of a flat position is no longer armed"


async def test_an_expired_leg_at_zero_and_a_live_leg_at_its_price_in_one_basket(db):
    app, t = await _calendar(db)
    reply = await _post(app, t.stored, {"orders": [_row(t, "near_ce", "BUY", "0"),
                                                   _row(t, "far_ce", "SELL", "450.20")]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    rows = (await db.execute(text("SELECT contract_id, kind, price FROM public.paper_orders WHERE strategy_id = :i "
                                  "AND kind <> 'open'"), {"i": t.sid})).all()
    assert {tuple(r) for r in rows} == {(t.ids["near_ce"], "settle", D("0.00")), (t.ids["far_ce"], "exit", D("450.20"))}
    assert (await _counts(db, t.stored))[1] == 1  # the live leg's record only
    assert (await t.book()).total == (D("194.40") + D("450.20") - D("282.70")) * QTY


async def test_a_live_leg_beside_an_expired_one_is_still_refused_at_zero(db):
    app, t = await _calendar(db)
    before = await _counts(db, t.stored)
    reply = await _post(app, t.stored, {"orders": [_row(t, "near_ce", "BUY", "0"), _row(t, "far_ce", "SELL", "0.00")]})
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert await _counts(db, t.stored) == before  # nothing of the basket is stored


async def test_on_the_expiry_day_before_the_close_zero_is_refused(db):
    app, stored = await _held(db)
    _at(app, EXPIRY_DAY)
    reply = await _post(app, stored, _exit(stored, "0.00"))
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert await _counts(db, stored) == (4, 0)


async def test_a_paper_position_never_takes_zero_for_an_expired_leg(db):
    app, paper, *_ = await _setup(db)
    assert (await _post(app, paper, _paper_body(paper))).status_code == HTTPStatus.CREATED
    _at(app, DAY_AFTER)
    await _post(app, paper, _exit(paper, "0.00"))  # a typed exit price of a paper leg is never read, 0 or not
    rows = (await db.execute(text("SELECT kind, price FROM public.paper_orders WHERE strategy_id = :i "
                                  "AND kind <> 'open'"), {"i": paper.id})).all()
    assert all(r.kind == "exit" and r.price > 0 for r in rows)


async def test_part_of_an_expired_leg_is_refused_and_the_message_says_what_to_enter(db):
    app, t = await _calendar(db, extra=QTY)
    before = await _counts(db, t.stored)
    reply = await _post(app, t.stored, {"orders": [_row(t, "near_ce", "BUY", "0.00")]})
    assert reply.status_code >= HTTPStatus.BAD_REQUEST, reply.text
    print("REFUSED", reply.status_code, reply.text)
    assert "An expired leg is recorded at 0.00 for its whole open quantity." in reply.text
    assert await _counts(db, t.stored) == before


ZERO_LINE = "Recorded at 0.00 in the app only. The contract has expired: nothing to place in Kite."


async def _list_line(db, sid: int) -> str:
    return str(real_action_store.record_out((await real_action_store.latest_many(db, [sid])).get(sid))["text"])


async def test_the_answer_and_the_lists_say_recorded_only_never_place_it_in_kite(db):
    app, t = await _calendar(db)
    await real_action_store.record(db, user_ref=t.stored.user_ref, strategy_id=t.sid, action="stop", stored_at=OPENED,
                                   legs=[real_action_store.Leg(t.ids["far_ce"], "SELL", QTY, D("120.00"))])
    reply = await _post(app, t.stored, {"orders": [_row(t, "near_ce", "BUY", "0.00")]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert reply.json()["record"]["text"] == ZERO_LINE and reply.json()["record"]["price"] == "0.00"
    assert await _list_line(db, t.sid) == ZERO_LINE
    later = await _post(app, t.stored, {"orders": [_row(t, "far_ce", "SELL", "450.20")]})
    assert "at 450.20. Not sent to Zerodha. Place it in Kite." in later.json()["record"]["text"]
    assert "Place it in Kite" in await _list_line(db, t.sid)


async def test_a_mixed_basket_keeps_the_live_legs_own_record_line(db):
    app, t = await _calendar(db)
    reply = await _post(app, t.stored, {"orders": [_row(t, "far_ce", "SELL", "450.20"),
                                                   _row(t, "near_ce", "BUY", "0.00")]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    for line in (reply.json()["record"]["text"], await _list_line(db, t.sid)):
        assert "at 450.20. Not sent to Zerodha. Place it in Kite." in line


async def test_on_the_expiry_day_no_zero_is_taken_at_any_minute_so_the_price_box_never_refuses_one_that_is(db):
    """Before the close the leg is live (0.00 is no price); after it the door is shut for every order, so 0.00 is first
    taken the next trading day, when the reply already names the leg as expired and the price box allows it."""
    app, stored = await _held(db)
    before, codes = await _counts(db, stored), []
    for clock in (datetime.time(15, 0), datetime.time(15, 31), datetime.time(15, 39), datetime.time(23, 0)):
        _at(app, datetime.datetime.combine(datetime.date(2026, 10, 13), clock, IST))
        reply = await _post(app, stored, _exit(stored, "0.00"))
        codes.append((reply.status_code, reply.json()["what_happened"]))
    price = (HTTPStatus.UNPROCESSABLE_ENTITY, "A price must be above 0 and a multiple of 0.05.")
    closed = (HTTPStatus.CONFLICT, "The market is closed. Orders can be placed once it opens.")
    assert codes == [price, price, closed, closed]
    assert await _counts(db, stored) == before

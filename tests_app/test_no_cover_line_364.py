"""ADR-364 (5), (6) (proposed): SELL 1 lot of 75, BUY 1 later lot of 65 leaves 10 sold units with no cover; every
other cause (fewer lots, a bought leg sold off, cover that expires first) is said the same way. The paper
card, the live card and the builder read the line from the paper reply; the Compare says it beside its Max loss dash;
the plan sheet counts the position's legs (its replies: test_no_cover_plan_364.py). The near-strike line stays while
such a trade has no plan. Real PostgreSQL, the recorded replay market; the lot size is changed and rolled back."""
from __future__ import annotations

import dataclasses
import datetime
from decimal import Decimal as D
from types import SimpleNamespace as NS

import pytest
from ofo.strategy.no_cover import position_no_cover_text
from ofo_app import adjust_current, paper_store
from ofo_app import playbook_store as pbs
from ofo_app.routes import adjustment_plan, paper
from sqlalchemy import text
from test_adjustment_approaches_route import post
from test_lot_size_per_leg import mixed  # noqa: F401 - the 75 / 65 calendar of ADR-348's tests
from test_paper_list_figures import _both
from test_paper_routes import _client, _new, _setup, db  # noqa: F401 - db is the rollback fixture

CALL_10 = "10 of the sold call units have no cover, so the loss on that side has no limit."
CALL_85 = "85 of the sold call units have no cover, so the loss on that side has no limit."
NEAR_CE, FAR_CE = 44616, 47139  # the replay's NIFTY 22600 CE of 13 Oct and of 19 Oct 2026
ROW = ("SELECT id FROM public.catalogue_contracts WHERE exchange_segment = 'NSE_FO' AND exchange_token = :token "
       "AND NOT retired")
LOT = "UPDATE public.broker_instruments SET lot_size = :lot WHERE contract_id = :id"


async def _calendar(db, near_lot: int = 75, bought: int = 65):  # noqa: F811
    """A paper calendar on two real contracts: SELL one lot of the near one, BUY ``bought`` units of the far one."""
    app, stored, *_ = await _setup(db)
    near, far = [int((await db.execute(text(ROW), {"token": t})).scalar_one()) for t in (NEAR_CE, FAR_CE)]
    await db.execute(text(LOT), {"lot": near_lot, "id": near})
    await paper_store.place(db, stored.user_ref, stored.id, [_new(near, "SELL", near_lot, "50.00"),
                                                              _new(far, "BUY", bought, "90.00")])
    return app, stored, near, far


async def test_the_paper_replies_say_the_line_beside_the_missing_max_loss(db):  # noqa: F811
    app, stored, *_ = await _calendar(db)
    single, listed = await _both(app, stored.id)
    for body in (single, listed):  # the builder and the live card read the first, the paper card the second
        assert (body["max_loss"], body["extremes_reason"], body["no_cover_text"]) == (None, "multi_expiry", CALL_10)


@pytest.mark.parametrize(("near_lot", "bought"), [(65, 65), (75, 130)])
async def test_a_covered_calendar_says_nothing(db, near_lot, bought):  # noqa: F811
    app, stored, *_ = await _calendar(db, near_lot, bought)
    single, listed = await _both(app, stored.id)
    assert (single["extremes_reason"], single["no_cover_text"], listed["no_cover_text"]) == ("multi_expiry", None, None)


async def _book(db, *orders):  # noqa: F811
    """A paper trade of the near and far 22600 calls (one lot of 65 each contract), from (which, side, units, kind)."""
    app, stored, *_ = await _setup(db)
    ids = {n: int((await db.execute(text(ROW), {"token": t})).scalar_one())
           for n, t in (("near", NEAR_CE), ("far", FAR_CE))}
    for which, side, units, kind in orders:
        await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[which], side, units, "50.00", kind)])
    single, listed = await _both(app, stored.id)
    assert single["no_cover_text"] == listed["no_cover_text"]
    return single


@pytest.mark.parametrize(("orders", "units"), [
    ((("near", "SELL", 130, "open"), ("far", "BUY", 65, "open")), 65),  # fewer lots bought, one lot size
    ((("near", "SELL", 65, "open"), ("far", "BUY", 65, "open"), ("far", "SELL", 65, "exit"),
      ("far", "SELL", 65, "open")), 130),  # the bought leg was sold off, and a later one sold
    ((("far", "SELL", 65, "open"), ("near", "BUY", 65, "open")), 65)])  # the cover expires first
async def test_every_other_cause_is_said_with_its_full_count(db, orders, units):  # noqa: F811
    got = await _book(db, *orders)
    line = f"{units} of the sold call units have no cover, so the loss on that side has no limit."
    if got["max_loss"] == "unlimited":  # one expiry left: Max Loss says it, and it is not said twice
        assert got["no_cover_text"] is None
    else:
        assert (got["max_loss"], got["no_cover_text"]) == (None, line)


async def test_the_bought_leg_sold_off_leaves_a_bare_call_max_loss_already_says_it(db):  # noqa: F811
    got = await _book(db, ("near", "SELL", 65, "open"), ("far", "BUY", 65, "open"), ("far", "SELL", 65, "exit"))
    assert (got["max_loss"], got["no_cover_text"]) == ("unlimited", None)


async def test_an_exited_trade_says_nothing(db):  # noqa: F811
    app, stored, near, far = await _calendar(db)
    await paper_store.place(db, stored.user_ref, stored.id, [_new(near, "BUY", 75, "40.00", "exit"),
                                                              _new(far, "SELL", 65, "80.00", "exit")])
    single, listed = await _both(app, stored.id)
    assert (single["state"], single["no_cover_text"], listed["no_cover_text"]) == ("EXITED", None, None)


def test_a_sold_leg_past_its_expiry_is_not_said_to_lose_without_limit():
    """Between the 15:30 close and the settlement the sold leg is still open in the book, and can lose nothing more."""
    expiry, later = datetime.date(2026, 11, 3), datetime.date(2026, 11, 9)
    rows = {"positions": [{"contract_id": 1, "instrument": "CE", "expiry": expiry, "net_quantity": -75},
                          {"contract_id": 2, "instrument": "CE", "expiry": later, "net_quantity": 65}]}
    found = {i: NS(stored=NS(listed=NS(contract=NS(name="NIFTY", instrument_type="CE", strike=D(23000), expiry=day))))
             for i, day in ((1, expiry), (2, later))}
    before, after = (datetime.datetime(2026, 11, 3, h, 0, tzinfo=datetime.UTC) for h in (9, 11))  # 14:30, 16:30 IST
    assert paper._no_cover(rows, found, "NIFTY", before) == CALL_10
    assert paper._no_cover(rows, found, "NIFTY", after) is None


def test_after_the_close_the_expiry_is_judged_by_the_clock_not_by_the_last_frame():
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    last, clock = datetime.datetime(2026, 11, 3, 15, 29, tzinfo=ist), datetime.datetime(2026, 11, 3, 16, 0, tzinfo=ist)
    assert paper._expiry_clock(NS(valuation=last, clock=clock), last) == clock
    assert paper._expiry_clock(NS(valuation=last, clock=None), clock) == last
    assert paper._expiry_clock(None, clock) == clock


def test_the_compare_says_it_beside_every_max_loss_it_cannot_work_out(mixed):  # noqa: F811
    """2 lots of 75 sold against 1 of 65 bought: 85 units. An approach that exits everything has no such line."""
    body = post(mixed.client).json()
    cells = next(c for c in body["criteria"] if c["id"] == "max_loss")["values"]
    assert cells["A-36"]["value"] is None
    assert cells["A-36"]["unavailable_reason"] == \
        f"Maximum loss: the loss for this strategy cannot be estimated. {CALL_85}"
    assert "no cover" not in str(cells["A-31"])
    assert body["current"]["max_loss"]["text"] is None
    assert body["current"]["max_loss"]["reason"].endswith(CALL_85)


def test_the_adjust_page_keeps_its_own_reason_when_everything_is_covered(mixed):  # noqa: F811
    legs = tuple(dataclasses.replace(x, lot=65, lots=1) for x in mixed.tracked.position.legs)
    position = dataclasses.replace(mixed.tracked.position, legs=legs)
    assert position_no_cover_text("NIFTY", legs, position.today) is None
    got = adjust_current.block(position, mixed.market, None, [])["max_loss"]
    assert got["text"] is None and "no cover" not in got["reason"]


@pytest.mark.parametrize("market_read", [True, False])
def test_the_plan_sheet_counts_the_positions_own_legs_with_and_without_prices(mixed, market_read):  # noqa: F811
    assert adjustment_plan._no_cover(mixed.tracked, mixed.market if market_read else None) == CALL_85


@pytest.mark.parametrize(("near_lot", "plan", "shown"), [(75, False, True), (75, True, False), (65, False, False)])
async def test_the_near_strike_line_stays_while_a_lots_only_calendar_has_no_plan(db, near_lot, plan, shown):  # noqa: F811
    """The index is 22533.25, the sold strike 22600: 66.75 points, 0.30 %, under the 0.6 % alert distance. With a plan
    its playbook watches; a calendar of equal units is silent as every named shape is (F-71)."""
    app, stored, *_ = await _calendar(db, near_lot)
    if plan:
        book = await pbs.active_for(db, stored.user_ref, "calendar")
        await pbs.accept_plan(db, stored.user_ref, stored.id, book.id, book.body)
    async with _client(app) as c:
        view = (await c.get(f"/strategies/{stored.id}/tracking")).json()
    assert view["state"] == "LIVE", view
    near = [d for d in view["detections"] if d["condition"] == "near_short_strike"]
    assert [(d["level"], d["distance_percent"]) for d in near] == ([("22600.00", "0.30")] if shown else [])

# ruff: noqa: F811 - the imported fixture is used as a test argument
"""ADR-362 (proposed; REQ-109 AC-7, AC-8): an index exit runs on the legs still trading when another leg has expired and
its settlement price is not available; the expired leg stays open and settles when the official close is read.

Real case: paper strategy 51 of tests/fixtures/paper/before-2026-10-29.json (BUY NIFTY 22550 CE 9 Nov at 282.70, SELL
NIFTY 22550 CE 3 Nov at 194.40, 65 each), looked at on 4 Nov 2026, the morning after the 3 Nov leg expired. Its two
contracts are not in the committed instrument list, so they are loaded as rows of that list's own shape; the other legs
here (a put, a future, a third expiry) are rows of the same shape. Real PostgreSQL, rolled back."""
from __future__ import annotations

import datetime
import io
from decimal import Decimal

import pytest
from ofo.engine.legs import Action
from ofo.errors.explanations import render_explanation
from ofo.settings import calc
from ofo.settings import defaults as default_settings
from ofo.strategy import stored_form as sf
from ofo.timeutil import IST
from ofo.tracking import paper
from ofo.tracking.orderbook import net_positions
from ofo_app import actionable_alerts as aa
from ofo_app import held_entry_store, paper_settlement, paper_store, tracked_contracts
from ofo_app import paper_trigger_store as triggers
from ofo_app import strategy_store as store
from ofo_app.catalogue_store import apply_update, parse_rows_naming_the_row
from ofo_app.paper_monitor import PaperMonitor
from sqlalchemy import text
from test_paper_monitor import (  # noqa: F401 - fixture
    _DELIST_SQL,
    INDEX,
    Market,
    _alerts,
    _monitor,
    _not_listed,
    _not_run,
    _stops,
    _trigger_state,
    db,
)
from test_paper_settlement import HEADER, STRATEGIES
from test_strategy_store import AS_OF, _fixture_rows, _user

D = Decimal
QTY = 65
NEAR, FAR = datetime.date(2026, 11, 3), datetime.date(2026, 11, 9)
OPENED = datetime.datetime(2026, 10, 28, 10, 38, tzinfo=IST)
MORNING_AFTER = datetime.datetime(2026, 11, 4, 10, 0, tzinfo=IST)  # Wednesday: the 3 Nov legs expired yesterday
EXPIRY_DAY = datetime.datetime(2026, 11, 3, 14, 0, tzinfo=IST)  # before the close: they still trade
LEVEL = D("22850.00")
CLOSE = D("22920.45")  # the injected official NIFTY close of 3 Nov

#: name -> (exchange token, expiry, strike, type); the first two are strategy 51's own
CONTRACTS = {
    "far_ce": (39879, FAR, "22550", "CE"), "near_ce": (53702, NEAR, "22550", "CE"),
    "near_pe": (953703, NEAR, "22550", "PE"), "far_pe": (939880, FAR, "22550", "PE"),
    "near_ce_up": (953704, NEAR, "22700", "CE"), "far_ce_up": (939881, FAR, "22700", "CE"),
}
PRICE = {"far_ce": "452.35", "near_ce": "370.45", "near_pe": "0.10", "far_pe": "61.20", "near_ce_up": "221.00",
         "far_ce_up": "310.00"}
NEAR_CE, FAR_CE = "NIFTY 3 Nov 22550 CE", "NIFTY 9 Nov 22550 CE"
FAR_CE_UP = "NIFTY 9 Nov 22700 CE"
WAITING = (f"{NEAR_CE} has expired: settlement price not available. It stays open here until the official index close "
           "is read.")


def _rows() -> list:
    lines = [HEADER]
    for token, expiry, strike, kind in CONTRACTS.values():
        lines.append(f"{800000000 + token},{token},NIFTY{expiry:%y%b%d}{strike}{kind}".upper()
                     + f",NIFTY,0,{expiry},{strike},0.05,65,{kind},NFO-OPT,NFO")
    return list(parse_rows_naming_the_row(io.StringIO("\n".join(lines) + "\n")))


class Trade:
    """One stored strategy: ``legs`` = (contract name, side, entry price); held = typed in from the user's broker."""

    def __init__(self, db, stored, ids, keys) -> None:
        self.db, self.sid, self.ids, self.keys, self.stored = db, stored.id, ids, keys, stored
        self.market: Market | None = None

    async def book(self):
        return net_positions([o.order.as_paper() for o in await paper_store.load(self.db, self.sid)], {})

    async def open_units(self) -> dict[str, int]:
        names = {cid: n for n, cid in self.ids.items()}
        return {names[int(p.instrument_id)]: p.net_quantity for p in (await self.book()).positions if p.net_quantity}

    async def stops(self) -> list[tuple]:
        names = {cid: n for n, cid in self.ids.items()}
        return [(names[r[0]], r[1], r[2], r[3]) for r in await _stops(self.db, self.sid)]

    async def exit_below(self, level: D = LEVEL) -> int:
        return await triggers.add(self.db, self.sid,
                                  triggers.NewTrigger("conditional_exit", "below", level, underlying="NIFTY"))

    async def cross(self, at: datetime.datetime, quoted: list[str], monitor=None):
        """The index crosses the level at ``at`` with a live price for ``quoted`` only."""
        self.market = market = self.market or Market(at)
        market.at = at
        monitor = monitor or _monitor(self.db, market)
        await monitor.step()
        for name in quoted:
            market.tick(self.keys[name], PRICE[name])
        market.tick(INDEX, "22900.00")
        await monitor.step()
        market.tick(INDEX, "22800.00")
        return monitor, await monitor.step()


async def _trade(db, legs: list[tuple[str, str, str]], *, held: bool = False) -> Trade:
    delist = calc.max_delist_percent(default_settings())
    await apply_update(db, [*_fixture_rows(), *_rows()], as_of=AS_OF, max_delist_percent=delist)
    rows = await db.execute(text("SELECT exchange_token, id FROM public.catalogue_contracts WHERE name = 'NIFTY' "
                                 "AND exchange_token = ANY(:t)"), {"t": [c[0] for c in CONTRACTS.values()]})
    by_token = {int(r[0]): int(r[1]) for r in rows}
    ids = {name: by_token[c[0]] for name, c in CONTRACTS.items()}
    user = _user()
    saved = await store.build_definition(db, "NIFTY", [sf.LegChoice(ids[n], Action(side), QTY) for n, side, _p in legs])
    stored = await store.save_draft(db, user, saved)
    await paper_store.place(db, user, stored.id, [
        paper_store.NewOrder(ids[n], side, QTY, D(price), "open", OPENED) for n, side, price in legs])
    if held:
        await held_entry_store.record(db, stored.id, OPENED, None)
    found = {c.contract_id: c.feed_key for c in await tracked_contracts.resolve(db, sorted(ids.values()))}
    return Trade(db, stored, ids, {n: found[i] for n, i in ids.items()})


def _strategy_51() -> list[tuple[str, str, str]]:
    names = {f"NSE_FO:{c[0]}": n for n, c in CONTRACTS.items()}
    legs = next(s for s in STRATEGIES["strategies"] if s["strategy_id"] == 51)["legs"]  # noqa: PLR2004
    return [(names[x["instrument_id"]], x["action"], x["entry_price"]) for x in legs]


COVER_EXPIRED = [("near_ce", "BUY", "194.40"), ("far_ce", "SELL", "282.70")]


async def _records(db, sid: int) -> list[tuple]:
    rows = await db.execute(text("SELECT action, trigger_id FROM public.real_action_records WHERE strategy_id = :s"),
                            {"s": sid})
    return [tuple(r) for r in rows]


async def _all_expired(db, sid: int) -> list[str]:
    user = (await db.execute(text("SELECT user_ref FROM public.strategies WHERE id = :s"), {"s": sid})).scalar_one()
    return [str(render_explanation(a.note[0], **a.note[1])) for a in await aa.history(db, user)
            if a.strategy_id == sid and a.note is not None and a.note[0] == "exit_not_run_expired"]


# ---- paper ---------------------------------------------------------------------------------------------------------
async def test_core_strategy_51_exits_its_live_leg_and_says_which_leg_waits(db):
    t = await _trade(db, _strategy_51())
    tid = await t.exit_below()
    _m, fired = await t.cross(MORNING_AFTER, ["far_ce"])
    assert fired == 1 and await _trigger_state(db, tid) == (True, False)
    assert await t.stops() == [("far_ce", "SELL", QTY, D("452.35"))]
    assert await t.open_units() == {"near_ce": -QTY}
    ((_title, message),) = await _alerts(db, t.sid)
    print("MESSAGE", message)
    assert message.endswith(f"Only the legs still trading were exited. {WAITING}")
    assert "cover" not in message  # the expired leg was the sold one


async def test_no_second_exit_on_the_next_check_or_after_a_restart_and_other_exits_are_cancelled(db):
    t = await _trade(db, _strategy_51())
    await t.exit_below()
    other = await t.exit_below(D("22700.00"))
    monitor, fired = await t.cross(MORNING_AFTER, ["far_ce"])
    assert fired == 1 and await _trigger_state(db, other) == (False, True)  # only the expired leg is left
    t.market.tick(INDEX, "22600.00")
    assert await monitor.step() == 0
    _again, fired = await t.cross(MORNING_AFTER, ["far_ce"])  # a new process
    assert fired == 0 and len(await t.stops()) == 1 and len(await _alerts(db, t.sid)) == 1


async def test_the_later_settlement_books_the_correct_total_and_leaves_nothing_open(db):
    t = await _trade(db, _strategy_51())
    await t.exit_below()

    async def unread(_u, _e):
        return None

    async def read(underlying, expiry):
        return CLOSE if (underlying, expiry) == ("NIFTY", NEAR) else None
    run = await paper_settlement.settle_expired(db, MORNING_AFTER, unread)
    assert paper_settlement.Skipped("NIFTY", NEAR, "settlement price not available") in run.skipped
    await t.cross(MORNING_AFTER, ["far_ce"])
    await paper_settlement.settle_expired(db, MORNING_AFTER, read)
    await paper_settlement.settle_expired(db, MORNING_AFTER, read)  # a second run books nothing more
    assert await t.open_units() == {}
    # by hand: (452.35 - 282.70) x 65 = 11,027.25; settled at 22,920.45 - 22,550 = 370.45: (194.40 - 370.45) x 65
    # = -11,443.25; together -416.00
    assert ((await t.book()).booked, (await t.book()).total) == (D("-416.00"), D("-416.00"))


async def test_an_expired_cover_of_a_live_sold_leg_is_named_and_the_sold_leg_is_closed(db):
    t = await _trade(db, COVER_EXPIRED)
    await t.exit_below()
    _m, fired = await t.cross(MORNING_AFTER, ["far_ce"])
    assert fired == 1 and await t.stops() == [("far_ce", "BUY", QTY, D("452.35"))]
    assert await t.open_units() == {"near_ce": QTY}
    ((_title, message),) = await _alerts(db, t.sid)
    print("MESSAGE", message)
    assert message.endswith(f"Only the legs still trading were exited. {WAITING} An expired leg was cover for "
                            f"{FAR_CE}, which you sold; this exit closed that sold leg too.")


async def test_the_live_sold_leg_is_closed_before_the_live_bought_leg(db):
    t = await _trade(db, [("far_pe", "BUY", "80.00"), ("far_ce", "SELL", "282.70"), ("near_ce", "BUY", "194.40")])
    await t.exit_below()
    await t.cross(MORNING_AFTER, ["far_ce", "far_pe"])
    assert [(n, s) for n, s, *_ in await t.stops()] == [("far_ce", "BUY"), ("far_pe", "SELL")]


async def test_a_live_sold_leg_without_a_price_holds_the_whole_exit_so_no_bought_leg_leaves_it_bare(db):
    t = await _trade(db, [("far_pe", "BUY", "80.00"), ("far_ce", "SELL", "282.70"), ("near_ce", "BUY", "194.40")])
    tid = await t.exit_below()
    _m, fired = await t.cross(MORNING_AFTER, ["far_pe"])  # the live sold call has no price
    assert fired == 0 and await t.stops() == [] and await _trigger_state(db, tid) == (False, False)
    (message,) = await _not_run(db, t.sid)
    assert f"{FAR_CE} has no live price" in message


@pytest.mark.parametrize(("quoted", "fires"), [(["far_ce"], 0), (["far_ce", "near_ce"], 1)])
async def test_on_the_expiry_day_before_the_close_the_leg_is_a_live_leg_as_before(db, quoted, fires):
    t = await _trade(db, _strategy_51())
    await t.exit_below()
    _m, fired = await t.cross(EXPIRY_DAY, quoted)
    assert fired == fires
    if fires:
        assert await t.open_units() == {}
        assert all("expired" not in m for _t, m in await _alerts(db, t.sid))
    else:
        assert await t.stops() == []
        (message,) = await _not_run(db, t.sid)
        assert f"{NEAR_CE} has no live price" in message


async def test_two_expired_legs_are_both_named_and_both_stay_open(db):
    t = await _trade(db, [*_strategy_51(), ("near_pe", "SELL", "90.00")])
    await t.exit_below()
    _m, fired = await t.cross(MORNING_AFTER, ["far_ce"])
    assert fired == 1 and await t.open_units() == {"near_ce": -QTY, "near_pe": -QTY}
    ((_title, message),) = await _alerts(db, t.sid)
    print("MESSAGE", message)
    assert "have expired: settlement price not available. They stay open here until" in message
    assert NEAR_CE in message and "NIFTY 3 Nov 22550 PE" in message


async def test_all_legs_expired_places_nothing_and_says_so_once_a_day(db):
    t = await _trade(db, [("near_ce", "SELL", "194.40"), ("near_ce_up", "BUY", "120.00")])
    tid = await t.exit_below()
    monitor, fired = await t.cross(MORNING_AFTER, [])
    t.market.tick(INDEX, "22790.00")
    assert fired + await monitor.step() == 0
    assert await t.stops() == [] and await _trigger_state(db, tid) == (False, False)
    (message,) = await _all_expired(db, t.sid)
    print("MESSAGE", message)
    assert message.startswith("Your exit at 22,850.00 did not run: nothing it covers is still trading. ")
    assert message.endswith("You can cancel the exit.") and "not listed" not in message


async def test_an_expired_leg_dropped_from_the_instrument_list_is_expired_not_unlisted(db):
    """The morning after, the instrument list no longer has the 3 Nov contract: it reads "retired" or "delisted"."""
    t = await _trade(db, _strategy_51())
    await db.execute(text(_DELIST_SQL), {"id": t.ids["near_ce"]})
    await t.exit_below()
    _m, fired = await t.cross(MORNING_AFTER, ["far_ce"])
    assert fired == 1 and await t.stops() == [("far_ce", "SELL", QTY, D("452.35"))]
    assert await _not_listed(db, t.sid) == []


async def test_a_contract_unlisted_before_its_expiry_keeps_the_old_message_and_blocks(db):
    t = await _trade(db, _strategy_51())
    await db.execute(text(_DELIST_SQL), {"id": t.ids["far_ce"]})
    await t.exit_below()
    _m, fired = await t.cross(EXPIRY_DAY, ["near_ce"])
    assert fired == 0 and await t.stops() == []
    (message,) = await _not_listed(db, t.sid)
    assert "will not run while the contract is not listed" in message and FAR_CE in message


async def test_a_leg_stop_on_an_expired_leg_never_fires(db):
    t = await _trade(db, _strategy_51())
    await triggers.add(db, t.sid, triggers.NewTrigger("leg_stop", "above", D("300.00"), contract_id=t.ids["near_ce"]))
    _m, fired = await t.cross(MORNING_AFTER, ["far_ce", "near_ce"])  # a stale feed still quoting it
    assert fired == 0 and await t.stops() == []


# ---- a position typed in from the user's broker (held) ---------------------------------------------------------------
async def test_a_held_position_records_the_exit_for_the_live_legs_only_and_places_no_order(db):
    t = await _trade(db, COVER_EXPIRED, held=True)
    tid = await t.exit_below()
    monitor, fired = await t.cross(MORNING_AFTER, ["far_ce"])
    assert fired == 1 and await t.stops() == [] and await _records(db, t.sid) == [("stop_fired", tid)]
    assert await t.open_units() == {"near_ce": QTY, "far_ce": -QTY}  # nothing is sent, the book is the user's
    ((_title, message),) = await _alerts(db, t.sid)
    print("MESSAGE", message)
    assert f"This exit covers only the legs still trading. {WAITING}" in message
    assert (f"An expired leg was cover for {FAR_CE}, which you sold; that sold leg now has units with no cover and is "
            "among the legs of this exit.") in message
    legs = (await db.execute(text("SELECT legs::text FROM public.real_action_records WHERE strategy_id = :s"),
                             {"s": t.sid})).scalar_one()
    assert str(t.ids["far_ce"]) in legs and str(t.ids["near_ce"]) not in legs
    t.market.tick(INDEX, "22780.00")
    assert await monitor.step() == 0 and len(await _records(db, t.sid)) == 1


async def test_a_held_position_with_every_leg_expired_records_nothing(db):
    t = await _trade(db, [("near_ce", "SELL", "194.40")], held=True)
    tid = await t.exit_below()
    _m, fired = await t.cross(MORNING_AFTER, [])
    assert fired == 0 and await _records(db, t.sid) == [] and await _trigger_state(db, tid) == (False, False)
    assert "nothing it covers is still trading" in (await _all_expired(db, t.sid))[0]


# ---- the review of ADR-362 ------------------------------------------------------------------------------------------
async def _message(db, legs, quoted, extra=()) -> str:
    """The one message of an index exit on ``legs`` the morning after; ``extra``: (name, side) of one more lot."""
    t = await _trade(db, legs)
    for name, side in extra:
        await paper_store.place(db, t.stored.user_ref, t.sid, [
            paper_store.NewOrder(t.ids[name], side, QTY, D("100.00"), "open", OPENED)])
    await t.exit_below()
    _m, fired = await t.cross(MORNING_AFTER, quoted)
    assert fired == 1
    ((_title, message),) = await _alerts(db, t.sid)
    return message


async def test_a_sold_leg_a_live_bought_leg_still_covers_is_not_named(db):
    """F1: bought 3 Nov 22550 CE expired, bought 9 Nov 22550 CE, sold 9 Nov 22700 CE, 65 each: all covered."""
    message = await _message(db, [("near_ce", "BUY", "194.40"), ("far_ce", "BUY", "282.70"),
                                  ("far_ce_up", "SELL", "150.00")], ["far_ce", "far_ce_up"])
    assert message.endswith(f"Only the legs still trading were exited. {WAITING}")


async def test_a_sold_leg_with_some_units_left_without_cover_is_named(db):
    """130 units of 9 Nov 22700 CE sold, 65 bought on 9 Nov: 65 units had only the expired leg."""
    message = await _message(db, [("near_ce", "BUY", "194.40"), ("far_ce", "BUY", "282.70"),
                                  ("far_ce_up", "SELL", "150.00")], ["far_ce", "far_ce_up"], [("far_ce_up", "SELL")])
    assert message.endswith(f"An expired leg was cover for {FAR_CE_UP}, which you sold; this exit closed that sold leg "
                            "too.")


async def test_two_sold_legs_left_without_cover_are_named_in_the_plural(db):
    message = await _message(db, [("near_ce", "BUY", "194.40"), ("far_ce", "SELL", "282.70"),
                                  ("far_ce_up", "SELL", "150.00")], ["far_ce", "far_ce_up"])
    named = message.split("An expired leg was cover for ")[1]
    assert named in {f"{a}, {b}, which you sold; this exit closed those sold legs too."
                     for a, b in ((FAR_CE, FAR_CE_UP), (FAR_CE_UP, FAR_CE))}


async def test_an_expired_bought_leg_that_covered_an_expired_sold_leg_covered_no_live_one(db):
    message = await _message(db, [("near_ce", "BUY", "194.40"), ("near_ce_up", "SELL", "120.00"),
                                  ("far_ce_up", "SELL", "150.00")], ["far_ce_up"])
    assert "cover" not in message


@pytest.mark.parametrize("held", [False, True])
@pytest.mark.parametrize("ended", ["fired", "cancelled"])
@pytest.mark.parametrize("legs", [[("near_ce", "BUY", "194.40")], _strategy_51()], ids=["all-expired", "no-price"])
async def test_an_exit_already_fired_or_cancelled_elsewhere_is_told_nothing(db, legs, ended, held):
    """F2: this process still holds the exit in its list; another one ended it after the last read of the list."""
    t = await _trade(db, legs, held=held)
    tid = await t.exit_below()
    t.market = market = Market(MORNING_AFTER)
    monitor = _monitor(db, market)
    await monitor.step()
    market.tick(INDEX, "22900.00")
    await monitor.step()
    (watch,) = [w for w in monitor._exits if w.armed.trigger.id == tid]
    if ended == "fired":
        assert await triggers.claim_fire(db, tid)
    else:
        assert await triggers.cancel(db, t.sid, tid) == [tid]
    done = await monitor._fire(watch, paper.Price("NIFTY", paper.LIVE, D("22800.00"), MORNING_AFTER), MORNING_AFTER)
    assert done == {"cancelled": {tid}, "fired": set()}  # never watched again
    assert await _all_expired(db, t.sid) == [] and await _not_run(db, t.sid) == []


async def test_a_leg_settled_just_before_the_exit_is_not_said_to_wait(db, monkeypatch):
    """F7: the settlement job books the 3 Nov leg between the exit's first look at the book and its lock."""
    t = await _trade(db, _strategy_51())
    await t.exit_below()

    async def read(underlying, expiry):
        return CLOSE if (underlying, expiry) == ("NIFTY", NEAR) else None
    index_at_fire = PaperMonitor._index_at_fire

    async def settled_meanwhile(self, *args):
        await paper_settlement.settle_expired(db, MORNING_AFTER, read)
        return await index_at_fire(self, *args)
    monkeypatch.setattr(PaperMonitor, "_index_at_fire", settled_meanwhile)
    _m, fired = await t.cross(MORNING_AFTER, ["far_ce"])
    assert fired == 1 and await t.open_units() == {}
    ((_title, message),) = await _alerts(db, t.sid)
    assert "expired" not in message and "still trading" not in message


async def test_an_alert_closed_by_a_settlement_is_not_answered_before_it_was_shown(db):
    """F8: the settle order is dated 3 Nov 15:30; the alert was shown on 4 Nov 10:00."""
    t = await _trade(db, [("near_ce", "SELL", "194.40")])
    tid = await t.exit_below()
    await aa.raise_stop_reached(db, t.stored.user_ref, t.sid, tid, "stop_fired_note_real", {
        "body": render_explanation("paper_contract_of_this_trade")}, at=MORNING_AFTER, restore={
            "body": ("paper_contract_of_this_trade",)})

    async def read(_u, _e):
        return CLOSE
    await paper_settlement.settle_expired(db, MORNING_AFTER, read)
    shown, answered, outcome = (await db.execute(text(
        "SELECT shown_at, answered_at, outcome FROM public.adjustment_suggestions WHERE strategy_id = :s "
        "AND kind = 'real_stop_fired'"), {"s": t.sid})).one()
    assert (shown, answered, outcome) == (MORNING_AFTER, MORNING_AFTER, "lapsed")

"""GC-ICGUIDE g10 (audit C9; ADR-255; REQ-109 AC-1): the plan's most adjustments is enforced when paper orders are
SAVED, not only when approaches are offered. Real PostgreSQL, every test rolled back.

Adjustment 1 and 2 are seeded at earlier times (one exit each: a partial or full exit counts, ADR-255); the third is
posted through the route. The route's clock is fixed, so it differs from the seeded times.
"""
from __future__ import annotations

import copy
import dataclasses
import datetime
from decimal import Decimal
from http import HTTPStatus

import pytest
from ofo_app import paper_limit, paper_store, playbook_store
from ofo_app.routes.adjustment import get_tracked_reader
from sqlalchemy import text
from test_strategy_store import _client
from test_strategy_tracking import _setup

D = Decimal
T0 = datetime.datetime(2026, 10, 1, 4, 0, tzinfo=datetime.UTC)
ENTRY = [("SELL", "100.00"), ("BUY", "80.00"), ("SELL", "60.00"), ("BUY", "40.00")]


@pytest.fixture
async def db(app_engine):
    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            yield conn
        finally:
            await outer.rollback()


def _new(cid: int, side: str, price: str, kind: str, at: datetime.datetime) -> paper_store.NewOrder:
    return paper_store.NewOrder(cid, side, 65, D(price), kind, at)


def _post(cid: int, side: str, price: str = "50.00") -> dict:
    return {"contract_id": cid, "side": side, "quantity": 65, "price": price, "kind": "exit"}


def _open(cid: int, side: str) -> dict:
    return {"contract_id": cid, "side": side, "quantity": 65, "price": "50.00", "kind": "open"}


async def _book(db, *, max_adjustments: int | None, adjustments: int = 2):
    """A condor with its entry and ``adjustments`` one-leg exits already stored, and a plan with the given maximum."""
    app, stored, *_ = await _setup(db)
    ids = stored.saved.contract_ids
    await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[i], s, p, "open", T0)
                                                             for i, (s, p) in enumerate(ENTRY)])
    for n in range(adjustments):
        side = "BUY" if ENTRY[n][0] == "SELL" else "SELL"
        await paper_store.place(db, stored.user_ref, stored.id,
                                [_new(ids[n], side, "50.00", "exit", T0 + datetime.timedelta(hours=n + 1))])
    if max_adjustments is not None:
        system = await playbook_store.active_for(db, stored.user_ref, "ic")
        body = copy.deepcopy(system.body)
        body["guards"]["max_adjustments"] = max_adjustments
        await playbook_store.accept_plan(db, stored.user_ref, stored.id, system.id, body)
    return app, stored, ids


async def _count(db, strategy_id: int) -> int:
    return int((await db.execute(text("SELECT count(*) FROM public.paper_orders WHERE strategy_id = :i"),
                                 {"i": strategy_id})).scalar_one())


async def test_a_third_adjustment_is_refused_when_the_plans_maximum_is_two(db):
    app, stored, ids = await _book(db, max_adjustments=2)
    before = await _count(db, stored.id)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [_open(ids[0], "SELL")]})
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "plan maximum of 2 reached" in reply.text
    assert await _count(db, stored.id) == before


async def test_a_second_adjustment_within_the_maximum_is_accepted(db):
    app, stored, ids = await _book(db, max_adjustments=2, adjustments=1)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [_post(ids[1], "SELL")]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text


async def test_a_full_exit_of_the_whole_strategy_is_always_allowed(db):
    app, stored, ids = await _book(db, max_adjustments=2)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders",
                             json={"orders": [_post(ids[2], "BUY"), _post(ids[3], "SELL")]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text


async def test_the_entry_batch_is_not_an_adjustment(db):
    app, stored, *_ = await _setup(db)
    ids = stored.saved.contract_ids
    body = {"orders": [{"contract_id": ids[i], "side": s, "quantity": 65, "price": p, "kind": "open"}
                       for i, (s, p) in enumerate(ENTRY)]}
    system = await playbook_store.active_for(db, stored.user_ref, "ic")
    plan = copy.deepcopy(system.body)
    plan["guards"]["max_adjustments"] = 0
    await playbook_store.accept_plan(db, stored.user_ref, stored.id, system.id, plan)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json=body)
    assert reply.status_code == HTTPStatus.CREATED, reply.text


def _break_the_plan_read(monkeypatch) -> None:
    async def broken(*_a, **_k):
        raise RuntimeError("store down")
    monkeypatch.setattr(paper_limit, "_plan_body", broken)


def _break_the_history_read(monkeypatch) -> None:
    from ofo_app import adjustment_readers  # noqa: PLC0415 - it imports the route layer
    monkeypatch.setattr(adjustment_readers, "history_count", lambda *_a: None)


UNREAD = [_break_the_plan_read, _break_the_history_read]


@pytest.mark.parametrize("break_read", UNREAD)
@pytest.mark.parametrize("batch", ["open", "exit and open"])
async def test_an_unreadable_plan_or_history_refuses_an_opening_batch_by_name(db, monkeypatch, break_read, batch):
    app, stored, ids = await _book(db, max_adjustments=2)
    orders = [_open(ids[0], "SELL")] if batch == "open" else [_post(ids[2], "BUY"), _open(ids[0], "SELL")]
    break_read(monkeypatch)
    before = await _count(db, stored.id)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": orders})
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "could not be read" in reply.text
    assert await _count(db, stored.id) == before


@pytest.mark.parametrize("break_read", UNREAD)
async def test_an_unreadable_plan_or_history_never_refuses_a_partial_exit(db, monkeypatch, break_read):
    """#938: a batch of reducing orders only cuts risk; nothing the limit reads can refuse it."""
    app, stored, ids = await _book(db, max_adjustments=2)
    break_read(monkeypatch)
    before = await _count(db, stored.id)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [_post(ids[2], "BUY")]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert await _count(db, stored.id) == before + 1


@pytest.mark.parametrize("break_read", UNREAD)
async def test_an_unreadable_plan_or_history_never_refuses_a_one_leg_tracking_exit(db, monkeypatch, break_read):
    app, stored, _ids = await _book(db, max_adjustments=2)
    break_read(monkeypatch)
    before = await _count(db, stored.id)
    async with _client(app) as c:
        reply = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [2]})
    assert reply.status_code == HTTPStatus.OK, reply.text
    assert await _count(db, stored.id) == before + 1


def _fail_the_plan_sql(monkeypatch, app, db) -> None:
    monkeypatch.setattr(playbook_store, "_SELECT_PLAN", text(
        "SELECT * FROM public.no_such_table WHERE a = :strategy_id AND b = :user_ref"))


def _fail_the_position_sql(monkeypatch, app, db) -> None:
    async def reader(*_a):
        await db.execute(text("SELECT * FROM public.no_such_table"))
    app.dependency_overrides[get_tracked_reader] = lambda: reader


@pytest.mark.parametrize("fail_sql", [_fail_the_plan_sql, _fail_the_position_sql])
@pytest.mark.parametrize("door", ["orders", "tracking exit"])
async def test_a_failing_sql_read_never_refuses_a_partial_exit(db, monkeypatch, door, fail_sql):
    """A failed statement aborts the transaction: a read the exit does not need must never run before its write."""
    app, stored, ids = await _book(db, max_adjustments=2)
    fail_sql(monkeypatch, app, db)
    before = await _count(db, stored.id)
    async with _client(app) as c:
        if door == "orders":
            reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [_post(ids[2], "BUY")]})
        else:
            reply = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [2]})
    assert reply.status_code == (HTTPStatus.CREATED if door == "orders" else HTTPStatus.OK), reply.text
    assert await _count(db, stored.id) == before + 1


# the two legs that add risk here: the bought put is sold (the sold put is left uncovered), and a new call is sold
@pytest.mark.parametrize("order", [lambda ids: _post(ids[3], "SELL"), lambda ids: _open(ids[0], "SELL")])
async def test_a_plan_that_cannot_be_read_refuses_the_adjustment_by_name(db, monkeypatch, order):
    app, stored, ids = await _book(db, max_adjustments=2)
    _break_the_plan_read(monkeypatch)
    before = await _count(db, stored.id)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [order(ids)]})
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "could not be read" in reply.text
    assert await _count(db, stored.id) == before


@pytest.mark.parametrize("uncovered", [False, True])
async def test_a_plan_that_cannot_be_read_never_refuses_a_buy_back_or_a_cover(db, monkeypatch, uncovered):
    """ADR-358: the sold put is bought back, or (its bought put already sold) a bought put covers it again."""
    app, stored, ids = await _book(db, max_adjustments=2)
    if uncovered:
        await paper_store.place(db, stored.user_ref, stored.id,
                                [_new(ids[3], "SELL", "50.00", "exit", T0 + datetime.timedelta(hours=3))])
    _break_the_plan_read(monkeypatch)
    before = await _count(db, stored.id)
    order = _open(ids[3], "BUY") if uncovered else _post(ids[2], "BUY")
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [order]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert await _count(db, stored.id) == before + 1


async def test_no_plan_uses_the_playbook_default_the_plan_sheet_prefills(db, monkeypatch):
    """No plan of its own: the type's active playbook gives the maximum (lowered to 2 here); the third is refused."""
    app, stored, ids = await _book(db, max_adjustments=None)
    system = await playbook_store.active_for(db, stored.user_ref, "ic")
    body = copy.deepcopy(system.body)
    body["guards"]["max_adjustments"] = 2

    async def default_body(*_a, **_k):
        return body
    monkeypatch.setattr(paper_limit, "_plan_body", default_body)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [_open(ids[0], "SELL")]})
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "plan maximum of 2 reached" in reply.text


async def test_a_plan_with_no_maximum_does_not_limit(db, monkeypatch):
    app, stored, ids = await _book(db, max_adjustments=None)

    async def no_max(*_a, **_k):
        return {"guards": {}}
    monkeypatch.setattr(paper_limit, "_plan_body", no_max)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [_post(ids[2], "BUY")]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text


async def test_no_plan_no_limit_applies_to_a_manual_order(db):
    """ADR-330 (11), plan question Q7: a condor with no plan of its own has no maximum, though its type's active
    playbook has one (2): the third adjustment is stored (was: refused by the playbook's maximum)."""
    app, stored, ids = await _condor(db, adjustments=2, plan=False)
    before = await _count(db, stored.id)
    reply = await _post_orders(app, stored.id, [_leg(ids[0], "SELL", "open", 65)])
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert await _count(db, stored.id) == before + 1


@pytest.fixture
def only_the_condor_is_limited(monkeypatch):
    """No plan of its own: the active playbook of the position's type gives the maximum. The system condor playbook
    keeps its maximum (2); every other type gets 99, so a wrong type read after the batch shows as an allowed save."""
    real = playbook_store.active_for

    async def active_for(conn, user_ref, strategy_type):
        found = await real(conn, user_ref, strategy_type)
        if strategy_type == "ic":
            return found
        guards = {**found.body["guards"], "max_adjustments": 99}
        return dataclasses.replace(found, body={**found.body, "guards": guards})
    monkeypatch.setattr(playbook_store, "active_for", active_for)


async def _condor(db, adjustments: int, *, plan: bool = True):
    """A four-leg condor that has used ``adjustments``: each takes the first leg out and puts it back in one batch, so
    the four legs stay open. ADR-330 (11): only the strategy's own plan sets a maximum, so ``plan`` (default) saves one
    copied from the system condor playbook (maximum 2); ``plan=False`` leaves the strategy with no plan."""
    app, stored, *_ = await _setup(db)
    ids = stored.saved.contract_ids
    await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[i], s, p, "open", T0)
                                                             for i, (s, p) in enumerate(ENTRY)])
    for n in range(adjustments):
        at = T0 + datetime.timedelta(hours=n + 1)
        await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[0], "BUY", "50.00", "exit", at),
                                                                 _new(ids[0], "SELL", "50.00", "open", at)])
    if plan:
        system = await playbook_store.active_for(db, stored.user_ref, "ic")
        await playbook_store.accept_plan(db, stored.user_ref, stored.id, system.id)
    return app, stored, ids


async def test_the_limit_judges_the_condor_as_it_was_before_the_batch(db, only_the_condor_is_limited):
    """The batch takes the call spread out and buys its wing again; judged AFTER it the position is no condor.
    Judged before it, the position is the condor that has used its two adjustments, so the third is refused."""
    app, stored, ids = await _condor(db, adjustments=2)
    before = await _count(db, stored.id)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders",
                             json={"orders": [_post(ids[0], "BUY"), _post(ids[1], "SELL"), _open(ids[1], "BUY")]})
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "plan maximum of 2 reached" in reply.text
    assert await _count(db, stored.id) == before


async def test_the_tracking_exit_judges_the_condor_as_it_was_before_the_batch(db, only_the_condor_is_limited):
    app, stored, _ids = await _condor(db, adjustments=2)
    before = await _count(db, stored.id)
    async with _client(app) as c:
        reply = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [0, 1]})
    assert reply.status_code == HTTPStatus.OK, reply.text  # exits only: allowed at the maximum (ADR-318 (5))
    assert await _count(db, stored.id) == before + 2


async def test_the_second_adjustment_of_a_condor_is_not_counted_twice(db, only_the_condor_is_limited):
    app, stored, ids = await _condor(db, adjustments=1)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders",
                             json={"orders": [_post(ids[0], "BUY"), _post(ids[1], "SELL")]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text


# D-04 / ADR-318 (5): at or over the plan maximum a basket that only closes or reduces open legs is accepted; a basket
# that opens or adds to a leg is refused with the reason the approaches list shows.
def _leg(cid: int, side: str, kind: str, qty: int = 65) -> dict:
    return {"contract_id": cid, "side": side, "quantity": qty, "price": "50.00", "kind": kind}


async def _used(db, strategy_id: int) -> int:
    from ofo_app.adjustment_readers import history_count  # noqa: PLC0415 - it imports the route layer
    return history_count(await paper_store.load(db, strategy_id), lambda _cid: True)


async def _post_orders(app, strategy_id: int, orders: list[dict]):
    async with _client(app) as c:
        return await c.post(f"/paper/strategies/{strategy_id}/orders", json={"orders": orders})


async def test_at_the_maximum_closing_the_tested_spread_is_stored_and_counts(db, only_the_condor_is_limited):
    app, stored, ids = await _condor(db, adjustments=2)
    before, used = await _count(db, stored.id), await _used(db, stored.id)
    reply = await _post_orders(app, stored.id, [_leg(ids[0], "BUY", "exit"), _leg(ids[1], "SELL", "exit")])
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert await _count(db, stored.id) == before + 2
    assert (used, await _used(db, stored.id)) == (2, 3)


async def test_at_the_maximum_a_part_exit_and_a_buy_back_of_one_short_are_stored(db, only_the_condor_is_limited):
    app, stored, ids = await _condor(db, adjustments=2)
    reduce = await _post_orders(app, stored.id, [_leg(ids[0], "BUY", "exit", 30)])
    buy_back = await _post_orders(app, stored.id, [_leg(ids[2], "BUY", "exit")])
    assert (reduce.status_code, buy_back.status_code) == (HTTPStatus.CREATED, HTTPStatus.CREATED), (reduce.text,
                                                                                                    buy_back.text)


async def test_at_the_maximum_a_roll_is_refused_with_the_approaches_reason_and_nothing_is_stored(
        db, only_the_condor_is_limited):
    app, stored, ids = await _condor(db, adjustments=2)
    before = await _count(db, stored.id)
    reply = await _post_orders(app, stored.id, [_leg(ids[0], "BUY", "exit"), _leg(ids[0], "SELL", "open")])
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "plan maximum of 2 reached" in reply.text
    assert await _count(db, stored.id) == before


async def test_at_the_maximum_an_added_leg_is_refused(db, only_the_condor_is_limited):
    app, stored, ids = await _condor(db, adjustments=2)
    before = await _count(db, stored.id)
    reply = await _post_orders(app, stored.id, [_leg(ids[0], "SELL", "open", 65)])
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "plan maximum of 2 reached" in reply.text
    assert await _count(db, stored.id) == before


ADJUSTMENTS_USED = 2  # adjustments counted before the limit test


async def test_at_the_maximum_exit_all_is_stored_and_is_not_an_adjustment(db, only_the_condor_is_limited):
    app, stored, ids = await _condor(db, adjustments=2)
    used = await _used(db, stored.id)
    reply = await _post_orders(app, stored.id, [_leg(ids[0], "BUY", "exit"), _leg(ids[1], "SELL", "exit"),
                                                _leg(ids[2], "BUY", "exit"), _leg(ids[3], "SELL", "exit")])
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert used == ADJUSTMENTS_USED


async def test_a_maximum_of_zero_accepts_a_reduce_and_refuses_an_add(db):
    app, stored, ids = await _book(db, max_adjustments=0, adjustments=0)
    added = await _post_orders(app, stored.id, [_leg(ids[0], "SELL", "open")])
    reduced = await _post_orders(app, stored.id, [_leg(ids[0], "BUY", "exit", 30)])
    assert added.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, added.text
    assert "plan maximum of 0 reached" in added.text
    assert reduced.status_code == HTTPStatus.CREATED, reduced.text


# D-04 (TR-039): the paper book reply says what the save door would refuse, so the screen never offers it


async def _get_book(app, strategy_id: int) -> dict:
    async with _client(app) as c:
        reply = await c.get(f"/paper/strategies/{strategy_id}")
    assert reply.status_code == HTTPStatus.OK, reply.text
    return reply.json()


async def test_the_book_says_the_maximum_is_used_up_and_which_orders_are_still_taken(db):
    app, stored, _ids = await _book(db, max_adjustments=2)
    block = (await _get_book(app, stored.id))["adjustment_block"]
    assert block["message"]["what_happened"] == (
        "These orders open or add to a leg, and there is no room left: plan maximum of 2 reached.")
    assert block["allowed_kinds"] == sorted(paper_store.REDUCING_KINDS)


@pytest.mark.parametrize(("maximum", "adjustments"), [(2, 1), (None, 2)])
async def test_the_book_has_no_block_while_the_save_door_would_take_an_adjustment(db, maximum, adjustments):
    app, stored, _ids = await _book(db, max_adjustments=maximum, adjustments=adjustments)
    assert (await _get_book(app, stored.id))["adjustment_block"] is None


async def test_the_book_says_so_when_the_plans_maximum_cannot_be_read(db, monkeypatch):
    app, stored, _ids = await _book(db, max_adjustments=2)

    async def broken(*_a, **_k):
        raise RuntimeError("store down")
    monkeypatch.setattr(paper_limit, "_plan_body", broken)
    block = (await _get_book(app, stored.id))["adjustment_block"]
    assert "could not be read" in block["message"]["what_happened"]

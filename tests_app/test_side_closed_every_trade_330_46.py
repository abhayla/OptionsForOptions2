"""ADR-330 (46): the side-closed question of points (2)(b) and (33) comes for EVERY trade, with or without a plan, and
stays until answered when the plan is removed later.

Real case (ADR-330 (46), 27 Nov): trade B-P2 had no plan, its call side closed and nothing asked the user. Here: the
ADJ-02 paper iron condor, its call legs exited through the real paper order route, read by the real worker rebuild
(``owner_lister`` + ``DbGateStore``) and shown by GET /api/alerts/active.
"""
from __future__ import annotations

import datetime

import pytest
from _scenario_catalogue import load_library
from ofo_app import actionable_alerts as aa
from ofo_app import background, playbook_store
from ofo_app.adjustment_check import Resolved
from ofo_app.background import IST
from sqlalchemy import text
from test_alert_routes import _call
from test_background_worker import (  # noqa: F401 - the fixture is used by name
    _SEED_RUN,
    _worker,
    app_db_url,
    scenario_mode,
    seed_mod,
)

OK, CREATED = 200, 201


async def _seed(engine, monkeypatch, *, plan: bool):
    """ADJ-02 as this test's own strategy; the owner's list is narrowed to it (#663)."""
    from ofo_app import strategy_store  # noqa: PLC0415
    monkeypatch.setenv("OFO_SCENARIO", "ADJ-02")
    scn = scenario_mode.load("ADJ-02")
    await load_library(engine)
    run = next(_SEED_RUN)
    monkeypatch.setattr(seed_mod, "strategy_name", lambda s: f"{seed_mod.NAME_PREFIX}{s} x{run}")
    sid = await seed_mod.seed("ADJ-02")
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE public.adjustment_suggestions SET outcome = 'dismissed', answer = 'continue', "
                                "answered_at = clock_timestamp() WHERE strategy_id = :s AND outcome = 'open'"),
                           {"s": sid})
        if plan:
            system = await playbook_store.active_for(conn, "owner", "ic")
            await playbook_store.accept_plan(conn, "owner", sid, system.id)
    real_list = strategy_store.list_strategies

    async def own(conn, user_ref):
        return [s for s in await real_list(conn, user_ref) if s.id == sid]
    monkeypatch.setattr(strategy_store, "list_strategies", own)
    return sid, scn


async def _exit(sid: int, *types: str) -> None:
    """Exit every open leg of these option types through the real paper order route."""
    status, book = await _call("GET", f"/paper/strategies/{sid}")
    assert status == OK, book
    orders = [{"contract_id": n["contract_id"], "side": "BUY" if n["net_quantity"] < 0 else "SELL",
               "quantity": abs(n["net_quantity"]), "price": "10.00", "kind": "exit"}
              for n in book["positions"] if n["instrument"] in types and n["net_quantity"]]
    assert len(orders) == 2 * len(types), book["positions"]
    status, body = await _call("POST", f"/paper/strategies/{sid}/orders",
                               {"orders": orders, "prices_not_live_confirmed": True})
    assert status == CREATED, body


async def _rebuild(scn) -> None:
    await _worker(scn, scn.clock).rebuild()


async def _asked(sid: int) -> list[dict]:
    status, body = await _call("GET", "/api/alerts/active")
    assert status == OK, body
    return [a for a in body["alerts"] if a["strategy_id"] == sid and a["kind"] == "side_closed"]


def _no_plan(monkeypatch) -> None:
    async def none(*_a, **_k):
        return Resolved("none", None, None, None, False, saved_before_adr247=False)
    monkeypatch.setattr(background.check, "resolve", none)


@pytest.mark.parametrize(("side", "shape"), [("CE", "Bull Put Spread"), ("PE", "Bear Call Spread")])
async def test_a_trade_with_no_plan_is_asked(app_db_url, monkeypatch, side, shape):  # noqa: F811
    sid, scn = await _seed(app_db_url, monkeypatch, plan=False)
    await _rebuild(scn)
    assert await _asked(sid) == []  # nothing closed yet
    await _exit(sid, side)
    await _rebuild(scn)
    await _rebuild(scn)
    (row,) = await _asked(sid)
    assert shape in row["text"]
    assert [x["code"] for x in row["answers"]] == ["add_legs", "confirm_new_shape"]
    assert sid not in [w.strategy_id for w in await background.owner_lister(scn.provider)]  # (11): not watched
    async with app_db_url.connect() as conn:
        kinds = {a.kind for a in await aa.unanswered(conn, "owner") if a.strategy_id == sid}
    assert kinds == {"side_closed"}


async def test_an_answered_question_is_not_asked_again(app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await _seed(app_db_url, monkeypatch, plan=False)
    await _exit(sid, "CE")
    await _rebuild(scn)
    (row,) = await _asked(sid)
    status, body = await _call("POST", f"/api/alerts/{row['id']}/answer", {"answer": "confirm_new_shape"})
    assert status == OK, body
    await _rebuild(scn)
    assert await _asked(sid) == []


async def test_a_trade_with_a_plan_is_asked_once_as_before(app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await _seed(app_db_url, monkeypatch, plan=True)
    await _exit(sid, "CE")
    await _rebuild(scn)
    await _rebuild(scn)
    assert len(await _asked(sid)) == 1
    assert sid in [w.strategy_id for w in await background.owner_lister(scn.provider)]


async def test_removing_the_plan_keeps_the_question_and_closes_the_plan_rule_alert(app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await _seed(app_db_url, monkeypatch, plan=True)
    await _exit(sid, "CE")
    await _rebuild(scn)
    (before,) = await _asked(sid)
    async with app_db_url.begin() as conn:
        rule = await aa.raise_actionable(conn, "owner", sid, "T-07", "plan_profit_target", at=scn.clock(),
                                         value=None, threshold=None, trigger_id="T-07")
    _no_plan(monkeypatch)
    await _rebuild(scn)
    await _rebuild(scn)
    assert [a["id"] for a in await _asked(sid)] == [before["id"]]
    async with app_db_url.connect() as conn:
        (gone,) = [a for a in await aa.history(conn, "owner") if a.id == rule.id]
    assert (gone.answer, gone.closed_reason) == ("closed_by_system", "not_monitored")


async def test_a_closed_trade_is_not_asked(app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await _seed(app_db_url, monkeypatch, plan=False)
    await _exit(sid, "CE", "PE")
    await _rebuild(scn)
    assert await _asked(sid) == []


async def test_the_question_leaves_when_the_trade_closes(app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await _seed(app_db_url, monkeypatch, plan=False)
    await _exit(sid, "CE")
    await _rebuild(scn)
    assert len(await _asked(sid)) == 1
    await _exit(sid, "PE")
    await _rebuild(scn)
    assert await _asked(sid) == []


async def test_another_users_trade_is_not_asked(app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await _seed(app_db_url, monkeypatch, plan=False)
    await _exit(sid, "CE")
    with monkeypatch.context() as other:  # this worker's user is someone else: the trade is not theirs
        other.setattr("ofo_app.live_market.OWNER_REF", "someone-else")
        await _rebuild(scn)
    assert await _asked(sid) == []
    async with app_db_url.connect() as conn:
        count = (await conn.execute(text("SELECT count(*) FROM public.adjustment_suggestions WHERE strategy_id = :s "
                                         "AND kind = 'side_closed'"), {"s": sid})).scalar_one()
    assert count == 0


@pytest.mark.parametrize("plan", [False, True])
async def test_past_expiry_the_closed_question_is_not_raised_again(app_db_url, monkeypatch, plan):  # noqa: F811
    """Past expiry, before settlement: the expiry lapse closes the question, so the re-list must not raise it anew."""
    sid, scn = await _seed(app_db_url, monkeypatch, plan=plan)
    await _exit(sid, "CE")
    expiry = max(x.expiry for w in await _listed(scn) if w.strategy_id == sid for x in w.tracked.position.legs)

    def at(day):
        return lambda: datetime.datetime.combine(day, datetime.time(9), tzinfo=IST)

    async def rows() -> list[str]:
        async with app_db_url.connect() as conn:
            found = await conn.execute(text("SELECT outcome FROM public.adjustment_suggestions WHERE strategy_id = :s "
                                            "AND kind = 'side_closed'"), {"s": sid})
            return [r.outcome for r in found]

    await _worker(scn, at(expiry)).rebuild()  # on the expiry day itself it is still asked
    assert await rows() == ["open"]
    later = _worker(scn, at(expiry + datetime.timedelta(days=1)))
    for _ in range(6):
        await later.rebuild()
    assert len(await rows()) == 1 and await _asked(sid) == []


async def _listed(scn) -> list:
    found = await background.owner_lister(scn.provider)
    return [*found, *getattr(found, "unplanned", ())]

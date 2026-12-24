"""Issue #126 (ADR-058): a delisted contract held by a running strategy is never watched as a normal one.

The worker and the Plan watch price a leg from the provider's instrument list by (type, strike, expiry). That list is
read when the process starts, so a contract delisted afterwards was still priced and judged. Real database, scenario
ADJ-02 (the seeded iron condor); the provider is built BEFORE the delisting, as in a running process.
"""
from __future__ import annotations

import dataclasses

import pytest
import test_adjustment_approaches_route as ar
import test_background_cycle as bc
import test_background_worker as bw
from httpx import ASGITransport, AsyncClient
from ofo.marketdata.spot_source import SpotAnswer
from ofo_app import adjustment_check, background, paper_book
from ofo_app import db as app_db
from ofo_app.adjustment_readers import read_tracked
from ofo_app.routes import plan_watch
from sqlalchemy import text
from test_background_worker import app_db_url  # noqa: F401 - the fixture
from test_plan_watch import _reset_engine, _watch


async def _approaches(strategy_id: int) -> int:
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    _reset_engine()
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://t") as ac:
        r = await ac.post(f"/api/strategies/{strategy_id}/adjustment-approaches", json={})
    await app_db.close_db()
    return r.status_code


async def test_a_leg_delisted_while_the_app_runs_is_flagged_by_the_worker_and_the_plan_watch(
        app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await bw._seeded(app_db_url, monkeypatch)

    async def check() -> tuple[background.Worker, bc.Calls]:
        listed = await background.owner_lister(scn.provider)
        calls = bc.Calls()
        worker = bc._worker(scn.provider, listed, [scn.clock_at], calls)
        await worker.cycle()
        return worker, calls

    worker, calls = await check()  # the control: before the delisting this strategy is watched and priced
    assert [s for s, _ in calls.states] == [sid] and worker.status[sid] is background.MonitoringStatus.ACTIVE
    status, before = await _watch(sid)
    assert status == 200 and any(x["now"] is not None for x in before["lines"]), before  # noqa: PLR2004
    assert await _approaches(sid) == 200  # noqa: PLR2004

    async with app_db_url.connect() as conn:
        held = (await paper_book.load_owned(conn, "owner", sid))[0].order.contract_id
    admin = text("UPDATE public.catalogue_contracts SET delisted = TRUE, currently_listed = FALSE WHERE id = :id")
    async with app_db_url.begin() as conn:
        await conn.execute(admin, {"id": held})
    assert (await read_tracked(sid, None)).contract_gone is True

    worker, calls = await check()
    assert calls.states == [], "the worker judged a delisted contract"
    assert worker.status[sid] is background.MonitoringStatus.PAUSED
    assert worker.paused_reason[sid] is background.PriceState.LEG_MISSING
    read_as_live: list[bool] = []  # what the plan watch decided about the prices: the armed lines take it
    armed = plan_watch._armed_lines

    async def _armed(db, strategy_id, run, reads=None, **kwargs):
        read_as_live.append(run.fresh is not False and run.spot is not None)
        return await armed(db, strategy_id, run, reads, **kwargs)

    monkeypatch.setattr(plan_watch, "_armed_lines", _armed)
    for health in (True, False, None):  # the feed's answer, whatever it is (None: not known)
        monkeypatch.setattr(adjustment_check, "prices_fresh", lambda _ctx, health=health: health)
        status, after = await _watch(sid)
        assert status == 200, after  # noqa: PLR2004
        assert after["lines"] and all(x["now"] is None for x in after["lines"]), (health, after["lines"])
    assert read_as_live == [False, False, False], "a delisted leg was watched as priced live"
    assert await _approaches(sid) == 409, "approaches were built from a delisted leg's listed price"  # noqa: PLR2004


@pytest.mark.parametrize("health", [True, False, None], ids=["fresh", "stale", "unknown"])
def test_the_one_state_function_never_calls_a_gone_contracts_prices_fresh(health):
    """The screen check, the worker and the playbook test all pass through ``state_of``."""
    sc = ar.load("ADJ-02")
    tracked = dataclasses.replace(ar.tracked_of(sc, "stated"), contract_gone=True)
    market = ar.market_of(sc)
    state = adjustment_check.state_of(tracked, market, SpotAnswer(None, None, None), None, None, health,
                                      config=bc.PREFS.approach, user_values=None, strategy_layer=None,
                                      entry_facts=None, resolved=None)
    assert state.prices_fresh is False

"""Issue #126 (ADR-058): a delisted contract held by a running strategy is never watched as a normal one.

The worker and the Plan watch price a leg from the provider's instrument list by (type, strike, expiry). That list is
read when the process starts, so a contract delisted afterwards was still priced and judged. Real database, scenario
ADJ-02 (the seeded iron condor); the provider is built BEFORE the delisting, as in a running process.
"""
from __future__ import annotations

import test_background_cycle as bc
import test_background_worker as bw
from ofo_app import background, paper_book
from ofo_app.adjustment_readers import read_tracked
from sqlalchemy import text
from test_background_worker import app_db_url  # noqa: F401 - the fixture
from test_plan_watch import _watch


async def test_a_leg_delisted_while_the_app_runs_is_flagged_by_the_worker_and_the_plan_watch(  # noqa: F811
        app_db_url, monkeypatch):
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
    status, after = await _watch(sid)
    assert status == 200, after  # noqa: PLR2004
    assert after["lines"] and all(x["now"] is None for x in after["lines"]), after["lines"]

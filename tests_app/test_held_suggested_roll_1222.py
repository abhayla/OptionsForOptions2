"""The journey of a condor "Held at my broker" (tag real) on a path scenario: the REAL worker raises T-01, the suggested
roll (approach A-01) is accepted on the same door a paper trade uses, then every leg is exited. The roll is stored, the
tag stays real, the "Not sent to Zerodha" line is there, nothing leaves the app, the trade closes and no stop stays
armed and no alert stays open. Spec basis: ADR-330 (73), ADR-292 (4)/(5), ADR-281, ADR-330 (3).
The held row is the one the order door writes for a ``held`` block (that door is proven in test_held_entry and
test_real_held_condor_1222); here the seeded scenario condor gets it, because only it has the real suggested roll."""
from __future__ import annotations

import datetime

import pytest
import test_ic_paper_loop_core as core
import test_ic_second_adjustment as ic
from httpx import ASGITransport, AsyncClient
from ofo_app import db as app_db
from ofo_app import held_entry_store, scenario_mode, strategy_store
from test_real_held_condor_1222 import SENT, broker  # noqa: F401 - fixture and the line

OK, CREATED = 200, 201
ENTERED = datetime.datetime(2026, 10, 5, 4, 0, tzinfo=datetime.UTC)


@pytest.fixture
async def held(app_engine, monkeypatch):
    sid = await ic._setup(app_engine, monkeypatch, "C1 held roll")
    async with core._engine().begin() as conn:
        if not await strategy_store.is_held(conn, sid):
            await held_entry_store.record(conn, sid, ENTERED, "Zerodha")
    yield sid
    await app_db.close_db()
    core._reset_engine()
    scenario_mode._loaded.clear()


async def _kind(sid: int) -> str:
    async with core._engine().begin() as conn:
        return (await strategy_store.kinds_of(conn, [sid]))[sid]


async def test_accept_the_suggested_roll_then_exit_all_on_a_held_condor(held, broker):  # noqa: F811
    sid = held
    scn = scenario_mode.load(ic.PATH)
    now = [scn.clock_at]
    worker = ic._worker(scn, now)
    from ofo_app.main import create_app  # noqa: PLC0415 - after the environment above
    scenario_mode._loaded.clear()
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        k1 = await ic._advance_until(worker, now, sid, 0, 0)
        record_id, rule = (await ic._records(sid))[0][:2]
        assert rule == "T-01" and await _kind(sid) == "real"
        entry_net = await core._net(sid)

        picked = await ic._adjust(ac, sid, record_id, k1, ("A-01",))  # accept the suggested roll (201 asserted)
        assert picked == "A-01"
        assert await _kind(sid) == "real"
        rolled_net = await core._net(sid)
        assert rolled_net != entry_net
        actions = [r[0] for r in await core._rows(
            "SELECT action FROM public.real_action_records WHERE strategy_id = :s ORDER BY id", s=sid)]
        assert actions, "the roll is noted: the row carries its Not sent line"
        rows = (await ac.get("/paper/strategies")).json()["strategies"]
        (row,) = [r for r in rows if r["strategy_id"] == sid]
        assert row["position_kind"] == "real" and row["stored_not_sent"] is True
        assert row["record"]["text"].endswith(SENT)

        alerts = (await ac.get("/api/alerts/active")).json()["alerts"]
        for a in (a for a in alerts if a["strategy_id"] == sid):  # never "only Continue" for a real position
            assert "exit" in [x["code"] for x in a["answers"]], a

        orders = [{"contract_id": cid, "side": "SELL" if q > 0 else "BUY", "quantity": abs(q), "price": "1.00",
                   "kind": "exit"} for cid, q in sorted(rolled_net.items(), key=lambda x: x[1]) if q]
        done = await ac.post(f"/paper/strategies/{sid}/orders", json={"orders": orders})
        assert done.status_code == CREATED, done.text
        assert done.json()["stored_not_sent"] is True and done.json()["record"]["text"].endswith(SENT)
        assert not any((await core._net(sid)).values())
        await worker.rebuild()
        await ic._run_frame(worker, now, k1 + 1)

        left = [a for a in (await ac.get("/api/alerts/active")).json()["alerts"] if a["strategy_id"] == sid]
    assert left == []
    (status,) = (await core._rows("SELECT status FROM public.strategies WHERE id = :s", s=sid))[0]
    assert status == "closed"
    assert (await core._rows("SELECT count(*) FROM public.paper_triggers WHERE strategy_id = :s "
                             "AND fired_at IS NULL AND cancelled_at IS NULL", s=sid))[0][0] == 0
    assert await _kind(sid) == "real"
    assert broker.sends == []

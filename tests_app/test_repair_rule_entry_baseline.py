"""The issue-65 repair tool (``scripts/repair_rule_entry_baseline.py``) on a throwaway DB: dry run counts the class and
writes nothing; ``--apply`` turns seen_clear on for exactly the rows NOT true at the real entry; held_at_entry and the
writes nothing; ``--apply`` turns seen_clear on for exactly the rows NOT true at the real entry; held_at_entry and the
row count never change; a second --apply finds the class empty for those rows (re-runnable). Without the stored entry
fill (which holds the entry legs), or on a strategy adjusted / changed since entry, it writes nothing.

Setup: scenario ADJ-02 (iron condor, 23500 CE short), entry facts stored with a spot far from both shorts (T-01 false
at entry), and two stored rows held at entry, not seen clear: T-01 (false at entry -> repaired) and a rule the entry
cannot compute (T-07, P&L: not known at entry -> left, counted; T-03 now has its engine delta at entry).
"""
from __future__ import annotations

import dataclasses
import datetime
import importlib.util
from decimal import Decimal
from pathlib import Path

import test_background_worker as bw
from ofo.adjustment.approaches import EntryFacts
from ofo_app import entry_facts_store, playbook_store
from ofo_app.adjustment_readers import read_tracked
from sqlalchemy import text
from test_background_worker import app_db_url  # noqa: F401 - the fixture

TOOL = Path(__file__).resolve().parents[1] / "scripts" / "repair_rule_entry_baseline.py"
FAR_SPOT = Decimal("23000")  # 500 points under the 23500 CE: T-01 (within 0.5 %) is false at this entry


def _tool():
    found = importlib.util.spec_from_file_location("ofo_repair_rule_entry_baseline", TOOL)
    module = importlib.util.module_from_spec(found)
    found.loader.exec_module(module)  # type: ignore[union-attr]
    return module


async def _rows(conn, sid: int) -> dict:
    rows = (await conn.execute(text("SELECT rule_id, held_at_entry, seen_clear FROM public.adjustment_rule_state "
                                    "WHERE strategy_id = :s AND adjustment_no = 0"), {"s": sid})).all()
    return {r[0]: (r[1], r[2]) for r in rows}


async def test_dry_run_counts_and_apply_repairs_only_rows_false_at_the_real_entry(app_db_url, monkeypatch):  # noqa: F811
    tool = _tool()
    sid, scn = await bw._seeded(app_db_url, monkeypatch)

    async def position_of(strategy_id: int):
        return await read_tracked(strategy_id, None)

    def changed(**position_or_count):
        """The same read with the strategy changed since entry (or not knowable)."""
        async def read(strategy_id: int):
            tracked = await read_tracked(strategy_id, None)
            if "legs" in position_or_count:
                first, *rest = tracked.position.legs
                rolled = dataclasses.replace(first, strike=first.strike + 100)
                return dataclasses.replace(tracked, position=dataclasses.replace(tracked.position,
                                                                                legs=(rolled, *rest)))
            return dataclasses.replace(tracked, **position_or_count)
        return read

    async with app_db_url.begin() as conn:
        await entry_facts_store.record_first(conn, sid, EntryFacts(FAR_SPOT, None, None))
        for rule in ("T-01", "T-07"):
            await playbook_store.put_rule_state(conn, "owner", sid, rule, held_at_entry=True, seen_clear=False)
    async with app_db_url.begin() as conn:  # the entry facts row alone says nothing about the entry legs: refused
        bare = await tool.repair(conn, position_of, apply=True)
        assert {k: v for k, v in bare.items() if v} == {tool.HELD: 2, tool.NO_FACTS: 2}
        assert await _rows(conn, sid) == {"T-01": (True, False), "T-07": (True, False)}
    async with app_db_url.begin() as conn:
        # ADR-283: the fill is stored with the scenario's clock (the facts row's created_at is the DB clock, days past
        # the scenario's expiry: days_left -1 made every rule "no stage")
        legs = (await read_tracked(sid, None)).position.legs
        entry = scn.data["position"]["entry"]
        await entry_facts_store.record_basket(conn, sid, 0, entry_facts_store.BasketFacts(
            datetime.datetime.fromisoformat(entry["clock"]), FAR_SPOT, None,
            {(x.type, x.strike, x.expiry, x.side): x.entry for x in legs}))
    async with app_db_url.begin() as conn:  # adjusted, adjustment count unread, or a leg moved: refused, unwritten
        for read in (changed(adjustments_used=1), changed(adjustments_used=None), changed(legs=True)):
            got = await tool.repair(conn, read, apply=True)
            assert {k: v for k, v in got.items() if v} == {tool.HELD: 2, tool.NOT_ENTRY_LEGS: 2}
        assert await _rows(conn, sid) == {"T-01": (True, False), "T-07": (True, False)}
    async with app_db_url.begin() as conn:
        dry = await tool.repair(conn, position_of, apply=False)
        assert await _rows(conn, sid) == {"T-01": (True, False), "T-07": (True, False)}  # dry run: nothing written
    print(f"REPAIR-DRY {dry}")
    assert {k: v for k, v in dry.items() if v} == {tool.HELD: 2, tool.FALSE_AT_ENTRY: 1, tool.NOT_COMPUTABLE: 1}
    async with app_db_url.begin() as conn:
        applied = await tool.repair(conn, position_of, apply=True)
    assert applied == dry
    async with app_db_url.begin() as conn:
        assert await _rows(conn, sid) == {"T-01": (True, True), "T-07": (True, False)}
        again = await tool.repair(conn, position_of, apply=True)  # a second --apply writes nothing
        assert await _rows(conn, sid) == {"T-01": (True, True), "T-07": (True, False)}
    print(f"REPAIR-AFTER {again}")
    assert {k: v for k, v in again.items() if v} == {tool.HELD: 1, tool.NOT_COMPUTABLE: 1}  # class 2 -> 1

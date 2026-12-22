"""ADR-330 (78) (a) and (d): a paper order is never "Completed"; a running trade with no plan says so.

Spec basis: ADR-330 (78), (11), (53); REQ-112 AC-3. Real case 28 Nov: an opportunity closed as "Completed at" after a
paper order; 4 of 9 running trades had no plan and read "the worker does not list this trade"."""
from __future__ import annotations

import asyncio
import datetime
from types import SimpleNamespace as NS

import pytest
from ofo.timeutil import IST
from ofo_app import monitoring_state as ms
from ofo_app.routes import adjustment_opportunities as opp
from ofo_app.routes import monitoring_status as route

NOW = datetime.datetime(2026, 11, 27, 11, 0, tzinfo=IST)


@pytest.mark.parametrize("stored", ["completed", "partly_completed", "acted_on"])
def test_a_paper_order_reads_acted_on_paper_never_completed(stored):
    s = NS(shown_outcome=stored)
    assert opp.shown_of(s, True) == "acted_on"
    assert opp.outcome_text(s, True) == "Acted on - Paper - not sent to Zerodha"


def test_a_record_of_a_strategy_without_paper_orders_is_unchanged():
    assert opp.shown_of(NS(shown_outcome="completed"), False) == "completed"
    assert opp.shown_of(NS(shown_outcome="dismissed"), True) == "dismissed"


def test_not_listed_and_no_plan_reads_the_no_plan_line():
    found = {1: ms.Entry(1, ms.PAUSED, ms.NOT_LISTED, "", None), 2: ms.Entry(2, ms.PAUSED, ms.NOT_LISTED, "", None),
             3: ms.Entry(3, ms.PAUSED, ms.WORKERS_DOWN, "", None)}
    a, b, c = route.compose(found, [1, 2, 3], NOW, frozenset({1, 3}))
    assert a.reason_text == "No plan: nothing is watched for this strategy"
    assert b.reason_text == "Not being watched: the worker does not list this trade."
    assert c.reason_text != a.reason_text  # a dead worker is the reason shown, plan or not


def test_a_failed_plan_read_claims_nothing(monkeypatch):
    async def boom(*_args):
        raise OSError("down")

    monkeypatch.setattr(route.playbook_store, "plan_for", boom)
    found = {1: ms.Entry(1, ms.PAUSED, ms.NOT_LISTED, "", None)}
    assert asyncio.run(route.unplanned_of(None, "u", found, [1])) == frozenset()


def test_only_ids_the_worker_does_not_list_are_looked_up(monkeypatch):
    asked = []

    async def none(_db, _user, sid):
        asked.append(sid)

    monkeypatch.setattr(route.playbook_store, "plan_for", none)
    found = {1: ms.Entry(1, ms.ACTIVE, "", "", None), 2: ms.Entry(2, ms.PAUSED, ms.NOT_LISTED, "", None)}
    assert asyncio.run(route.unplanned_of(None, "u", found, [1, 2])) == frozenset({2})
    assert asked == [2]

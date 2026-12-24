# ruff: noqa: F811 - the imported fixture is used as a test argument
"""ADR-362 (6) (proposed; REQ-115 AC-4): a trade reads watched only when at least one of its exits can really run now,
the paper monitor's own (an index exit, a leg stop) included, and each one that cannot is named with its reason.

The answer about an index exit or a leg stop is the monitor's own claim (ADR-340), read from the report it writes; the
trade is strategy 51 of ``test_exit_past_expired_leg_362``: its 3 Nov leg has expired, looked at on 4 Nov."""
from __future__ import annotations

import datetime
from types import SimpleNamespace as NS

import pytest
from ofo.adjustment.playbook_eval import Evaluation, Hit, RuleValue
from ofo_app import monitoring_state as ms
from ofo_app import paper_trigger_store as triggers
from ofo_app.routes import plan_watch
from ofo_app.routes.monitoring_status import compose
from test_exit_past_expired_leg_362 import (
    MORNING_AFTER,
    PRICE,
    D,
    _strategy_51,
    _trade,
)
from test_index_exit_watch_fe_1128 import _bus
from test_monitoring_state import _Client, _fresh
from test_paper_monitor import INDEX, Market, _monitor, db  # noqa: F401 - fixture

MONEY = ms.ExitOff("plan.rupee_loss", "adjust_trigger_waiting_settlement")
DAY = ms.ExitOff("T-10b", "adjust_trigger_time_exit_day_passed", (("day", datetime.date(2026, 11, 3)),))
PLAN_SAID = ("Stop loss in rupees: Paused: a leg has expired and its settlement price is not available, so this "
             "trade's P&L is not known. Time exit: Its day, 03 Nov 2026, has passed, so it will not run.")


async def _look(db, monkeypatch, t, quoted, worker=(ms.PAUSED, "waiting_settlement")):
    """The monitor's real pass with a live index and prices for ``quoted``; then what the screens are told."""
    client, market = _Client(), Market(MORNING_AFTER)
    _bus(monkeypatch, client)
    monkeypatch.setattr(market.provider, "held_quote", lambda key, _now: market.provider.quotes.get(key), raising=False)
    monitor = _monitor(db, market)
    await monitor.step()
    for name in quoted:
        market.tick(t.keys[name], PRICE[name])
    market.tick(INDEX, "22900.00")
    await monitor.step()
    market.at = now = MORNING_AFTER + datetime.timedelta(seconds=ms.REFRESH_S + 1)
    for name in quoted:
        market.tick(t.keys[name], PRICE[name])
    market.tick(INDEX, "22900.00")
    await monitor.step()
    state, reason = worker
    client.data[ms.key()] = ms.encode([ms.Entry(t.sid, state, reason, "", now, exits_off=(MONEY, DAY))], now)
    found = await ms.read_states(client, [t.sid], now, heartbeat=_fresh)
    (out,) = compose(found, [t.sid], now)
    print("SAID", out.watch_state, out.reason_text, out.exits_off_text)
    return monitor, market, out


async def test_core_an_index_exit_that_can_run_keeps_the_trade_watched_and_the_others_are_named(db, monkeypatch):
    t = await _trade(db, _strategy_51())
    await t.exit_below()
    monitor, market, out = await _look(db, monkeypatch, t, ["far_ce"])
    assert (out.watch_state, out.exits_off_text) == ("active", f"Cannot run now. {PLAN_SAID}")
    market.tick(INDEX, "22800.00")
    assert await monitor.step() == 1  # it ran, as the words had said


async def test_an_index_exit_that_cannot_run_does_not_make_the_trade_watched(db, monkeypatch):
    t = await _trade(db, _strategy_51())
    await t.exit_below()
    monitor, market, out = await _look(db, monkeypatch, t, [])  # the leg still trading has no price
    assert out.watch_state == "paused"
    assert out.exits_off_text == (
        f"Cannot run now. {PLAN_SAID} Index exit: A leg it would close has no live price.")
    market.tick(INDEX, "22800.00")
    assert await monitor.step() == 0


@pytest.mark.parametrize("priced", [True, False])
async def test_a_leg_stop_on_an_expired_leg_is_no_exit_that_can_run(db, monkeypatch, priced):
    t = await _trade(db, _strategy_51())
    await triggers.add(db, t.sid, triggers.NewTrigger("leg_stop", "above", D("900.00"), contract_id=t.ids["near_ce"]))
    monitor, _market, out = await _look(db, monkeypatch, t, ["far_ce", "near_ce"] if priced else ["far_ce"])
    assert out.watch_state == "paused"  # also while a stale feed still quotes it
    assert out.exits_off_text == f"Cannot run now. {PLAN_SAID} Leg stop: What it would close has expired."
    assert monitor.judged_stops() == frozenset()


async def test_a_leg_stop_on_the_leg_still_trading_keeps_the_trade_watched(db, monkeypatch):
    t = await _trade(db, _strategy_51())
    stop = await triggers.add(db, t.sid, triggers.NewTrigger("leg_stop", "above", D("900.00"),
                                                             contract_id=t.ids["far_ce"]))
    monitor, _market, out = await _look(db, monkeypatch, t, ["far_ce"])
    assert out.watch_state == "active" and monitor.judged_stops() == {stop}


async def test_a_trade_with_no_exit_of_the_monitors_keeps_the_workers_answer(db, monkeypatch):
    t = await _trade(db, _strategy_51())
    *_, out = await _look(db, monkeypatch, t, ["far_ce"])
    assert (out.watch_state, out.reason) == ("paused", "waiting_settlement")
    assert out.exits_off_text == f"Cannot run now. {PLAN_SAID}"


async def test_a_pause_of_everything_gives_its_one_reason_and_no_list(db, monkeypatch):
    t = await _trade(db, _strategy_51())
    await t.exit_below()
    *_, out = await _look(db, monkeypatch, t, ["far_ce"], worker=(ms.PAUSED, "disconnected"))
    assert (out.watch_state, out.reason, out.exits_off_text) == ("paused", "disconnected", None)


@pytest.mark.parametrize("bad", ["x", [["a", 1, []]], [["a", "b", [["day", {"date": "no"}]]]], [["a"]]])
def test_exit_rows_that_cannot_be_read_refuse_the_whole_snapshot(bad):
    import json  # noqa: PLC0415

    body = json.loads(ms.encode([ms.Entry(5, ms.ACTIVE, "", "", MORNING_AFTER, exits_off=(DAY,))], MORNING_AFTER))
    assert ms.decode(json.dumps(body), MORNING_AFTER)[5].exits_off == (DAY,)
    body["strategies"]["5"]["exits_off"] = bad
    assert ms.decode(json.dumps(body), MORNING_AFTER) is None


@pytest.mark.parametrize(("on", "state", "reason"), [
    ("2026-11-03", "not_computable", "Its day, 03 Nov 2026, has passed, so it will not run."),
    ("2026-11-05", "not_computable", "It runs on 05 Nov 2026, not today."), ("2026-11-04", "watching", None)])
def test_the_plan_rows_never_call_a_time_exit_of_another_day_watching(on, state, reason):
    hit = Hit("T-10b", "10:00", "15:15", "ge", False)
    ev = Evaluation(None, None, (), {}, (), None, values=(
        RuleValue("T-10b", "T-10b", "10:00", "15:15", "ge", False, 1, hits=(hit,)),))
    body = {"rules": [{"id": "T-10b", "how": ["any_of", ["T-10b"]]}],
            "guards": {"time_exit": {"at": "15:15", "on": on}}}
    rows = [{"key": "T-10b", "state": "watching", "reason": None}, {"key": "T-02", "state": "watching", "reason": None}]
    got = plan_watch._exits_that_cannot_run(NS(ev=ev, body=body, out=NS(as_of=MORNING_AFTER)), rows)
    assert (got[0]["state"], got[0]["reason"] and got[0]["reason"].what_happened) == (state, reason)
    assert got[1] == rows[1]

"""#692: the Plan watch says when the profit target's max profit is only the value with the index at 0, and its T-03
row says when the delta was taken as 1 (ADR-268 (1)). No number changes. No database."""
from __future__ import annotations

import dataclasses
import types
from decimal import Decimal as D

import t19_support as s
from ofo.adjustment import playbook_eval as pe
from ofo.marketdata.spot_source import SpotAnswer
from ofo_app import adjustment_check as check
from ofo_app.routes import adjustment_check as route
from ofo_app.routes import plan_watch as pw

PLAIN = "Target: profit of 50 % of max profit, before charges"
AT_ZERO = "Target: profit of 50 % of max profit (if the index falls to 0), before charges"
TAKEN = "delta taken as 1: the option trades at intrinsic value"


def _state(legs_of) -> pe.StrategyState:
    sc = s.load("ADJ-02")
    tracked, market, spot = s.inputs(sc)
    tracked = dataclasses.replace(tracked, position=dataclasses.replace(tracked.position, legs=legs_of(tracked)))
    return check.state_of(tracked, market, SpotAnswer(spot, "feed", market.now), None, s.RATES, True, s.body_of(sc),
                          config=s.PREFS.approach, user_values=None, strategy_layer=None, entry_facts=None,
                          resolved=None)


def _lone_bought_put(tracked):
    put = next(x for x in tracked.position.legs if x.type == "PE")
    return (dataclasses.replace(put, side="BUY"),)


def test_the_state_of_a_lone_bought_put_says_max_profit_is_the_value_at_zero() -> None:
    assert _state(_lone_bought_put).max_profit_at_zero is True
    assert _state(lambda t: t.position.legs).max_profit_at_zero is False


def _limit(tid: str, rule: str, threshold: str) -> pe.LimitNow:
    return pe.LimitNow(rule, tid, D(threshold), None, (), None, "checked", None)


def test_the_target_row_says_it_and_keeps_the_number() -> None:
    limits = (_limit("T-07", "T-07", "50"),)
    assert str(route.limits_out(limits)[0]["text"]) == PLAIN
    marked = route.limits_out(limits, max_profit_at_zero=True)[0]
    assert str(marked["text"]) == AT_ZERO
    assert marked["threshold"] == route.limits_out(limits)[0]["threshold"]


def test_a_typed_rupee_target_and_a_stop_are_unchanged() -> None:
    limits = (_limit("rupee.profit", "rupee.profit", "5000"), _limit("T-06", "T-06", "50"))
    plain = [str(x["text"]) for x in route.limits_out(limits)]
    assert [str(x["text"]) for x in route.limits_out(limits, max_profit_at_zero=True)] == plain


def _rule_run(beyond, results=()):
    value = pe.RuleValue("T-03", "T-03", D(1), D("0.35"), "ge", True, beyond=beyond)
    body = {"triggers": {"T-03": {"label": "Short delta at or above", "unit": ""}}}
    out = [types.SimpleNamespace(rule_id=r.rule_id, trigger_id=r.trigger_id, kind="already_true", reason=None)
           for r in results]
    return types.SimpleNamespace(out=types.SimpleNamespace(results=out, limits=[]), body=body,
                                 state=types.SimpleNamespace(pnl=None, max_profit=None),
                                 ev=types.SimpleNamespace(limits=[], results=results,
                                                          values=[] if results else [value]))


def test_the_t03_row_says_the_delta_was_taken_as_1() -> None:
    taken = (pe.DELTA_TAKEN, D(1), D(0))
    for live in (True, False):
        line = pw._plan_lines_all(_rule_run(taken), live=live)[0]
        assert str(line["label"]) == f"Short delta at or above; {TAKEN}"
    assert str(pw._plan_lines_all(_rule_run(None), live=True)[0]["label"]) == "Short delta at or above"


def test_a_t03_row_true_since_tracking_started_says_it_too() -> None:
    held = pe.AlreadyTrue("T-03", "T-03", D(1), D("0.35"), beyond=(pe.DELTA_TAKEN, D(1), D(0)))
    line = pw._plan_lines_all(_rule_run(None, (held,)), live=True)[0]
    assert str(line["label"]) == f"Short delta at or above; {TAKEN}"

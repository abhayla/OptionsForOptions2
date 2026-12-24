"""ADR-371, pure: the split of "or" rules into conditions, and the daily limit in the gate."""
from __future__ import annotations

import datetime
from decimal import Decimal

from ofo.adjustment import alert_gate as gate
from ofo.adjustment import conditions
from ofo.adjustment import stop_lines as sl
from ofo.adjustment.cap_scope import count_capped, grouped
from ofo.adjustment.gate_rows import GateRow, GateRows
from ofo.timeutil import IST

AT = datetime.datetime(2026, 11, 6, 11, 0, tzinfo=IST)
TWO = 2  # two places of the daily limit
PRESET = gate.Preset(datetime.timedelta(minutes=5), datetime.timedelta(minutes=30), Decimal("0.1"), 2,
                     datetime.time(9, 30))


def _body(*rules):
    return {"rules": list(rules)}


def _ids(body, covered=frozenset()):
    return [(r["id"], r.get("any_of") or r.get("all_of")) for r in conditions.split(body, covered)["rules"]]


def test_each_part_of_an_or_rule_is_one_condition_and_an_and_rule_stays_one():
    body = _body({"id": "MIX", "any_of": ["T-10b", "T-06"]}, {"id": "BOTH", "all_of": ["T-01", "T-03"]},
                 {"id": "TWO", "any_of": ["T-06", "T-01"]}, {"id": "T-01", "any_of": ["T-01"]},
                 {"id": "AGAIN", "all_of": ["T-03", "T-01"]})
    assert _ids(body) == [("plan.time_exit", ["T-10b"]), ("cond.T-06", ["T-06"]), ("BOTH", ["T-01", "T-03"]),
                          ("T-01", ["T-01"])]


def test_a_body_with_single_rules_only_is_unchanged():
    body = _body({"id": "T-06", "any_of": ["T-06"]}, {"id": "T-01", "any_of": ["T-01"]})
    assert conditions.split(body) is body


def test_an_open_alert_of_an_or_rule_covers_that_rule_only():
    body = _body({"id": "MIX", "any_of": ["T-10b", "T-06"]}, {"id": "T-06", "any_of": ["T-06"]},
                 {"id": "TWO", "any_of": ["T-06", "T-01"]})
    assert _ids(body, frozenset({"MIX"})) == [("MIX", ["T-10b", "T-06"]), ("T-06", ["T-06"]),
                                              ("cond.T-01", ["T-01"])]


def test_a_covered_or_rule_does_not_hide_a_part_of_another_or_rule():
    body = _body({"id": "MIX", "any_of": ["T-10b", "T-06"]}, {"id": "TWO", "any_of": ["T-06", "T-01"]})
    assert _ids(body, frozenset({"MIX"})) == [("MIX", ["T-10b", "T-06"]), ("cond.T-06", ["T-06"]),
                                              ("cond.T-01", ["T-01"])]
    assert conditions.inherits(body, frozenset({"MIX"}))["cond.T-06"] == ("TWO",)


def test_a_condition_with_a_rule_of_its_own_and_the_time_exit_never_inherit():
    body = _body({"id": "MIX", "any_of": ["T-10b", "T-06", "T-01"]}, {"id": "T-06", "any_of": ["T-06"]},
                 {"id": "AGAIN", "any_of": ["T-06"]})
    assert conditions.inherits(body) == {"cond.T-01": ("MIX",)}


def test_a_condition_inherits_only_when_every_or_rule_naming_it_had_told():
    """Two "or" rules name it and only one has a record: the other would still warn, so nothing is inherited."""
    row = GateRow("MIX", AT, None, dismissed=True, open=False, id=1)
    state = gate.restore(GateRows((row,), 0), AT.date(), {})
    state = gate.inherit(state, {"cond.T-01": ("MIX", "TWO")}, {"cond.T-01"})
    assert state.rule("cond.T-01").record is None


def test_the_restored_counts_leave_plan_exits_out():
    groups = {"cond.T-06": "ADJ", "cond.T-01": "ADJ"}
    exits = frozenset({"cond.T-06"})
    assert grouped(["cond.T-06", "cond.T-01"], groups, stops=exits) == (("ADJ", "cond.T-01", 1),)


def test_an_open_alert_keeps_its_id_when_the_rules_change():
    mix = {"id": "MIX", "any_of": ["T-03", "T-01"]}
    assert _ids(_body(mix, {"id": "r", "any_of": ["T-01"]}), frozenset({"cond.T-01"})) == [
        ("cond.T-03", ["T-03"]), ("cond.T-01", ["T-01"])]
    assert _ids(_body(mix), frozenset({"T-01"})) == [("cond.T-03", ["T-03"]), ("T-01", ["T-01"])]


def test_a_loss_stop_and_time_exit_stay_plan_exits_inside_a_mixed_rule():
    body = _body({"id": "MIX", "any_of": ["T-06", "T-01", "T-10b"]})
    exits = sl.plan_exit_rule_ids(body)
    assert {"cond.T-06", "plan.time_exit"} <= exits and "cond.T-01" not in exits
    assert "cond.T-06" in sl.loss_stop_rule_ids(body) and "cond.T-01" not in sl.loss_stop_rule_ids(body)


def test_an_or_rules_two_alerts_take_one_place_of_the_daily_limit():
    specs = {r: gate.RuleSpec(r, "bool", (), group=g) for r, g in
             (("cond.T-01", "ADJ"), ("cond.T-03", "ADJ"), ("T-05", None))}
    state, opened = gate.initial_state(), []
    state, _ = gate.step(state, now=AT, preset=PRESET, readings={r: (s, True) for r, s in specs.items()})
    state, events = gate.step(state, now=AT + datetime.timedelta(minutes=5), preset=PRESET, readings={})
    opened = [e.rule_id for e in events if isinstance(e, gate.Opened)]
    assert sorted(opened) == ["T-05", "cond.T-01", "cond.T-03"] and state.opened_today == TWO, events


def test_the_stored_count_of_the_day_takes_an_or_rule_once():
    groups = {"cond.T-01": "ADJ", "cond.T-03": "ADJ", "ADJ": "ADJ"}
    assert count_capped(["cond.T-01", "cond.T-03", "T-05"], stops=frozenset(), groups=groups) == TWO
    assert count_capped(["cond.T-01", "cond.T-01", "cond.T-03"], stops=frozenset(), groups=groups) == TWO


def test_an_answered_old_record_keeps_its_parts_quiet_until_they_clear():
    row = GateRow("MIX", AT, None, dismissed=True, open=False, id=1)
    state = gate.restore(GateRows((row,), 0), AT.date(), {})
    state = gate.inherit(state, {"cond.T-01": ("MIX",)}, {"cond.T-01"})
    spec = gate.RuleSpec("cond.T-01", "ge", (Decimal(10), Decimal(20)))
    state, _ = gate.step(state, now=AT + datetime.timedelta(minutes=1), preset=PRESET,
                         readings={"cond.T-01": (spec, Decimal(25))})
    state, events = gate.step(state, now=AT + datetime.timedelta(minutes=6), preset=PRESET, readings={})
    assert events == [], "far past the line, but told before under the old rule"

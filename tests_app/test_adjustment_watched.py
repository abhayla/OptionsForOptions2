# ruff: noqa: PLR2004 - the numbers are the point
"""Item 88 (ADR-350 (2), proposed; Q203 / ADR-019): the check names the rules it looked at that did NOT trigger, each
with the user's effective limit and the actual value, from the SAME evaluation (ADR-008). Pure: the real evaluator on
the real iron condor body, then the route's own builder; no database. The route test is in test_adjustment_check.py."""
from __future__ import annotations

import json
import pathlib
import re
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from ofo.adjustment import level_watch
from ofo.adjustment import playbook_eval as pe
from ofo.errors.explanations import QUIET_RULE_EXCLUDED, QUIET_RULE_TEXT
from ofo_app.routes import adjustment_check as route

SEED = pathlib.Path(__file__).resolve().parent.parent / "backend" / "ofo" / "adjustment" / "system_playbooks.json"


def _body(*ids: str, limit: str = "3", **rule_kind) -> dict:
    rows = json.loads(SEED.read_text(encoding="utf-8"))["playbooks"]
    body = next(r["body"] for r in rows if r["strategy_type"] == "ic")
    body["triggers"]["T-11"] |= {"on": True, "weekly": [limit] * len(body["stages"]["weekly"])}
    body["rules"] = [{"id": i, "any_of": [i]} for i in ids]
    body["day_rules"] = []
    body["situations"] = []
    return body


def _state(now: str, entry: str = "0.10", **over) -> pe.StrategyState:
    base = {"stops": None, "expiry_kind": "weekly", "days_left": 3, "spot": D(25000), "atm_iv": D(now),
            "entry_atm_iv": D(entry), "prices_fresh": True, "hhmm": "11:00"}
    return pe.StrategyState(**{**base, **over})


def _watched(body: dict, state: pe.StrategyState, results=None) -> list[dict]:
    ev = pe.evaluate(body, state, {}, None, gap_until="09:45")
    return route.watched_out(ev, ev.results if results is None else results, body, None, state.expiry)


def _words(rows: list[dict]) -> list[str]:
    return [str(c) for r in rows for c in r["conditions"]]


def test_a_quiet_rule_shows_its_words_the_users_own_limit_and_the_actual_value():
    rows = _watched(_body("T-11", limit="3"), _state("0.129"))
    assert [(r["rule_id"], r["needs_all"]) for r in rows] == [("T-11", False)]
    (line,) = _words(rows)
    assert "now 2.9000 points" in line and "at or above 3.0000" in line and "T-11" not in line
    assert "at or above 5" in _words(_watched(_body("T-11", limit="5"), _state("0.129")))[0]


def test_display_rounding_never_makes_a_quiet_rule_look_triggered():
    (line,) = _words(_watched(_body("T-11"), _state("0.12999999")))  # 2.999999 points: half-up would print 3.0000
    assert "now 2.9999 points; your rule: at or above 3.0000 points" in line


def test_a_fired_rule_a_not_checked_rule_and_a_switched_off_rule_are_not_listed():
    assert _watched(_body("T-11"), _state("0.14")) == []  # 4 points: flagged
    assert _watched(_body("T-11"), _state("0.129", atm_iv=None)) == []  # not checked
    off = _body("T-11")
    off["triggers"]["T-11"]["on"] = False
    assert _watched(off, _state("0.129")) == []
    assert _watched(_body("T-11"), _state("0.129", prices_fresh=False)) == []  # withheld


def test_a_rule_shown_as_fired_from_its_record_is_not_listed_as_quiet():
    body, state = _body("T-11"), _state("0.129")
    held = [pe.Flag("T-11", "T-11", None, D(4), D(3), "ge")]
    assert _watched(body, state, held) == []


def test_an_all_of_rule_is_marked_so_a_met_member_does_not_read_as_triggered():
    body = _body()
    body["rules"] = [{"id": "R-both", "all_of": ["T-11", "T-13"]}]
    rows = _watched(body, _state("0.14", day_open=D(25000), prev_close=D(25000), hhmm="09:20"))
    assert [r["needs_all"] for r in rows] == [True]
    assert len(rows[0]["conditions"]) == 2


def test_a_losing_rupee_profit_target_reads_in_words_without_a_raw_id():
    body = _body()
    body["guards"]["profit_target_rupees"] = "5000"
    body["guards"]["loss_stop_rupees"] = "8000"
    for pnl in (D("-500"), D("700")):
        rows = _watched(body, _state("0.129", pnl=pnl))
        assert len(rows) == 2
        assert not any("plan." in line or "rupee_" in line for line in _words(rows)), _words(rows)


@pytest.mark.parametrize("kind", ["all_of", "any_of"])
def test_a_rule_with_a_member_that_reads_met_but_did_not_fire_is_not_listed(kind):
    body = _body()
    body["guards"]["time_exit"] = {"at": "10:00", "on": "2026-12-23"}  # dated later than the check
    body["rules"] = [{"id": "R-time", kind: ["T-10b", "T-11"]}]
    state = _state("0.14" if kind == "all_of" else "0.129", today=date(2026, 12, 21), expiry=date(2026, 12, 29))
    # ADR-371: each condition of an "or" rule is its own rule, so the quiet IV condition is watched by itself
    # (2.9 points under 3.0) and the time exit that reads met is still left out.
    assert [r["rule_id"] for r in _watched(body, state)] == ([] if kind == "all_of" else ["cond.T-11"])


def test_an_all_of_rule_stays_listed_when_its_met_member_fired_and_the_other_reads_unmet():
    body = _body()
    body["guards"]["time_exit"] = {"at": "12:00", "on": "2026-12-23"}
    body["rules"] = [{"id": "R-time", "all_of": ["T-10b", "T-11"]}]
    rows = _watched(body, _state("0.14", today=date(2026, 12, 21), expiry=date(2026, 12, 29)))
    assert [r["rule_id"] for r in rows] == ["R-time"]


def test_the_typed_rupee_stop_and_target_lines_show_the_rupee_sign():
    body = _body()
    body["guards"] |= {"profit_target_rupees": "5000", "loss_stop_rupees": "8000"}
    assert _words(_watched(body, _state("0.129", pnl=D("-500")))) == [
        "Loss against your plan's loss stop: now ₹500.00; your rule: at or above ₹8,000.00",
        "Profit or loss against your plan's rupee target: now \u2212₹500.00; your rule: at or above ₹5,000.00"]
    body["rules"] = [{"id": "R-mixed", "all_of": ["T-06", "T-11"]}]
    lines = _words(_watched(body, _state("0.129", pnl=D("-500"))))
    assert "Loss against your plan's loss stop: now ₹500.00; your rule: at or above ₹8,000.00" in lines


# ---- F1: a watched rule has its own neutral words, never the fired sentence -------------------------------------
#: fired or instruction words no watched line may carry
EVENT_WORDS = re.compile(r"\b(reach\w*|cross\w*|hit|triggered|prepare\w*|review\w*|close\w*)\b|^exit\b|[TS]-\d\d",
                         re.IGNORECASE)
EXPIRY = date(2026, 12, 24)


def _every_trigger_type() -> set[str]:
    rows = json.loads(SEED.read_text(encoding="utf-8"))["playbooks"]
    return (set(pe._EVALUATORS) | set(pe.sl.STOP_TRIGGERS) | set(pe.sl.RUPEE_RULES) | {pe.sl.CREDIT_RULE, "T-21"}
            | {t for r in rows for t in r["body"]["triggers"]}
            | {pe.situation_rule_id(s) for s in (pe.TRENDING_DAY, pe.BIG_WIN_EARLY)}
            | {f"watch.level.{d}" for d in level_watch.DIRECTIONS}
            | {f"day.{action}" for _when, action in pe.ACTING_DAY_PAIRS})


def test_every_trigger_type_has_quiet_wording_or_an_excluded_reason():
    worded, excluded = set(QUIET_RULE_TEXT), set(QUIET_RULE_EXCLUDED)
    assert not worded & excluded
    assert _every_trigger_type() - worded - excluded == set()
    assert all(reason for _name, reason in QUIET_RULE_EXCLUDED.values())


@pytest.mark.parametrize("key", sorted(QUIET_RULE_TEXT))
def test_no_quiet_line_carries_an_event_claim_or_an_instruction(key):
    trigger = "day.expiry.1430.5" if key == "day.5" else key
    cmps = ("ge",) if QUIET_RULE_TEXT[key][1] == "time" else ("le", "ge", "lt")
    for cmp in cmps:
        value, limit = (D(5), D(3)) if cmp != "ge" else (D(1), D(3))
        if QUIET_RULE_TEXT[key][1] == "time":
            value, limit = "13:30", "14:30"
        hit = pe.Hit(trigger, value, limit, cmp, False)
        figures = route._figures([(SimpleNamespace(rule_id=trigger), (hit,))])
        for cheapest in (None, ("A-28", D(99), 0), ("A-28", D(99), 2)):
            line = route._quiet_line(trigger, hit, None, cheapest, EXPIRY, figures)
            assert line is not None
            assert not EVENT_WORDS.search(str(line)), line


def test_a_trigger_type_with_no_quiet_wording_is_not_listed():
    hit = pe.Hit("T-99", D(1), D(3), "ge", False)
    ev = SimpleNamespace(clear=["R"], values=[pe.RuleValue("R", "T-99", D(1), D(3), "ge", False, hits=(hit,))])
    assert route.watched_out(ev, [], {}, None, EXPIRY) == []


@pytest.mark.parametrize(("time_exit", "expected"), [
    ("14:30", "your plan's time exit is 14:30 on 24 Dec 2026"),
    ({"at": "14:30", "on": "2026-12-23"}, "your plan's time exit is 14:30 on 23 Dec 2026"),
    (None, "clock time is 14:30 on 24 Dec 2026"),
])
def test_a_time_exit_not_yet_due_says_the_time_now_and_the_date_never_reached(time_exit, expected):
    body = _body("T-10b")
    body["triggers"]["T-10b"] |= {"on": True, "weekly": ["14:30"] * len(body["stages"]["weekly"])}
    if time_exit is None:
        body["guards"].pop("time_exit", None)
    else:
        body["guards"]["time_exit"] = time_exit
    today = date(2026, 12, 23) if isinstance(time_exit, dict) else date(2026, 12, 24)
    state = _state("0.129", hhmm="13:30", days_left=(EXPIRY - today).days, today=today, expiry=EXPIRY)
    ev = pe.evaluate(body, state, {}, None, gap_until="09:45")
    (line,) = _words(route.watched_out(ev, ev.results, body, None, EXPIRY))
    assert line.startswith("Time now: 13:30; ") and line.endswith(expected), line
    assert not EVENT_WORDS.search(line), line


def test_one_figure_reads_the_same_in_every_watched_line_and_never_as_met():
    value = D("58.33333333")
    hits = [pe.Hit("T-07", value, D(70), "ge", False), pe.Hit("T-14t", value, D(50), "le", False),
            pe.Hit("sit.S-12", value, D("58.33334"), "ge", False)]
    figures = route._figures([(SimpleNamespace(rule_id=h.trigger_id), (h,)) for h in hits])
    lines = [str(route._quiet_line(h.trigger_id, h, None, None, None, figures)) for h in hits]
    assert len({re.search(r": now (\S+)", x).group(1) for x in lines}) == 1, lines
    assert "58.33333 %" in lines[2] and "58.33334 %" in lines[2], lines


# ---- a member's beyond / side is said in its quiet line too ------------------------------------------------------
def _short(kind: str, strike: str, **over) -> pe.ShortLeg:
    return pe.ShortLeg(D(strike), over.pop("delta", D("0.20")), D(50), kind, **over)


def _all_of(*ids: str) -> dict:
    body = _body()
    body["triggers"]["T-01"] |= {"on": True, "weekly": ["0.5"] * len(body["stages"]["weekly"])}
    body["triggers"]["T-03"] |= {"on": True, "weekly": ["0.5"] * len(body["stages"]["weekly"])}
    body["rules"] = [{"id": "R-mine", "all_of": [*ids, "T-11"]}]
    return body


@pytest.mark.parametrize(("kind", "strike"), [("CE", "24600"), ("PE", "25400")])
def test_a_sold_strike_already_passed_is_said_never_a_zero_distance(kind, strike):
    (line, _) = _words(_watched(_all_of("T-01"), _state("0.129", shorts=(_short(kind, strike),))))
    assert line.startswith("Distance from spot to the nearest sold strike: ")
    said = line.replace(",", "")
    assert f"spot is at or beyond the sold {strike} {kind} by 400 points; your rule: at or below 0.5" in said, line
    assert "now 0" not in line and not EVENT_WORDS.search(line), line


@pytest.mark.parametrize(("kind", "strike", "side"), [("CE", "25100", "call"), ("PE", "24900", "put")])
def test_a_met_distance_line_names_the_side_of_the_nearest_sold_strike(kind, strike, side):
    (line, _) = _words(_watched(_all_of("T-01"), _state("0.129", shorts=(_short(kind, strike),))))
    assert "now 0.4000 %" in line and line.endswith(f"(nearest sold strike: {side} side)"), line
    assert not EVENT_WORDS.search(line), line


def test_a_delta_taken_as_1_is_said_in_the_watched_line():
    shorts = (_short("CE", "24600", delta=D(1), delta_taken=True),)
    (line, _) = _words(_watched(_all_of("T-03"), _state("0.129", shorts=shorts)))
    assert line.endswith("delta taken as 1: the option trades at intrinsic value"), line

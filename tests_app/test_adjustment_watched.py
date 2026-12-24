# ruff: noqa: PLR2004 - the numbers are the point
"""Item 88 (ADR-350 (2), proposed; Q203 / ADR-019): the check names the rules it looked at that did NOT trigger, each
with the user's effective limit and the actual value, from the SAME evaluation (ADR-008). Pure: the real evaluator on
the real iron condor body, then the route's own builder; no database. The route test is in test_adjustment_check.py."""
from __future__ import annotations

import json
import pathlib
from datetime import date
from decimal import Decimal as D

import pytest
from ofo.adjustment import playbook_eval as pe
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
    return route.watched_out(ev, ev.results if results is None else results, body, None)


def _words(rows: list[dict]) -> list[str]:
    return [str(c) for r in rows for c in r["conditions"]]


def test_a_quiet_rule_shows_its_words_the_users_own_limit_and_the_actual_value():
    rows = _watched(_body("T-11", limit="3"), _state("0.129"))
    assert [(r["rule_id"], r["needs_all"]) for r in rows] == [("T-11", False)]
    (line,) = _words(rows)
    assert "2.9000" in line and "(rule 3" in line and "T-11" not in line
    assert "(rule 5" in _words(_watched(_body("T-11", limit="5"), _state("0.129")))[0]


def test_display_rounding_never_makes_a_quiet_rule_look_triggered():
    (line,) = _words(_watched(_body("T-11"), _state("0.12999999")))  # 2.999999 points: half-up would print 3.0000
    assert "2.9999 pts (rule 3.0000 pts)" in line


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
    assert _watched(body, state) == []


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
        "Plan loss stop: ₹500.00 (rule ₹8,000.00)", "Plan rupee target: \u2212₹500.00 (rule ₹5,000.00)"]
    body["rules"] = [{"id": "R-mixed", "all_of": ["T-06", "T-11"]}]
    assert "Plan loss stop: ₹500.00 (rule ₹8,000.00)" in _words(_watched(body, _state("0.129", pnl=D("-500"))))

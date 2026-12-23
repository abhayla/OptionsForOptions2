"""ADR-331 (3): a roll setting that would set the user's own alert off again is found; the defaults are not."""
import json
from decimal import Decimal as D
from pathlib import Path

from ofo.adjustment import roll_check as rc
from ofo.adjustment.approaches import ROLL_ENTRY_DISTANCE, ROLL_MARKET_PERCENT, ROLL_TARGET_DELTA, AlertLines, strictest

BOOKS = json.loads((Path(__file__).resolve().parents[2] / "backend/ofo/adjustment/system_playbooks.json")
                   .read_text(encoding="utf-8"))["playbooks"]
ALERTS = rc.alerts_of([b["body"] for b in BOOKS], D("0.5"))  # every standard playbook, the standard alert distance
PERCENT = {"weekly": D("1.0"), "monthly": D("2.0")}
DELTA = {"weekly": D("0.30"), "monthly": D("0.25")}


def test_the_admin_defaults_conflict_with_no_standard_playbook():
    assert ALERTS.percent == {"weekly": D("0.75"), "monthly": D("1.5")}
    assert ALERTS.delta == {"weekly": D("0.30"), "monthly": D("0.25")}
    for basis in (ROLL_MARKET_PERCENT, ROLL_TARGET_DELTA, ROLL_ENTRY_DISTANCE):
        assert rc.conflicts(basis, PERCENT, DELTA, ALERTS) == []


def test_a_percent_roll_must_be_more_than_the_alert_distance():
    for value in ("0.5", "0.75"):  # the alert fires AT its own distance
        found = rc.conflicts(ROLL_MARKET_PERCENT, {"weekly": D(value)}, DELTA, ALERTS)
        assert [(c.kind, c.value, c.alert) for c in found] == [("weekly", D(value), D("0.75"))]
    assert rc.conflicts(ROLL_MARKET_PERCENT, {"weekly": D("0.8")}, DELTA, ALERTS) == []


def test_a_target_delta_above_the_delta_alert_is_refused_and_equal_is_not():
    found = rc.conflicts(ROLL_TARGET_DELTA, PERCENT, {"weekly": D("0.35")}, ALERTS)
    assert [(c.kind, c.value, c.alert) for c in found] == [("weekly", D("0.35"), D("0.30"))]
    assert rc.conflicts(ROLL_TARGET_DELTA, PERCENT, {"weekly": D("0.30")}, ALERTS) == []


def test_an_alert_that_is_off_or_unreadable_binds_nothing():
    off = {"triggers": {"T-01": {"on": False, "weekly": ["5"]}, "T-03": {"on": True, "weekly": ["x", ""]}}}
    assert rc.alerts_of([off, {}]) == rc.Alerts({"weekly": None, "monthly": None}, {"weekly": None, "monthly": None})


def test_the_strictest_of_two_stages_is_the_one_a_roll_must_clear():
    a, b = AlertLines(D("0.5"), None, D("0.30")), AlertLines(D("2.5"), D(100), D("0.28"))
    assert strictest(a, b) == AlertLines(D("2.5"), D(100), D("0.28"))
    assert strictest(a, AlertLines()) == a

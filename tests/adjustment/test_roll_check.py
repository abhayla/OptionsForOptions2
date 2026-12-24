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
    none = {"weekly": None, "monthly": None}
    assert rc.alerts_of([off, {}]) == rc.Alerts(none, none, none)


def test_the_strictest_of_two_stages_is_the_one_a_roll_must_clear():
    a, b = AlertLines(D("0.5"), None, D("0.30")), AlertLines(D("2.5"), D(100), D("0.28"))
    assert strictest(a, b) == AlertLines(D("2.5"), D(100), D("0.28"))
    assert strictest(a, AlertLines()) == a


def _body(t01b=None, tighten=None) -> dict:
    body = {"triggers": {"T-01": {"on": True, "weekly": ["0.75", "0.5", "0.9"], "monthly": ["1.5"], "cmp": "le"},
                         "T-03": {"on": True, "weekly": ["0.40", "0.35", "0.40"], "monthly": ["0.40"], "cmp": "ge"}},
            "tightened": ["T-01", "T-03"], "day_rules": [],
            "stages": {"weekly": [{"from": 5, "to": 9}, {"from": 2, "to": 4}, {"from": 0, "to": 1}],
                       "monthly": [{"from": 0, "to": None}]}}
    if t01b:
        body["triggers"]["T-01b"] = {"on": True, "weekly": [t01b] * 3, "monthly": [t01b], "cmp": "le"}
    if tighten:
        body["day_rules"] = [{"on": True, "when": "expiry", "at": "13:00", "action": 4,
                              "percent": tighten}]
    return body


def test_a_points_alert_is_compared_at_the_index_level():
    """200 points at 23,400 is 0.86 %: a 0.8 % roll sits inside it, 0.9 % does not; no level, not compared."""
    alerts = rc.alerts_of([_body(t01b="200")], level=D("23400"))
    pick = {"weekly": D("0.8")}
    assert rc.conflicts(ROLL_MARKET_PERCENT, {"weekly": D("0.91")}, {}, alerts) == []
    [found] = rc.conflicts(ROLL_MARKET_PERCENT, {"monthly": D("1.6"), **pick}, {}, alerts)[:1]
    assert (found.kind, found.alert, found.points) == ("weekly", D("0.9"), None)  # the 0.9 % percent alert first
    body = _body(t01b="300")
    [found] = rc.conflicts(ROLL_MARKET_PERCENT, {"weekly": D("1.0")}, {}, rc.alerts_of([body], level=D("23400")))
    assert (found.alert, found.points) == (D("1.29"), D("300"))
    assert rc.conflicts(ROLL_MARKET_PERCENT, {"weekly": D("1.0")}, {}, rc.alerts_of([body])) == []


def test_the_expiry_day_tightening_widens_the_last_stage_alerts():
    """Last weekly stage 0.9 % tightened 20 % fires within 1.08 %: a 1.0 % roll is refused only with the rule on."""
    roll = {"weekly": D("1.0")}
    assert rc.conflicts(ROLL_MARKET_PERCENT, roll, {}, rc.alerts_of([_body()])) == []
    [found] = rc.conflicts(ROLL_MARKET_PERCENT, roll, {}, rc.alerts_of([_body(tighten="20")]))
    assert found.alert == D("1.08")
    delta = {"weekly": D("0.35")}
    assert rc.conflicts(ROLL_TARGET_DELTA, {}, delta, rc.alerts_of([_body()])) == []
    [found] = rc.conflicts(ROLL_TARGET_DELTA, {}, delta, rc.alerts_of([_body(tighten="20")]))
    assert found.alert == D("0.32")


def test_the_tightened_stage_is_the_one_covering_expiry_day_whatever_the_order():
    body = _body(tighten="20")
    body["stages"]["weekly"] = [{"from": 0, "to": 1}, {"from": 2, "to": 4}, {"from": 5, "to": 9}]
    body["triggers"]["T-01"]["weekly"] = ["0.9", "0.5", "0.3"]
    [found] = rc.conflicts(ROLL_MARKET_PERCENT, {"weekly": D("1.0")}, {}, rc.alerts_of([body]))
    assert found.alert == D("1.08")


def test_absurd_numbers_neither_crash_nor_pass():
    silly = rc.alerts_of([_body(tighten="150")])  # the worker applies it, so the check does too
    assert silly.delta["weekly"] < 0
    [stated] = rc.conflicts(ROLL_TARGET_DELTA, {}, {"weekly": D("0.30")}, silly)
    assert stated.alert == 0  # never a negative figure in a message
    [found] = rc.conflicts(ROLL_MARKET_PERCENT, {"weekly": D("1.0")}, {},
                           rc.alerts_of([_body(t01b="1" + "0" * 31)], level=D("23400")))
    assert found.points == D("1000000")


def test_a_rule_the_worker_never_reaches_does_not_widen_the_alert():
    body = _body(tighten="5")  # 13:00; a later rule listed below it never acts
    body["day_rules"].append(dict(body["day_rules"][0], at="15:00", percent="50"))
    assert rc.alerts_of([body]).percent["weekly"] == D("0.945")
    body["day_rules"].reverse()  # listed first, the later rule waits and the earlier one acts until then: both count
    assert rc.alerts_of([body]).percent["weekly"] == D("1.35")


def _worse(before: dict, after: dict, basis=ROLL_MARKET_PERCENT, roll="1.0", roll_after=None) -> list:
    days = rc.days_of((before, after))

    def at(body: dict, value: str) -> dict:
        pick = {"weekly": D(value)}
        return rc.clashes(basis, pick, body, days)
    return [(c.kind, c.value, c.alert) for c in rc.worsened(at(before, roll), at(after, roll_after or roll))]


def _weekly(trigger: str, *values: str, **body: str) -> dict:
    out = _body(**body)
    out["triggers"][trigger]["weekly"] = list(values)
    return out


def test_a_clash_is_compared_stage_by_stage_in_the_direction_the_alert_fires():
    old = _weekly("T-01", "1.2", "1.1", "0.3")
    assert _worse(old, old) == _worse(old, _weekly("T-01", "0.3", "1.05", "0.3")) == []  # kept, lessened, removed
    assert _worse(old, _weekly("T-01", "1.2", "1.15", "0.3")) == [("weekly", D("1.0"), D("1.15"))]  # under the widest
    assert _worse(old, _weekly("T-01", "1.2", "1.1", "1.0")) == [("weekly", D("1.0"), D("1.0"))]  # a new slot
    old = _weekly("T-03", "0.20", "0.25", "0.40")  # a delta alert is wider when LOWER
    delta = {"basis": ROLL_TARGET_DELTA, "roll": "0.30"}
    assert _worse(old, _weekly("T-03", "0.28", "0.30", "0.40"), **delta) == []
    assert _worse(old, _weekly("T-03", "0.20", "0.21", "0.40"), **delta) == [("weekly", D("0.30"), D("0.21"))]


def test_a_roll_setting_moved_further_into_a_stored_clash_is_new_and_one_moved_out_is_not():
    body = _weekly("T-01", "1.2", "0.3", "0.3")
    assert _worse(body, body, roll="0.8", roll_after="0.9") == []
    assert _worse(body, body, roll="0.9", roll_after="0.8") == [("weekly", D("0.8"), D("1.2"))]


def test_the_tightened_expiry_day_value_is_a_slot_of_its_own():
    plain, tight = _weekly("T-01", "0.3", "0.3", "1.1"), _weekly("T-01", "0.3", "0.3", "1.1", tighten="20")
    assert _worse(plain, tight) == [("weekly", D("1.0"), D("1.32"))]
    assert _worse(tight, plain) == _worse(tight, tight) == []


def test_stages_split_or_reordered_are_compared_by_the_days_they_cover():
    old = _weekly("T-01", "0.3", "1.1", "0.3")  # 2 to 4 days left clashes
    moved = _weekly("T-01", "1.1", "0.3", "0.3")
    moved["stages"]["weekly"] = [{"from": 2, "to": 4}, {"from": 5, "to": 9}, {"from": 0, "to": 1}]
    assert _worse(old, moved) == []
    moved["stages"]["weekly"][0] = {"from": 2, "to": 5}  # one more day inside
    moved["stages"]["weekly"][1] = {"from": 6, "to": 9}
    assert _worse(old, moved) == [("weekly", D("1.0"), D("1.1"))]

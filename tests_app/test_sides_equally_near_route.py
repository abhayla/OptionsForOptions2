"""ADR-361 (6) at route level: with the index exactly midway between the two sold legs (ADJ-61, 23200 between 23000 and
23400) every one-side approach is answered once per side, never for one side by default. No database, no Kite."""
from __future__ import annotations

import pytest
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import APPROACH_IDS
from ofo_app.playbook_store import Suggestion
from ofo_app.routes.adjustment_check import _condition
from ofo_app.routes.adjustment_opportunities import condition_text
from test_adjustment_approaches_route import client_for, load
from test_stage_of_sold_leg import TODAY, _market, _position, _state

from tests.adjustment.test_day_rules import _ic

ONE_SIDE = ("A-01", "A-05", "A-29", "A-28", "A-26", "A-02", "A-04")


def test_the_reply_offers_both_sides_of_every_one_side_approach():
    reply = client_for(load("ADJ-61")).post("/api/strategies/72/adjustment-approaches", json={})
    assert reply.is_success, reply.text
    body = reply.json()
    got = {a["id"]: a for a in body["approaches"]}
    expected = [v for a in APPROACH_IDS for v in ((f"{a}.call", f"{a}.put") if a in ONE_SIDE else (a,))]
    assert list(got) == expected
    for side in ("call", "put"):
        one = got[f"A-28.{side}"]
        assert one["refusal"] is None and one["side"] == side
        assert one["name"].endswith(f"{side} side (both sides are equally near the index)")
        assert [t["action"] for t in one["trades"]] == ["BUY", "SELL"]  # buy back first, then the cover
    # the drawer's list stays one line per approach, applicable when either side can be built
    listed = {a["id"]: a for a in body["available"]}
    assert list(listed) == list(APPROACH_IDS) and listed["A-28"]["applicable"] is True
    built = [i for i, a in got.items() if a["refusal"] is None]
    assert {"A-28.call", "A-28.put"} <= set(body["leads"]) and set(body["leads"]) <= set(built)


@pytest.mark.parametrize("order", [("CE", "PE"), ("PE", "CE")])
def test_an_iron_fly_at_its_strike_names_no_side_live_or_from_its_record(order):
    """ADR-361 (6): both shorts at 23500 with the index at 23500. The line the check answers, and the one a stored
    record draws, say both sides are equally near, never "beyond the sold ... PE/CE by 0 points"."""
    fly = _position(*[("SELL", kind, 23500, TODAY) for kind in order],
                    ("BUY", "CE", 23800, TODAY), ("BUY", "PE", 23200, TODAY))
    body, state = _ic(), _state(fly, _market(expiry_kinds={TODAY: "weekly"}))
    flag = next(r for r in pe.evaluate(body, state, {"T-01": {"held_at_entry": False, "seen_clear": True}}, None,
                                       gap_until="09:30").results if r.rule_id == "T-01")
    live = str(_condition(flag, body))
    assert live.endswith("(both sides equally near)") and "beyond" not in live and " CE" not in live \
        and " PE" not in live, live
    kind, strike, points = flag.beyond
    record = Suggestion(1, 1, "T-01", "T-01", None, flag.value, flag.threshold, None, "open", None,
                        [{"beyond": {"kind": kind, "strike": str(strike), "points": str(points)}, "cmp": flag.cmp,
                          "label": body["triggers"]["T-01"]["label"], "unit": body["triggers"]["T-01"]["unit"]}])
    stored = str(condition_text(record))
    assert stored.endswith("(both sides equally near)") and "beyond" not in stored, stored

"""ADR-361 (6) at route level: with the index exactly midway between the two sold legs (ADJ-61, 23200 between 23000 and
23400) every one-side approach is answered once per side, never for one side by default. No database, no Kite."""
from __future__ import annotations

from ofo.adjustment.approaches import APPROACH_IDS
from test_adjustment_approaches_route import client_for, load

ONE_SIDE = ("A-01", "A-05", "A-29", "A-28", "A-26", "A-02", "A-04")


def test_the_reply_offers_both_sides_of_every_one_side_approach():
    reply = client_for(load("ADJ-61")).post("/api/strategies/72/adjustment-approaches", json={})
    assert reply.status_code == 200, reply.text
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

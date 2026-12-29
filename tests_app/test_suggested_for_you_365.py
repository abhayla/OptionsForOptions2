"""ADR-248 / ADR-249 / ADR-365 at route level: the "Suggested for you" block of the approaches reply, on the scenario
library through the route's own seams; its two stored inputs on the real store."""
from __future__ import annotations

import dataclasses
import json
import re
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from ofo.adjustment.approaches import APPROACH_IDS
from ofo.settings import layers
from ofo_app import adjustment_readers, playbook_store, suggested_reply
from ofo_app import user_preferences_store as prefs_store
from ofo_app.routes import adjustment as route
from ofo_app.routes.broker import current_user_ref
from test_adjustment_approaches_route import RATES, client_for, load, market_of, post
from test_strategy_tracking import _setup
from test_user_preferences import db  # noqa: F401

FULL_EXITS = {"A-31", "A-24", "A-35"}
KEY = "adjustments.suggestion_order"
RANKING = re.compile(r"\b(best|winner|rank\w*|score\w*|better|recommend\w*|top)\b", re.IGNORECASE)


NO_CHANGES: dict = {}  # a saved plan with no setting of its own


def ask(sid="ADJ-02", *, plan: object = NO_CHANGES, alert=False, body=None, environ=None,  # noqa: PLR0913
        guards=None, market=None):
    c = client_for(load(sid), rates=RATES, guards=guards if guards is not None else {}, environ=environ)
    reads: list[int] = []

    async def roll_inputs(_sid):
        return plan, None

    async def tested(sid_):
        reads.append(sid_)
        return alert
    c.app.dependency_overrides[route.get_roll_inputs_reader] = lambda: roll_inputs
    c.app.dependency_overrides[route.get_tested_alert_reader] = lambda: tested
    if market is not None:
        async def read(_t, _ctx):
            return dataclasses.replace(market_of(load(sid)), **market)
        c.app.dependency_overrides[route.get_market_reader] = lambda: read
    r = post(c, body=body)
    assert r.status_code == 200, r.text  # noqa: PLR2004
    return r.json() | {"_reads": reads}


def credit_of(a):
    return sum((D(t["price"]) * t["quantity"] * (1 if t["action"] == "SELL" else -1) for t in a["trades"]), D(0))


def test_core_two_cards_by_credit_and_the_table_is_not_reordered():
    body = ask()
    s = body["suggested"]
    held = {n["id"] for n in s["not_offered"]}
    inside = [a for a in body["approaches"] if a["refusal"] is None and a["id"] not in {"A-36", *FULL_EXITS, *held}]
    want = sorted(inside, key=lambda a: (-credit_of(a), APPROACH_IDS.index(a["id"])))
    assert len(want) >= 2 and [c["id"] for c in s["cards"]] == [a["id"] for a in want[:2]]  # noqa: PLR2004
    assert s["title"] == "Suggested for you" and s["message"] is None
    assert s["order_text"] == ("Ordered by cost or credit, the most credit or the least debit first "
                               "(the standard setting).")
    assert [a["id"] for a in body["approaches"]] == list(APPROACH_IDS)  # REQ-156 AC-4: the column order stands
    plain = ask(plan=None)
    assert body["criteria"] == plain["criteria"] and body["leads"] == plain["leads"]


def test_each_card_shows_its_costs_and_the_settings_that_shaped_it_and_no_ranking_word():
    s = ask(environ={"APP_ENV": "production"})["suggested"]
    for card in s["cards"]:
        assert [r["id"] for r in card["rows"]] == ["credit", "loss_falls", "loss_rises", "large_down", "large_up"]
        assert [r["id"] for r in card["rows"] if r["order_note"]] == ["credit"]
        assert card["shaped_by"][0] == "Order suggestions by: Cost or credit (the standard setting)"
        assert all(r["unavailable_reason"] is None for r in card["rows"]), card
    assert not RANKING.search(json.dumps(s))


def test_chance_of_profit_row_follows_the_held_switch():
    """REQ-082 AC-1: absent while the switch is off, never a placeholder; AC-3: whole percents when it is on."""
    off = json.dumps(ask(environ={"APP_ENV": "production"})["suggested"])
    assert "robability" not in off and "chance" not in off.lower()
    on = ask(environ={"APP_ENV": "test"})["suggested"]
    for card in on["cards"]:
        row = next(r for r in card["rows"] if r["id"] == "pop")
        assert "not a forecast" in row["label"] and re.fullmatch(r"\d+% now, \d+% after", row["text"]), row


@pytest.mark.parametrize(("code", "row"), [("3", "worse_loss"), ("4", "small_move"), ("5", "max_profit")])
def test_the_trades_own_order_wins_and_its_figure_leads_the_card(code, row):
    s = ask(plan={KEY: code})["suggested"]
    assert "(this trade's own setting)" in s["order_text"]
    assert s["cards"] and all(c["rows"][0]["id"] == row and c["rows"][0]["order_note"] for c in s["cards"])
    if code == "4":
        assert re.search(r"NIFTY moves 1% toward the (call|put) side", s["order_text"])


def test_an_open_tested_side_alert_holds_back_a_bought_leg_moving_out():
    quiet, open_ = ask()["suggested"], ask(alert=True)["suggested"]
    held = {n["id"]: n["reason"] for n in open_["not_offered"]}
    assert "alert on this trade is open" in held["A-05"]
    assert "alert" not in {n["id"]: n["reason"] for n in quiet["not_offered"]}.get("A-05", "")
    assert "could not be read" in {n["id"]: n["reason"] for n in ask(alert=None)["suggested"]["not_offered"]}["A-05"]


def test_a_flagged_strike_is_not_offered():
    s = ask(guards={"hide_oi_below": "999999999999"})["suggested"]
    held = {n["id"]: n["reason"] for n in s["not_offered"]}
    assert "Below your liquidity limit" in held["A-05"] and "A-05" not in [c["id"] for c in s["cards"]]


@pytest.mark.parametrize(("kw", "words"), [
    ({"plan": None}, "no saved plan"),
    ({"plan": layers.Unreadable("plan_read_failed")}, "plan could not be read"),
    ({"guards": adjustment_readers.GUARDS_UNREADABLE}, "plan could not be read"),
    ({"plan": {KEY: "6"}}, "setting for their order could not be read"),
    ({"market": {"prices_stale": True}}, "while prices are not live"),
    ({"sid": "ADJ-24b"}, "index price is not available"),
])
def test_no_card_and_one_sentence_when_the_block_cannot_be_worked_out(kw, words):
    s = ask(**kw)["suggested"]
    assert s["cards"] == [] and s["not_offered"] == [] and s["order_text"] is None and words in s["message"]


def test_a_request_for_some_approaches_gets_no_block_and_reads_no_alert():
    body = ask(body={"approaches": ["A-36", "A-05"]})
    assert body["suggested"] is None and body["_reads"] == []


def test_at_the_adjustment_maximum_only_reduce_approaches_can_be_cards_and_the_rest_name_the_limit():
    body = ask("ADJ-13", guards={"max_adjustments": 1})
    s, withheld = body["suggested"], {n["id"] for n in body["not_offered"]}
    held = {n["id"]: n["reason"] for n in s["not_offered"]}
    assert withheld and all(held[a] == "plan maximum of 1 reached" for a in withheld)
    assert not {c["id"] for c in s["cards"]} & {"A-01", "A-02", "A-04", "A-05", "A-11"}


# ---- the two stored inputs, on the real store ----------------------------------------------------------------------

@pytest.mark.real_preferences
async def test_the_users_own_order_is_read_from_the_store(db):  # noqa: F811
    await _setup(db)

    async def none_open(_sid):
        return False
    await prefs_store.set_preference(db, current_user_ref(), KEY, "5")
    values = await prefs_store.values_for(db, current_user_ref())
    mine = await suggested_reply.ask(1, None, {}, values, none_open)
    trade = await suggested_reply.ask(1, None, {KEY: "3"}, values, none_open)
    assert (mine.code, mine.source) == (5, "user") and (trade.code, trade.source) == (3, "strategy")


@pytest.mark.real_preferences
async def test_only_an_open_record_of_a_distance_or_delta_alert_counts(db, monkeypatch):  # noqa: F811
    _, stored, *_ = await _setup(db)
    sid, user, read = stored.id, stored.user_ref, adjustment_readers.read_tested_alert_open
    monkeypatch.setattr(adjustment_readers, "current_user_ref", lambda: user)

    async def record(trigger):
        return await playbook_store.open_suggestion(db, user, sid, trigger, trigger_id=trigger, stage=None,
                                                    value=D("1"), threshold=D("2"))
    assert await read(sid, db) is False
    await record("T-09")
    assert await read(sid, db) is False
    for trigger in ("T-01", "T-01b", "T-03"):
        got = await record(trigger)
        assert await read(sid, db) is True, trigger
        await playbook_store.dismiss(db, user, got.id)
        assert await read(sid, db) is False, trigger

    class Broken:
        async def execute(self, *_a):
            raise RuntimeError("db down")
    assert await read(sid, Broken()) is None


# ---- a combined rule stores one trigger only (the alert of "any of" / "all of") -------------------------------------

@pytest.mark.real_preferences
@pytest.mark.parametrize(("rules", "trigger", "want"), [
    ([{"id": "MINE", "any_of": ["T-06", "T-03"]}], "T-06", None),  # the delta may be true too: not told
    ([{"id": "MINE", "any_of": ["T-12", "T-01"]}], "T-12", None),
    ([{"id": "MINE", "all_of": ["T-12", "T-01"]}], "T-12", True),  # fired: every member was true
    ([{"id": "MINE", "all_of": ["T-06", "T-03"]}], "T-06", True),
    ([{"id": "MINE", "any_of": ["T-06", "T-12"]}], "T-06", False),  # no tested-side member
    ([{"id": "MINE", "all_of": ["T-06", "T-12"]}], "T-06", False),
    ([{"id": "MINE", "any_of": ["T-12"]}], "T-06", None),  # the rule changed since the alert
    ([], "T-06", None),  # the rule is gone from the plan
    (None, "T-06", None),  # no plan to read the rule from
])
async def test_a_combined_alert_counts_its_member_triggers(db, monkeypatch, rules, trigger, want):  # noqa: F811
    _, stored, *_ = await _setup(db)
    sid, user = stored.id, stored.user_ref
    monkeypatch.setattr(adjustment_readers, "current_user_ref", lambda: user)

    async def plan_for(*_a):
        return None if rules is None else SimpleNamespace(body={"rules": rules})
    monkeypatch.setattr(playbook_store, "plan_for", plan_for)
    await playbook_store.open_suggestion(db, user, sid, "MINE", trigger_id=trigger, stage=None, value=D("1"),
                                         threshold=D("2"))
    assert await adjustment_readers.read_tested_alert_open(sid, db) is want

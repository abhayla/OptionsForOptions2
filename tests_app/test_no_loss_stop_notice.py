"""ADR-377: a plan that shows a loss stop none of which can work says so, and why (issue 1035). The decision is
``settings_in_force.loss_stop_gap``, read from ``stops_of``; it goes by the figures, never by the strategy's name."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from ofo.adjustment import stop_lines as sl
from ofo_app import adjustment_check, settings_in_force
from ofo_app import settings_in_force as sif
from ofo_app.routes import adjustment_plan as route
from test_adjustment_plan import OK, _call, _plan_path, _seeded, app_db_url  # noqa: F401 - the fixture

ONE = D(100000)


def _body(family="strangle", *, loss=True, margin=True, rupees=None):
    triggers = {tid: {"on": on, "weekly": [pct], "monthly": [pct]}
                for tid, on, pct in (("T-06", loss, "50"), ("T-16", margin, "4"))}
    return {"strategy_type": family, "triggers": triggers,
            "guards": {} if rupees is None else {sl.RUPEE_LOSS_KEY: rupees}}


def _gap(body, max_loss=sif.UNLIMITED, credit=D(9000), margin=None):
    resolved = adjustment_check.Resolved("plan", body, None, None, False, saved_before_adr247=False)
    found = sif.loss_stop_gap(resolved, sif.MoneyInputs(max_loss, credit, margin), sif.FIRST_STAGE)
    return None if found is None else (found.words, found.margin_line)


@pytest.mark.parametrize("family", ["strangle", "straddle", "ratio", "other"])
def test_unlimited_loss_and_no_margin_means_no_loss_stop_whatever_the_family(family):
    assert _gap(_body(family)) == ("plan_no_loss_stop_unlimited_margin", True)
    assert _gap(_body(family, margin=False)) == ("plan_no_loss_stop_unlimited", False)


def test_margin_only_without_a_reading_is_no_loss_stop():
    assert _gap(_body(loss=False), max_loss=ONE) == ("plan_no_loss_stop_margin", True)


@pytest.mark.parametrize(("body", "money"), [
    (_body("ic"), {}),  # the 2x-credit line works
    (_body(rupees="5000"), {}),  # a typed rupee stop
    (_body(), {"margin": ONE}),  # Zerodha stated a margin
    (_body(), {"max_loss": ONE}),  # a bounded loss
    (_body(), {"max_loss": None}),  # the stop base is not read: not this notice
    (_body(loss=False, margin=False), {}),  # every stop switched off: the plan shows none
])
def test_no_notice_when_a_stop_works_or_none_is_claimed(body, money):
    assert _gap(body, **money) is None


async def test_the_plan_reply_says_it_and_a_stated_margin_or_a_working_line_removes_it(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    status, out = await _call("GET", _plan_path(sid))  # the iron condor: its stops work
    assert status == OK and out["no_stop_words"] is None
    monkeypatch.setattr(adjustment_check, "strategy_type", lambda *a, **k: "strangle")
    monkeypatch.setattr(settings_in_force, "money_inputs",
                        lambda *a: sif.MoneyInputs(sif.UNLIMITED, D(9000)))

    async def not_stated(*_a):
        return {"state": "not_available"}
    monkeypatch.setattr(route, "current_margin", not_stated)
    status, out = await _call("GET", _plan_path(sid))
    assert status == OK and out["no_stop_words"].startswith("None of this plan's loss stops is working."), out
    status, saved = await _call("POST", _plan_path(sid), json={"playbook_id": out["prefill"]["playbook_id"]})
    assert status == OK and saved["no_stop_words"] == out["no_stop_words"]

    async def stated(*_a):
        return {"state": "stated", "value": "150000"}
    monkeypatch.setattr(route, "current_margin", stated)
    status, out = await _call("GET", _plan_path(sid))
    assert status == OK and out["no_stop_words"] is None
    status, saved = await _call("POST", _plan_path(sid), json={"playbook_id": out["prefill"]["playbook_id"]})
    assert status == OK and saved["no_stop_words"] is None, saved

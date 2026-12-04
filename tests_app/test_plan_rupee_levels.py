"""ADR-330 (5): a plan's profit target and loss stop typed in rupees or percent; the plan shows both figures. No DB.

Real case (owner example): Rs 1,000 target on a 3,900 max-profit trade shows 25.64 % and Rs 1,000 together, Rs 500
per lot on 2 lots; a percent edit recomputes the rupee figure; both boxes with different values -> refused naming the
field; a stored rupee level that is not a positive decimal is refused on save naming the guard.
Spec basis: ADR-330 (5) and its Q3 answer (whole trade, before charges, per-lot figure beside it).
"""
from __future__ import annotations

import copy
import json
import pathlib
from decimal import Decimal as D
from types import SimpleNamespace as NS

import pytest
from ofo.adjustment import stop_lines as sl
from ofo.errors import render
from ofo_app import playbook_store
from ofo_app import settings_in_force as sif
from ofo_app.routes import adjustment_plan as plan

SEED = json.loads((pathlib.Path(__file__).parent.parent / "backend/ofo/adjustment/system_playbooks.json")
                  .read_text(encoding="utf-8"), parse_float=D)
BODY = next(p["body"] for p in SEED["playbooks"] if p["body"]["strategy_type"] == "ic")
BASES = plan.Bases(max_profit=D("3900"), max_loss=D("8000"), lots=2)


def edited(**typed) -> dict:
    return plan.with_overrides(copy.deepcopy(BODY), plan.PlanIn(playbook_id=3, **typed), "weekly", BASES)


def shown(body: dict) -> dict:
    return plan.with_rupee_figures(plan._values(body, False, "weekly"), body, BASES)


def test_rupee_target_shows_percent_and_rupees_together():
    out = shown(edited(target_rupees="1000"))
    assert (out["target"], out["target_rupees"], out["target_per_lot"]) == (D("25.64"), D("1000.00"), D("500.00"))
    assert out["target_rupee_words"] == "Rs 1000.00 for the whole trade (Rs 500.00 per lot), before charges"
    assert out["target_words"] == "25.64 % of max profit"


def test_rupee_target_is_stored_as_text_and_the_percent_target_is_off():
    guards = edited(target_rupees="1000")["guards"]
    assert guards[sl.RUPEE_PROFIT_KEY] == "1000" and guards["profit_target_pct_of_max_profit"] == ""


def test_percent_edit_recomputes_the_rupee_figure_and_drops_the_rupee_level():
    body = edited(target_rupees="1000")
    again = plan.with_overrides(body, plan.PlanIn(playbook_id=3, target="30"), "weekly", BASES)
    assert sl.RUPEE_PROFIT_KEY not in again["guards"]
    out = shown(again)
    assert (out["target"], out["target_rupees"], out["target_per_lot"]) == (D("30"), D("1170.00"), D("585.00"))


def test_rupee_stop_shows_figures_and_keeps_the_percent_stop():
    body = edited(stop_rupees="400")
    out = shown(body)
    assert (out["stop_rupees"], out["stop_per_lot"]) == (D("400.00"), D("200.00"))
    assert body["guards"][sl.RUPEE_LOSS_KEY] == "400"


def test_both_boxes_with_different_values_are_refused_naming_the_field():
    with pytest.raises(playbook_store.PlaybookStoreError) as err:
        edited(target="50", target_rupees="1000")
    assert err.value.code == "plan_sheet_levels_differ_target"
    assert render(err.value.code, **err.value.slots).what_happened == "Target and Target (Rs) are both filled in."
    with pytest.raises(playbook_store.PlaybookStoreError) as err:
        edited(stop="50", stop_rupees="1000")
    assert err.value.code == "plan_sheet_levels_differ_stop"
    assert render(err.value.code, **err.value.slots).what_happened == "Stop and Stop (Rs) are both filled in."


# TR-074 (live 2 Dec, trades 230/231; ADR-330 (5) "either ... or", ADR-016/019 no silent substitution): a save that
# carries BOTH boxes of one level is refused, whether the two figures agree (this replaces the F4 "agreeing boxes store
# the rupee level" test) or not; nothing is stored. Answer states: percent only, rupee only, both, neither, bad values.
LEVELS = [("target", "target_rupees", "plan_sheet_levels_differ_target"),
          ("stop", "stop_rupees", "plan_sheet_levels_differ_stop")]


@pytest.mark.parametrize(("pct", "rup", "code"), LEVELS)
@pytest.mark.parametrize("typed", [("40", "1000"), ("25.64", "1000"), ("50", "1000")])
def test_tr074_both_boxes_are_refused_whether_they_agree_or_not(pct, rup, code, typed):
    body = copy.deepcopy(BODY)
    with pytest.raises(playbook_store.PlaybookStoreError) as err:
        plan.with_overrides(body, plan.PlanIn(playbook_id=3, **{pct: typed[0], rup: typed[1]}), "weekly", BASES)
    assert err.value.code == code
    assert body == BODY  # nothing stored: the caller's body is untouched
    assert "both" in render(err.value.code, **err.value.slots).what_happened.lower()


@pytest.mark.parametrize(("pct", "rup", "code"), LEVELS)
def test_tr074_percent_only_and_rupee_only_store_exactly_that_level(pct, rup, code):
    key = sl.RUPEE_PROFIT_KEY if rup == "target_rupees" else sl.RUPEE_LOSS_KEY
    assert key not in edited(**{pct: "30"})["guards"]
    assert edited(**{rup: "400"})["guards"][key] == "400"


def test_tr074_neither_keeps_the_body_as_it_was():
    assert edited() == plan.with_overrides(copy.deepcopy(BODY), plan.PlanIn(playbook_id=3), "weekly", BASES)


@pytest.mark.parametrize(("pct", "rup", "code"), LEVELS)
@pytest.mark.parametrize(("p", "r"), [("30", "0"), ("30", "-5"), ("30", "abc"), ("101", "400"), ("abc", "400")])
def test_tr074_bad_values_are_refused(pct, rup, code, p, r):
    with pytest.raises(playbook_store.PlaybookStoreError):
        edited(**{pct: p, rup: r})


@pytest.mark.parametrize(("pct", "rup", "code"), LEVELS)
def test_tr074_an_empty_box_beside_a_value_is_one_level_not_both(pct, rup, code):
    key = sl.RUPEE_PROFIT_KEY if rup == "target_rupees" else sl.RUPEE_LOSS_KEY
    assert key not in edited(**{pct: "30", rup: ""})["guards"]
    assert edited(**{rup: "400"})["guards"][key] == "400"  # a percent box left out (a stop is never sent as "")


def test_both_boxes_with_no_base_cannot_be_judged_and_are_refused():
    with pytest.raises(playbook_store.PlaybookStoreError):
        plan.with_overrides(copy.deepcopy(BODY), plan.PlanIn(playbook_id=3, target="25", target_rupees="1000"),
                            "weekly", plan.Bases())


@pytest.mark.parametrize("raw", ["0", "-5", "NaN", "abc", "1,000", "1000.123", "1e3"])
def test_unreadable_rupee_text_is_refused_naming_the_field(raw):
    with pytest.raises(playbook_store.PlaybookStoreError) as err:
        edited(target_rupees=raw)
    assert err.value.code == "plan_sheet_invalid_target_rupees"


def test_empty_rupee_box_clears_the_level():
    body = edited(target_rupees="")
    assert sl.RUPEE_PROFIT_KEY not in body["guards"]


@pytest.mark.parametrize("raw", ["0", "-1", "NaN", 5, "x"])
def test_saved_body_with_a_bad_rupee_guard_is_refused_naming_it(raw):
    body = copy.deepcopy(BODY)
    body["guards"][sl.RUPEE_LOSS_KEY] = raw
    with pytest.raises(playbook_store.PlaybookStoreError) as err:
        playbook_store.check_body(body, "ic")
    assert err.value.slots["field"] == f"guards.{sl.RUPEE_LOSS_KEY}"


def test_saved_body_with_good_rupee_guards_passes():
    body = copy.deepcopy(BODY)
    body["guards"].update({sl.RUPEE_LOSS_KEY: "400", sl.RUPEE_PROFIT_KEY: ""})
    assert playbook_store.check_body(body, "ic") is body


def test_rupee_stop_on_the_s21_base_shows_the_percent_derived_beside_it():
    """S-21 base: max loss 2,600. A Rs 400 stop is 15.38 % of it (shown to the catalogue's two decimals)."""
    body = edited(stop_rupees="400")
    out = plan.with_rupee_figures(plan._values(body, False, "weekly"), body, plan.Bases(max_loss=D("2600"), lots=2))
    assert (out["stop"], out["stop_rupees"]) == (D("15.38"), D("400.00"))
    assert out["stop_words"].startswith("a loss of Rs 400.00 (15.38 % of max loss)")


# --- P4 review round: F1, F3, F5, F9 ---
# --- Opus review round (P4 fix round): F1, F3, F5, F9 ---------------------------------------------------------
EQUAL_LOTS = 2
S21 = plan.Bases(max_loss=D("2600"), lots=2)


def shown_on(body: dict, bases: plan.Bases) -> dict:
    return plan.with_rupee_figures(plan._values(body, False, "weekly"), body, bases)


def test_f1_a_rupee_stop_keeps_the_2x_credit_line_and_the_words_say_both():
    out = shown_on(edited(stop_rupees="400"), S21)
    words = out["stop_words"]
    assert "400" in words and "15.38 % of max loss" in words
    assert "2x the credit received" in words and words.endswith(", whichever comes first")
    assert words.startswith("a loss of Rs 400.00 (15.38 % of max loss), ")


def test_f1_the_choice_lives_in_one_constant_of_settings_in_force():
    assert sif.RUPEE_STOP_KEEPS_CREDIT is True


@pytest.mark.parametrize("bases", [plan.Bases(max_loss=None, lots=2), plan.Bases(max_loss=D("2600"), lots=2)])
def test_f3_a_rupee_stop_whose_percent_cannot_be_worked_out_never_shows_the_stale_t06(bases):
    """Max loss unreadable, or Rs 3,000 against a base of 2,600 (> 100 %): the percent is not computable (None)."""
    out = shown_on(edited(stop_rupees="400" if bases.max_loss is None else "3000"), bases)
    assert out["stop"] is None
    assert "50" not in out["stop_words"] and "% of max loss" not in out["stop_words"]
    assert out["stop_rupees"] is not None


def test_f5_clearing_the_rupee_stop_with_no_percent_is_refused_naming_stop_rupees():
    body = edited(stop_rupees="400")
    with pytest.raises(playbook_store.PlaybookStoreError) as err:
        plan.with_overrides(body, plan.PlanIn(playbook_id=3, stop_rupees=""), "weekly", BASES)
    assert err.value.code == "plan_sheet_invalid_stop_rupees"
    again = plan.with_overrides(body, plan.PlanIn(playbook_id=3, stop="10", stop_rupees=""), "weekly", BASES)
    assert sl.RUPEE_LOSS_KEY not in again["guards"]
    plain = plan.with_overrides(copy.deepcopy(BODY), plan.PlanIn(playbook_id=3, stop_rupees=""), "weekly", BASES)
    assert sl.RUPEE_LOSS_KEY not in plain["guards"]


def _tracked(*lots):
    return NS(stop_base=None, position=NS(legs=[NS(lots=n) for n in lots]))


def test_f9_the_per_lot_figure_only_when_every_leg_has_the_same_lot_count():
    assert plan.bases_of(_tracked(*[EQUAL_LOTS] * 4), None, None).lots == EQUAL_LOTS
    assert plan.bases_of(_tracked(1, 2, 2, 1), None, None).lots is None
    out = shown_on(edited(stop_rupees="400"), plan.Bases(max_loss=D("2600"), lots=None))
    assert out["stop_per_lot"] is None and "per lot" not in out["stop_rupee_words"]

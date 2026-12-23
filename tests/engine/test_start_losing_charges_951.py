"""Issue #951 (ADR-335 proposed, on ADR-072 / ADR-082 / ADR-330 (17)): the "at no level" sentence, a missing ratio's
reason, the table's "max loss is zero" reason and the near-breakeven watch line name their charges basis.

The class: a payoff that is never below zero before charges and is below zero once they are taken off. The levels and
figures are unchanged. Not covered: the sentences that name a loss ("At every level except exactly X at expiry." and
the others) keep their old words, so with unread charges they carry no charges phrase (ADR-071, ADR-335).
"""
# ruff: noqa: PLR2004 - exact expected amounts and case counts are the assertions
from __future__ import annotations

from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from moved_money_cases import EDGE_STRATEGIES, all_strategies
from ofo.engine import strategy_metrics
from ofo.engine.metrics import loss_regions_after_charges
from ofo.engine.strategy import Strategy
from ofo.errors.explanations import render_explanation
from ofo.outcome.money import reward_risk
from ofo.outcome.service import _summary
from ofo.table.model import _r

CHARGES = (None, D("0"), D("47.71"), D("236.98"), D("25000"))
UNREAD = "At no level at expiry, before charges and taxes."


def _shown(strategy: Strategy, charges: D | None):
    levels = SimpleNamespace(lower_be=None, upper_be=None, breakevens=(), risk_boundaries=())
    return _summary(strategy_metrics(strategy), levels, SimpleNamespace(underlying="NIFTY", strategy=strategy), charges)


def test_core_the_issue_position_does_not_say_at_no_level_beside_a_max_loss():
    """BUY 75 x 23000 CE @50, SELL 75 x 23200 CE @50, charges 47.71: max loss 47.71, so the sentence says its basis."""
    shown = _shown(EDGE_STRATEGIES["zero_max_loss"], D("47.71"))
    assert shown.max_loss == D("47.71")
    assert str(shown.where_do_i_start_losing) == (
        "At no level at expiry, before about ₹47.71 of charges and taxes.")


@pytest.mark.parametrize("name", ["zero_max_loss", "cannot_lose", "zero_entry"])
def test_charges_that_were_not_read_never_read_as_no_loss(name):
    shown = _shown(EDGE_STRATEGIES[name], None)
    assert str(shown.where_do_i_start_losing) == UNREAD
    assert str(shown.what_can_i_lose) == "At most ₹0.00 at expiry, before charges and taxes."


def test_a_small_credit_that_larger_charges_turn_into_a_loss():
    """Credit (60 - 50) x 75 = 750: 47.71 of charges leave no loss, 800 leave 50. One wording, true for both."""
    for charges, loss, words in ((D("47.71"), D("0"), "₹47.71"), (D("800"), D("50"), "₹800.00")):
        shown = _shown(EDGE_STRATEGIES["cannot_lose"], charges)
        assert shown.max_loss == loss
        assert str(shown.where_do_i_start_losing) == (
            f"At no level at expiry, before about {words} of charges and taxes.")


def test_on_every_position_a_no_level_answer_names_the_charges_and_the_other_answers_do_not_move():
    """The whole class on the recorded set. The regions are the before-charges ones (ADR-072), the class member is
    decided by the engine's after-charges regions, and every other sentence keeps its exact old words."""
    never = changed_by_charges = other = 0
    for strategy in all_strategies():
        if not strategy.is_single_expiry:
            continue
        regions = strategy_metrics(strategy).loss_regions
        for charges in CHARGES:
            shown = _shown(strategy, charges)
            text = str(shown.where_do_i_start_losing)
            if regions:
                other += 1
                assert text == _old_sentence(regions, charges)
                continue
            never += 1
            clause = "charges and taxes." if charges is None else f"about ₹{charges:,.2f} of charges and taxes."
            assert text == f"At no level at expiry, before {clause}"
            if charges is not None and loss_regions_after_charges(strategy, charges):
                changed_by_charges += 1
                assert shown.max_loss > 0
            if charges is not None and not loss_regions_after_charges(strategy, charges):
                assert shown.max_loss == 0
    assert other > 1000 and never > 0 and changed_by_charges > 0


def _old_sentence(regions, charges) -> str:
    """The four sentences that name a loss, as at dca638a0a."""
    if regions == ((None, None),):
        return "At every level at expiry."
    tail = {} if charges is None else {"charges": charges}
    suffix = "" if charges is None else "_with_charges"
    if len(regions) == 1 and regions[0][:2] == (None, None):
        return str(render_explanation(f"summary_start_touch{suffix}", levels=regions[0][2], **tail))
    return str(render_explanation(f"summary_start_regions{suffix}", index="NIFTY", regions=regions, **tail))


def test_the_ratio_of_unread_charges_says_so_and_never_max_loss_is_0():
    """REQ-081 AC-4: with the charges unread a max loss of 0 is only the before-charges figure."""
    no_charges = "the charges could not be priced, so the ratio is not shown"
    assert str(reward_risk(D("15000"), D("0"), charges_priced=False).reason) == no_charges
    assert str(reward_risk(D("15000"), D("0"), charges_priced=True).reason) == "max loss is 0"
    assert str(reward_risk(D("0"), D("100"), charges_priced=False).reason) == (
        "This strategy cannot make money at expiry.")
    assert str(_shown(EDGE_STRATEGIES["zero_max_loss"], None).reward_risk_reason) == no_charges


def test_the_table_reason_names_its_before_charges_max_loss():
    """The TOTAL row's P&L % is a percent of the payoff's max loss (Q233), 0 here while Max Loss reads 47.71."""
    assert str(_r("max_loss_zero")) == "max loss before charges is zero"


def test_the_near_breakeven_alert_line_names_the_open_legs_and_that_it_is_before_charges():
    """The watch compares with the breakevens of the open legs at their entry prices (``tracking.paper.entry_breakevens``),
    while the paper card's breakevens carry the booked P&L and charges (ADR-263): the line names which one it used."""
    assert str(render_explanation("adjust_near_breakeven_line", index="22950.00", threshold="0.5", level="22909.00",
                                  distance="0.18")) == (
        "Index 22950.00 is within 0.5% of the open legs' breakeven before charges 22909.00 (0.18% away).")

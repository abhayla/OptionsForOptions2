"""#692 item 1: the outcome summary says when "max profit" is only the value with the index at 0."""
from __future__ import annotations

from decimal import Decimal as D

from ofo.engine.legs import Action
from ofo.outcome.serialize import outcome_to_dict
from test_charges_in_sentences import (
    _FQ,
    RATES,
    REPLAY_CONDOR,
    VALUATION,
    OutcomeState,
    PlannedLeg,
    StrategyDefinition,
    _d,
    build_outcome,
    outcome_of,
    read_snapshot,
    replayed,  # noqa: F401 - the fixture
)


def _lone_put(provider, rates):
    for instrument, action in REPLAY_CONDOR:  # the condor's bought put: the bought leg whose profit is not unlimited
        if action is not Action.BUY:
            continue
        d = StrategyDefinition("NIFTY", (PlannedLeg(instrument, Action.BUY, 1,
                                                    provider.book.get(instrument, VALUATION).ltp, VALUATION),))
        snap = read_snapshot(provider, "NIFTY", [instrument], VALUATION, D("0.065"), quality=_FQ)
        out = build_outcome(d, snap, VALUATION, rates=rates, settings=_d())
        if not out.summary.max_profit_unlimited:
            return out
    raise AssertionError("no bought put in the replay condor")


def test_a_lone_bought_put_is_flagged_and_its_sentence_says_the_condition(replayed) -> None:  # noqa: F811
    for rates in (RATES, None):
        out = _lone_put(replayed, rates)
        assert out.state is OutcomeState.COMPUTED, out.reason
        assert out.summary.max_profit_at_zero is True
        assert "if NIFTY falls to 0" in out.summary.what_can_i_make
        assert outcome_to_dict(out)["summary"]["max_profit_at_zero"] is True


def test_a_condor_is_not_flagged_and_keeps_its_keys(replayed) -> None:  # noqa: F811
    _, out = outcome_of(replayed, RATES)
    assert out.summary.max_profit_at_zero is False
    assert "falls to 0" not in out.summary.what_can_i_make
    assert "max_profit_at_zero" not in outcome_to_dict(out)["summary"]

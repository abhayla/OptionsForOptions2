"""Strategy-level max profit, max loss and breakevens from the payoff (scenario-calculations.md §3)."""
import dataclasses
import datetime
from decimal import Decimal as D

import pytest

from ofo.engine import UNLIMITED, Action, Instrument, Leg, MultiExpiryError, Strategy, strategy_metrics
from ofo.engine.metrics import maximums_after_charges, pnl_percent_of_maximums

EXP = datetime.date(2026, 10, 27)
BUY, SELL = Action.BUY, Action.SELL
CE, PE, FUT = Instrument.CE, Instrument.PE, Instrument.FUT


def leg(action, instrument, strike, entry, qty=75, expiry=EXP):
    return Leg(action, instrument, None if strike is None else D(strike), expiry, qty, D(entry))


def test_legs_carry_no_breakeven_and_metrics_are_strategy_level():
    """AC-6: a leg has no breakeven / max profit / max loss; the strategy's come from its payoff."""
    field_names = {f.name for f in dataclasses.fields(Leg)}
    assert field_names == {"action", "instrument", "strike", "expiry", "quantity", "entry_price", "ltp", "exact_entry"}
    single = leg(BUY, CE, "23000", "100")
    assert not any(hasattr(single, name) for name in ("breakeven", "breakevens", "max_profit", "max_loss"))

    # Long call: unlimited profit, loss = premium, breakeven on the upper tail.
    m = strategy_metrics(Strategy((single,)))
    assert (m.max_profit, m.max_loss, m.breakevens) == (UNLIMITED, D("7500"), (D("23100"),))
    # Short call: the other branch.
    m = strategy_metrics(Strategy((leg(SELL, CE, "23000", "100"),)))
    assert (m.max_profit, m.max_loss, m.breakevens) == (D("7500"), UNLIMITED, (D("23100"),))


def test_straddle_has_two_tail_breakevens():
    """AC-6: long straddle 23,000 CE 100 + PE 120, Qty 50 -> breakevens 22,780 / 23,220, max loss 11,000."""
    m = strategy_metrics(Strategy((leg(BUY, CE, "23000", "100", qty=50), leg(BUY, PE, "23000", "120", qty=50))))
    assert m.breakevens == (D("22780"), D("23220"))
    assert m.max_loss == D("11000")
    assert m.max_profit is UNLIMITED


def test_downside_is_finite_because_the_index_cannot_go_below_zero():
    """AC-6: the payoff is evaluated at Market = 0, so puts have a finite downside, never UNLIMITED."""
    short_put = strategy_metrics(Strategy((leg(SELL, PE, "23000", "80"),)))
    assert short_put.max_profit == D("6000")
    assert short_put.min_pnl == D("-1719000")  # (80 - 23,000) x 75 at Market 0
    assert short_put.max_loss == D("1719000")
    assert short_put.breakevens == (D("22920"),)

    long_put = strategy_metrics(Strategy((leg(BUY, PE, "23000", "80"),)))
    assert long_put.max_profit == D("1719000")
    assert long_put.max_loss == D("6000")


def test_upper_tail_slope_is_unlimited():
    """AC-6: beyond the highest strike a non-zero slope is UNLIMITED: short call loss, short futures loss."""
    short_call = strategy_metrics(Strategy((leg(SELL, CE, "23000", "100"),)))
    assert (short_call.max_loss, short_call.min_pnl) == (UNLIMITED, UNLIMITED)
    short_fut = strategy_metrics(Strategy((leg(SELL, FUT, None, "24000"),)))
    assert (short_fut.max_profit, short_fut.max_loss) == (D("1800000"), UNLIMITED)


def test_strategy_that_cannot_lose_reports_min_pnl_and_zero_max_loss():
    """AC-6: min payoff +3,750 everywhere -> min_pnl 3750 (signed), max_loss 0, no breakevens."""
    m = strategy_metrics(Strategy((leg(SELL, PE, "23000", "100"), leg(BUY, PE, "23000", "50"))))
    assert m.min_pnl == D("3750")
    assert m.max_loss == D("0")
    assert m.max_profit == D("3750")
    assert m.breakevens == ()
    # Contrast: a strategy that can lose has max_loss = -min_pnl.
    loses = strategy_metrics(Strategy((leg(BUY, CE, "23000", "100"),)))
    assert (loses.min_pnl, loses.max_loss) == (D("-7500"), D("7500"))


def test_zero_exactly_at_a_kink_and_flat_zero_tail():
    """AC-6: bull call spread whose debit equals its width: zero at the 23,100 kink, flat zero above it.

    The flat zero tail reports only its kink end point.
    """
    m = strategy_metrics(Strategy((leg(BUY, CE, "23000", "150"), leg(SELL, CE, "23100", "50"))))
    assert m.breakevens == (D("23100"),)
    assert m.max_profit == D("0")
    assert m.max_loss == D("7500")


def test_flat_zero_segment_reports_both_end_points():
    """AC-6: a zero-credit iron condor is zero on 23,000..23,400; both end points are reported."""
    legs = (
        leg(BUY, PE, "22800", "10"),
        leg(SELL, PE, "23000", "10"),
        leg(SELL, CE, "23400", "10"),
        leg(BUY, CE, "23600", "10"),
    )
    m = strategy_metrics(Strategy(legs))
    assert m.breakevens == (D("23000"), D("23400"))
    assert (m.max_profit, m.max_loss) == (D("0"), D("15000"))


def test_non_terminating_breakeven_is_rounded_to_paise_of_a_point():
    """AC-6: tail slope 3 and value -10 at 23,000 -> 23,003.333... is reported as 23,003.33 (half-even)."""
    m = strategy_metrics(Strategy((leg(BUY, CE, "23000", "10", qty=1), leg(BUY, CE, "23000", "0", qty=2))))
    assert m.breakevens == (D("23003.33"),)


def test_futures_only_strategy():
    """AC-6: a BUY future at 24,000 x 75 breaks even at entry; loss bottoms at Market 0, profit is UNLIMITED."""
    m = strategy_metrics(Strategy((leg(BUY, FUT, None, "24000"),)))
    assert m.breakevens == (D("24000"),)
    assert (m.max_profit, m.max_loss, m.min_pnl) == (UNLIMITED, D("1800000"), D("-1800000"))


def test_multi_expiry_strategy_refuses_exact_metrics():
    """AC-6: legs on two expiries have no exact at-expiry payoff; the engine raises instead of guessing."""
    calendar = Strategy(
        (leg(SELL, CE, "23000", "100"), leg(BUY, CE, "23000", "180", expiry=datetime.date(2026, 11, 24)))
    )
    with pytest.raises(MultiExpiryError, match="one expiry"):
        strategy_metrics(calendar)
    assert issubclass(MultiExpiryError, ValueError)


def test_max_profit_at_zero_only_when_the_top_is_the_value_at_index_zero():
    """#685 item 5c: a remaining long put's top is its payoff if the index falls to 0; a bounded top is not."""
    assert strategy_metrics(Strategy((leg(BUY, PE, "23000", "80"),))).max_profit_at_zero is True
    condor = Strategy((leg(SELL, PE, "22000", "40"), leg(BUY, PE, "21800", "20"),
                       leg(SELL, CE, "24000", "40"), leg(BUY, CE, "24200", "20")))
    assert strategy_metrics(condor).max_profit_at_zero is False
    call_spread = Strategy((leg(SELL, CE, "23000", "100"), leg(BUY, CE, "23200", "50")))
    assert strategy_metrics(call_spread).max_profit_at_zero is False  # flat from 0 to 23,000: not "only at 0"
    # unlimited upside: the unlimited figure wins, the new flag stays false
    long_call = strategy_metrics(Strategy((leg(BUY, CE, "23000", "100"),)))
    assert (long_call.max_profit is UNLIMITED, long_call.max_profit_at_zero) == (True, False)


def test_max_profit_at_zero_false_for_a_flat_futures_pair():
    """Single-point grid: a flat payoff has no top at index 0 (the all-of-empty case used to say True)."""
    flat = strategy_metrics(Strategy((leg(BUY, FUT, None, "23000"), leg(SELL, FUT, None, "23000"))))
    assert (flat.max_profit, flat.max_profit_at_zero) == (D("0"), False)


def test_max_profit_at_zero_true_for_a_short_future():
    short = strategy_metrics(Strategy((leg(SELL, FUT, None, "23000"),)))
    assert short.max_profit_at_zero is True


def test_max_profit_at_zero_false_when_the_top_is_unlimited_even_if_index_zero_beats_every_strike():
    """A long straddle pays most at index 0 among the grid points, yet its top is unlimited: the guard decides."""
    straddle = strategy_metrics(Strategy((leg(BUY, CE, "23000", "100"), leg(BUY, PE, "23000", "100"))))
    assert (straddle.max_profit is UNLIMITED, straddle.max_profit_at_zero) == (True, False)


def test_a_max_profit_of_exactly_zero_has_no_percent_and_does_not_divide_by_zero():
    """#400, ADR-011: debit 200 on a 200-wide call spread, so max profit is exactly 0 (charges of 0 keep it there)."""
    m = strategy_metrics(Strategy((leg(BUY, CE, "23000", "250"), leg(SELL, CE, "23200", "50"))))
    assert maximums_after_charges(m, D("0")) == (D("0"), D("15000"))
    assert pnl_percent_of_maximums(D("-1500"), m) == (None, D("10"))

"""Position-level figures of one leg and of the strategy table's TOTAL row, in the one engine (ADR-008; issue #400).

Exact Decimals; the table (``ofo.table.model``) reads these and only words them.

- ``contract_value``: price x quantity (a leg's Entry Value and Current Value), unsigned.
- ``percent_of_entry_value``: a leg's P&L %; ``percent_of_max_loss``: the TOTAL row's P&L % (Q233).
- ``signed_position`` / ``position_greeks`` / ``round_greek``: per-unit figure x quantity x sign (BUY +1, SELL -1),
  unrounded, and the one 4-decimal boundary of a position Greek.
"""
from __future__ import annotations

from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, localcontext
from typing import Final

from ofo.engine.black_scholes import GREEK_STEP, Greeks
from ofo.engine.legs import Action
from ofo.money import HUNDREDTH

_TENTH: Final = Decimal("0.1")
_PRECISION: Final = 50

#: A futures leg's per-unit Greeks (implementation decision, spec silent): linear payoff, slope 1, no volatility
#: sensitivity. Signed by :func:`position_greeks` like every other leg.
FUTURES_PER_UNIT_GREEKS: Final = Greeks(delta=Decimal(1), gamma=Decimal(0), theta=Decimal(0), vega=Decimal(0))


def contract_value(price: Decimal, quantity: int) -> Decimal:
    return price * quantity


def _percent(numerator: Decimal, denominator: Decimal, step: Decimal, rounding: str) -> Decimal:
    """``numerator / denominator x 100``, computed at high precision and rounded once."""
    with localcontext(prec=_PRECISION):
        ratio = (numerator / denominator) * 100
    return ratio.quantize(step, rounding=rounding)


def percent_of_entry_value(pnl: Decimal, entry_value: Decimal) -> Decimal:
    """``pnl`` / |``entry_value``| x 100, half-even to 0.01 %. The caller refuses an entry value of zero."""
    return _percent(pnl, abs(entry_value), HUNDREDTH, ROUND_HALF_EVEN)


def percent_of_max_loss(pnl: Decimal, max_loss: Decimal) -> Decimal:
    """``pnl`` / ``max_loss`` x 100, half-up to 0.1 % (Q233: 1,365 / 8,175 -> 16.7). The caller refuses a max loss that
    is UNLIMITED or zero."""
    return _percent(pnl, max_loss, _TENTH, ROUND_HALF_UP)


def signed_position(per_unit: Decimal, action: Action, quantity: int) -> Decimal:
    sign = Decimal(1) if action is Action.BUY else Decimal(-1)
    return per_unit * sign * quantity


def position_greeks(per_unit: Greeks, action: Action, quantity: int) -> Greeks:
    """UNROUNDED position-level Greeks: per-unit x quantity x sign. The caller rounds once, at its own boundary
    (a leg cell's own value, or the TOTAL row's summed value) — never here (round-3 fix: no round-then-scale)."""
    return Greeks(
        delta=signed_position(per_unit.delta, action, quantity),
        gamma=signed_position(per_unit.gamma, action, quantity),
        theta=signed_position(per_unit.theta, action, quantity),
        vega=signed_position(per_unit.vega, action, quantity),
    )


def round_greek(value: Decimal) -> Decimal:
    """The one Greek display-rounding boundary (spec §4 "Greeks to 4 dp"), applied exactly once per cell."""
    return value.quantize(GREEK_STEP, rounding=ROUND_HALF_EVEN)

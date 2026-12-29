"""Position-level figures of one leg, one order and the strategy table's TOTAL row, in the one engine (ADR-008, #400).

Exact Decimals; the table (``ofo.table.model``) and the margin gate read these and compute no money themselves.

- ``contract_value``: price x quantity (a leg's Entry Value and Current Value), unsigned.
- ``limit_premium_top_up``: the ADR-094 addition to Zerodha's basket margin for one bought option.
- ``percent_of_entry_value``: a leg's P&L %; ``percent_of_max_loss``: the TOTAL row's P&L % (Q233).
- ``signed_position`` / ``position_greeks`` / ``round_greek``: per-unit figure x quantity x sign (BUY +1, SELL -1),
  unrounded, and the one 4-decimal boundary of a position Greek.
- ``settled`` / ``settled_total``: one unrounded position figure, or the legs' TOTAL, as a screen prints it.
- ``position_total``: that total from the legs' per-unit figures, with the lot-weighted per-unit total beside it.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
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


def limit_premium_top_up(quantity: int, limit_price: Decimal, charged_premium: Decimal) -> Decimal:
    """ADR-094: what a bought option can cost at its limit beyond the premium Zerodha's margin already counts:
    max(0, quantity x limit price - ``charged_premium``). Never a credit."""
    return max(Decimal(0), contract_value(limit_price, quantity) - charged_premium)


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


def round_greek_total(value: Decimal) -> Decimal:
    """:func:`round_greek` for a SUM of unrounded position Greeks: a sum that rounds to zero is 0.0000, never -0.0000
    (the sign would only be a float remainder)."""
    return round_greek(value) + Decimal(0)


def settled(position_figure: Decimal) -> Decimal:
    """An UNROUNDED position Greek or Decay as a text is made from it (D-46 keeps two digits of a small one): a figure
    that is zero at the engine's 4 decimals IS 0. What is below that is the pricing model's remainder, not a figure: a
    box's Delta 0.0000000000000023, or a far leg's Gamma with a hundred zeros in the last hours of its expiry day."""
    return Decimal(0) if round_greek(position_figure) == 0 else position_figure


def settled_total(rows: Sequence[Decimal]) -> Decimal:
    """The sum of the legs' UNROUNDED position figures, :func:`settled`."""
    return settled(sum(rows, Decimal(0)))


@dataclass(frozen=True)
class PositionTotal:
    position: Decimal  # unrounded, see settled_total
    per_unit: Decimal  # each leg's signed per-unit figure x its lot weight, summed (GC-UI T-1)


def position_total(legs: Sequence[tuple[Decimal, Action, int, int]]) -> PositionTotal:
    """(per-unit figure, action, quantity, lot weight) per leg -> the TOTAL row's two sums of one Greek or of Decay."""
    position = settled_total([signed_position(unit, action, quantity) for unit, action, quantity, _ in legs])
    per_unit = sum((signed_position(unit, action, weight) for unit, action, _, weight in legs), Decimal(0))
    return PositionTotal(position, per_unit)

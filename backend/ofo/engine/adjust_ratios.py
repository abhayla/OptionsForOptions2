"""The money ratios the adjustment triggers compare (GC-ADJ2 step 1B; ADR-008: money arithmetic lives in the engine).

Each function returns the ratio as an exact ``(numerator, denominator)`` pair of Decimals with a positive denominator,
so the caller compares ``numerator <= limit x denominator`` exactly and divides only for display. No rounding here.
A missing (``None``) or non-positive denominator, or a missing amount, is refused with ValueError: the evaluator turns
that into NotChecked, never a pass.

- T-06 loss as a % of max loss: ``max(-pnl, 0) x 100 / max_loss``
- T-07 profit as a % of max profit: ``max(pnl, 0) x 100 / max_profit``
- T-16 loss as a % of the margin blocked: ``max(-pnl, 0) x 100 / margin``
- T-19 premium still left / the adjustment's cost: ``premium_left / adjustment_cost``
- S-02 net delta per lot (ADR-240 (3), ADR-348): ``|sum of per-unit delta x units x sign| / units of the largest leg``

A leg's units are its lots x ITS OWN lot size (two expiries can carry two, 75 and 65), so every function here takes the
lot size per leg, never one for the position.

- T-05 one side's value / the other's (ADR-280 (2)): ``larger side value / smaller side value``
- T-06b loss / credit received (ADR-280 (3)): ``max(-pnl, 0) / credit``
- T-15 margin used (ADR-280 (10)): ``margin x 100 / (margin + available margin)``
- ``pct_pair`` / ``loss_pct_pair`` / ``loss_amount``: T-14 (worst 1% move / margin), T-14t (theta / premium left),
  T-14v (vega loss / max profit) and the credit stop's rupee loss.
"""
from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Final

from ofo.engine.black_scholes import Greeks
from ofo.engine.legs import Action
from ofo.engine.position import position_greeks
from ofo.engine.target import greeks_total

Ratio = tuple[Decimal, Decimal]
_HUNDRED: Final = Decimal(100)
_ZERO: Final = Decimal(0)


def _amount(value: Decimal | None, name: str) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError(f"{name} must be a finite Decimal, got {value!r}")
    return value


def _denominator(value: Decimal | None, name: str) -> Decimal:
    value = _amount(value, name)
    if value <= _ZERO:
        raise ValueError(f"{name} must be positive, got {value}")
    return value


def loss_amount(pnl: Decimal) -> Decimal:
    """The loss in a P&L (or in the change a Greek states), as a positive amount: 0 when it is a gain."""
    return max(-pnl, _ZERO)


def pct_pair(amount: Decimal, base: Decimal) -> Ratio:
    """``amount`` as a % of ``base``. The caller's one comparison refuses a base that is not positive with its own
    reason, so it is not checked here."""
    return amount * _HUNDRED, base


def loss_pct_pair(pnl: Decimal, base: Decimal) -> Ratio:
    """T-14: a P&L change as a signed loss % of ``base``: a gain is a negative loss, so it never reaches a limit."""
    return pct_pair(-pnl, base)


def loss_pct_of_max_loss(pnl: Decimal | None, max_loss: Decimal | None) -> Ratio:
    return max(-_amount(pnl, "pnl"), _ZERO) * _HUNDRED, _denominator(max_loss, "max_loss")


def profit_pct_of_max_profit(pnl: Decimal | None, max_profit: Decimal | None) -> Ratio:
    return max(_amount(pnl, "pnl"), _ZERO) * _HUNDRED, _denominator(max_profit, "max_profit")


def loss_pct_of_margin(pnl: Decimal | None, margin: Decimal | None) -> Ratio:
    return max(-_amount(pnl, "pnl"), _ZERO) * _HUNDRED, _denominator(margin, "margin")


def premium_left_per_cost(premium_left: Decimal | None, adjustment_cost: Decimal | None) -> Ratio:
    left = _amount(premium_left, "premium_left")
    if left < _ZERO:
        raise ValueError(f"premium_left must be >= 0 (net long premium has nothing to earn), got {left}")
    return left, _denominator(adjustment_cost, "adjustment_cost")


def position_total(legs: Sequence[tuple[Greeks, Action, int, int | None]]) -> Greeks:
    """The position's Greeks in rupees: per-unit x lots x that leg's lot size x sign (``position_greeks``) summed by
    ``greeks_total`` (one engine sum, ADR-008). No leg, or a lot count or lot size that is not a positive int ->
    ValueError."""
    if not legs:
        raise ValueError("no leg to sum")
    rows = []
    for greeks, action, lots, lot_size in legs:
        rows.append(position_greeks(greeks, action, _units(lots, lot_size)))
    return greeks_total(rows)


def side_value_ratio(legs: Sequence[tuple[str, Action, int, int | None, Decimal | None]]) -> Ratio:
    """T-05 (ADR-280 (2)): each side's value = (its SELL legs' LTP minus its BUY legs' LTP) x lots x own lot size, for
    the CE side and the PE side; ``(larger, smaller)``. Example: CE SELL 120 / BUY 40 and PE SELL 30 / BUY 10, 1 lot
    of 75: CE 6000, PE 1500 -> 6000 / 1500 = 4. A leg unpriced, a side worth 0 or less -> ValueError."""
    side = {"CE": _ZERO, "PE": _ZERO}
    for kind, action, lots, lot_size, ltp in legs:
        if kind not in side:
            raise ValueError(f"kind must be CE or PE, got {kind!r}")
        price = _amount(ltp, "ltp")
        side[kind] += price * _units(lots, lot_size) * (1 if action is Action.SELL else -1)
    small, large = sorted(side.values())
    return large, _denominator(small, "side_value")


def credit_received(legs: Sequence[tuple[Action, int, int | None, Decimal | None]]) -> Decimal:
    """T-06b (ADR-280 (3)): the open legs' net entry premium, (SELL entry - BUY entry) x lots x own lot size (a debit
    is negative). A leg without an entry price -> ValueError."""
    return sum((_amount(entry, "entry") * _units(lots, lot_size) * (1 if action is Action.SELL else -1)
                for action, lots, lot_size, entry in legs), _ZERO)


def loss_per_credit(pnl: Decimal | None, credit: Decimal | None) -> Ratio:
    return max(-_amount(pnl, "pnl"), _ZERO), _denominator(credit, "credit")


def margin_used_pct(margin: Decimal | None, available: Decimal | None) -> Ratio:
    used = _denominator(margin, "margin")
    return used * _HUNDRED, _denominator(used + _amount(available, "available"), "margin_room")


def _units(lots: object, lot_size: object) -> int:
    """One leg's units; a lot count or a lot size that is not a positive int -> ValueError (never a stand-in)."""
    for name, count in (("lots", lots), ("lot_size", lot_size)):
        if type(count) is not int or count <= 0:
            raise ValueError(f"{name} must be a positive int, got {count!r}")
    return lots * lot_size  # type: ignore[operator]  # both proven ints above


def net_delta_per_lot(legs: Sequence[tuple[Greeks, Action, int, int | None]]) -> Ratio:
    """S-02 (ADR-240 (3), ADR-348): the position's net delta per lot as ``(|net delta|, units of the largest leg)``.

    Each leg is ``(per-unit engine Greeks, BUY / SELL, lots, its own lot size)``; it is signed and scaled by the
    table's own ``position_greeks`` (per-unit x units x sign) and summed by ``greeks_total`` (one engine sum,
    ADR-008). With one lot size this is |net delta in lots| / lots of the largest leg; with two (75 and 65) the units
    decide, so a 75-lot contract weighs more than a 65-lot one. Example (one lot size): SELL 2 lots of a 0.35 call,
    BUY 2 lots of a 0.20 call, SELL 2 lots of a -0.10 put, BUY 2 lots of a -0.05 put: net (-0.70 + 0.40 + 0.20 - 0.10)
    = -0.20 lots of delta, per lot 0.20 / 2 = 0.10. No leg, a lot count or lot size that is not a positive int, or a
    non-finite delta is refused with ValueError (never a zero)."""
    total = position_total(legs)
    return abs(total.delta), Decimal(max(_units(lots, lot_size) for _, _, lots, lot_size in legs))

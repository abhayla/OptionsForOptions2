"""The one home of the two-decimal step (ADR-008: money is exact `Decimal`, never float).

Standard library only. `tests/test_one_home_constants.py` fails when `Decimal("0.01")` is written anywhere else
under `backend/`.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Final

#: One hundredth: the two-decimal step of quantities that are not rupees (index points, strikes, percentages) and the
#: 1% fraction cap of charge rates.
HUNDREDTH: Final = Decimal("0.01")
#: One paisa: the step of every rupee amount and premium.
PAISE: Final = HUNDREDTH


def to_paise(value: Decimal) -> Decimal:
    """The single rounding point for money leaving the server on the trade page totals and the adjustment review."""
    return value.quantize(PAISE)


def shown_price(value: Decimal) -> Decimal:
    """A price as the paper reply SHOWS it: rounded HALF-UP to the paisa. The one rounding of the paper book's average
    entry and exit, so a screen's price and the server's comparison of it can never disagree (GC-ICLIVE-B D-15)."""
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def paise_half_up(value: Decimal) -> Decimal:
    """A rupee amount rounded HALF-UP to the paisa, never -0.00 (the order preview's figures)."""
    return value.quantize(PAISE, rounding=ROUND_HALF_UP) + 0


#: A decimal tail longer than this many places comes only from a division, never from a stored or typed figure.
TAIL_PLACES: Final = 15
_NOISE = Decimal(1).scaleb(-TAIL_PLACES)
_PAISE_PLACES: Final = 2


def without_division_noise(value: Decimal) -> Decimal:
    """A rupee figure worked out from a non-terminating average (three fills: 39.1466...67 x 195) carries a
    tail far below
    any real amount. Within 1e-15 of whole paise it IS that amount and comes back as it; every other value is returned
    as it is, so a real part of a paisa is never rounded away."""
    if not value.is_finite() or value.as_tuple().exponent >= -_PAISE_PLACES:  # type: ignore[operator] - finite: an int
        return value
    paise = value.quantize(PAISE, rounding=ROUND_HALF_UP)
    return paise + 0 if abs(value - paise) < _NOISE else value


def zerodha_paise(value: Decimal | int) -> Decimal:
    """One Kite money figure rounded HALF-UP to the paisa (ADR-099, ADR-101), where the figure is parsed.

    Kite's replies carry float noise (68498.85000000001); read with `parse_float=Decimal` the tail is kept exactly, and
    a gate that compares it unrounded shows a shortfall that does not exist. Only a finite `Decimal` or `int` is
    accepted: a float or a string raises `TypeError`, NaN / Infinity or a figure too large to round raise `ValueError`.
    A tiny negative figure never comes back as -0.00 (adding zero gives +0.00)."""
    if type(value) is not Decimal and type(value) is not int:
        raise TypeError(f"a Kite money figure must be Decimal or int, got {type(value).__name__}")
    amount = Decimal(value)
    if not amount.is_finite():
        raise ValueError("a Kite money figure must be finite")
    try:
        return amount.quantize(PAISE, rounding=ROUND_HALF_UP) + 0
    except InvalidOperation:  # too many digits to hold at the paisa (1e26 and above)
        raise ValueError("a Kite money figure is too large to round to the paisa") from None

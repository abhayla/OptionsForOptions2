"""ADR-262: where the ready-made Short Iron Condor places its strikes, by the user's method. Pure and clock-free.

- delta: on each side, the listed OTM strike whose |delta| is nearest the target.
- sd: spot -/+ value x SD to expiry (in points, supplied by the caller), nearest listed strike.
- points: spot -/+ value, nearest listed strike.

TIES: when two strikes are equally near the target, the one FURTHER FROM SPOT is taken (delta, sd and points alike).
The bought (wing) strikes are exactly the sold strike -/+ the wing width; one not listed refuses, never a neighbour.

Delta with no usable greeks places by ``fallback_points`` and says so (``fell_back``). "Usable" on each side: there is
a delta, and the listed neighbour that could be nearer the target has one too (otherwise greeks that stop short of the
target would silently pick the edge of what is known). Both sides fall back together.

The values and their defaults belong to the caller's settings; none is defaulted here.
"""
from __future__ import annotations

import datetime
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from ofo.engine.legs import Instrument
from ofo.strategy.model import Template
from ofo.strategy.placement import Market, PlacedLeg, PlacementRefused, Refusal, _usable_spot


class CondorMethod(StrEnum):
    DELTA = "delta"
    SD = "sd"
    POINTS = "points"


@dataclass(frozen=True)
class CondorPlacement:
    legs: tuple[PlacedLeg, ...]  # in the template's leg order
    method: CondorMethod  # the method that placed the sold strikes
    fell_back: bool  # True: delta was asked for and points was used (no greeks)


def _nearest(level: Decimal, spot: Decimal, listed: Collection[Decimal]) -> Decimal:
    if not listed:
        raise PlacementRefused(Refusal.STRIKE_NOT_LISTED)
    return min(listed, key=lambda k: (abs(k - level), -abs(k - spot)))


def _by_delta(target: Decimal, spot: Decimal, otm: list[Decimal],
              deltas: Mapping[Decimal, Decimal | None] | None) -> Decimal | None:
    """``otm`` runs from spot outwards. None when the greeks cannot say which strike is nearest."""
    known = {k: abs(d) for k in otm if deltas and (d := deltas.get(k)) is not None}
    if not known:
        return None
    chosen = min(known, key=lambda k: (abs(known[k] - target), -abs(k - spot)))
    i = otm.index(chosen)
    beside = i + 1 if known[chosen] > target else (i - 1 if known[chosen] < target else i)
    if 0 <= beside < len(otm) and otm[beside] not in known:
        return None
    return chosen


def delta_reached(target: Decimal, spot: Decimal, listed_strikes: Collection[Decimal],
                  call_deltas: Mapping[Decimal, Decimal | None] | None,
                  put_deltas: Mapping[Decimal, Decimal | None] | None) -> bool:
    """True when the greeks can say the nearest strike to ``target`` on BOTH sides."""
    return (_by_delta(target, spot, sorted((k for k in listed_strikes if k < spot), reverse=True), put_deltas)
            is not None
            and _by_delta(target, spot, sorted(k for k in listed_strikes if k > spot), call_deltas) is not None)


def place_condor(template: Template, expiry: datetime.date, market: Market,  # noqa: PLR0913
                 listed_strikes: Collection[Decimal], *, method: CondorMethod | str, value: Decimal,
                 wing_width: Decimal, fallback_points: Decimal,
                 call_deltas: Mapping[Decimal, Decimal | None] | None = None,
                 put_deltas: Mapping[Decimal, Decimal | None] | None = None,
                 sd_points: Decimal | None = None) -> CondorPlacement:
    """The ``iron_condor`` template's four legs at ADR-262 strikes, or ``PlacementRefused`` (nothing placed).

    ``value``: the delta target (a fraction), the SD multiple, or the points. ``sd_points``: one SD to expiry in points
    (``ExpectedMove.exact_points``). Bad settings values raise ``ValueError``.
    """
    method = CondorMethod(method)
    if value <= 0 or (method is CondorMethod.DELTA and value >= 1) or wing_width <= 0 or fallback_points <= 0:
        raise ValueError(f"condor placement: bad value {value}, width {wing_width} or fallback {fallback_points}")
    spot = _usable_spot(market)
    put = call = None
    used = method
    if method is CondorMethod.DELTA:
        put = _by_delta(value, spot, sorted((k for k in listed_strikes if k < spot), reverse=True), put_deltas)
        call = _by_delta(value, spot, sorted(k for k in listed_strikes if k > spot), call_deltas)
    if put is None or call is None:
        if method is CondorMethod.SD:
            if sd_points is None or sd_points <= 0:
                raise PlacementRefused(Refusal.SD_UNAVAILABLE)
            away = value * sd_points
        else:
            used = CondorMethod.POINTS
            away = value if method is CondorMethod.POINTS else fallback_points
        put = _nearest(spot - away, spot, listed_strikes)
        call = _nearest(spot + away, spot, listed_strikes)
    if not put < spot < call:  # sold strikes OTM; this also keeps the put below the call (template constraint)
        raise PlacementRefused(Refusal.SOLD_NOT_OTM)
    strikes = {"long_put": put - wing_width, "short_put": put, "short_call": call, "long_call": call + wing_width}
    if any(k not in listed_strikes for k in strikes.values()):
        raise PlacementRefused(Refusal.STRIKE_NOT_LISTED)
    legs = tuple(PlacedLeg(leg.action, Instrument(leg.instrument), strikes[leg.name], expiry) for leg in template.legs)
    return CondorPlacement(legs, used, used is not method)

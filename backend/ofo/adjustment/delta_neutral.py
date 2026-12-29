"""A-23 delta-neutral helper: figures only, no trade (GC-IC1 step 4a; ADR-003 decision support, ADR-008 exact Decimal).

Spec basis: brief GC-IC1 4a "the position's net delta now (engine Greeks summed over the legs, as the Greeks total)
and, to bring it to 0, the lots of the nearest-ATM option of the needed type or the lots of the index future (exact
Decimal, rounded to whole lots, the remaining delta after rounding stated)". Sensibull study catalogue-raw line 55
(per-leg delta and a Total).

The per-unit deltas come from the caller, UNROUNDED, read from the ONE engine (``ofo.engine.model`` Greeks); nothing
here prices an option. Net delta = sum over legs of (+1 BUY / -1 SELL) x lots x that leg's own lot size x its per-unit
delta: rupees per index point for the whole position, the unit of the delta left after a hedge too.

Answer states: every leg has a delta -> the figures; a leg with no delta (no IV) -> ``NotKnown`` naming that leg (never
0); the ATM option's delta not known or 0 (0.0000 at 4 dp) -> the option figure is None and the future figure still
given; a lot size below 1 -> ValueError; the index future's lot size not known (none listed) -> the future figure
is None (ADR-349). The lots of an option or future are counted in THAT contract's lot size. Lots are
SIGNED: positive = held long, negative = held short (a figure, never an instruction).
Rounding: lots to the nearest whole lot, halves away from zero (``ROUND_HALF_UP`` on the magnitude); each delta once,
to 4 dp, on the answer.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from ofo.engine.adjust_money import sum_amounts
from ofo.engine.legs import Action
from ofo.engine.position import round_greek, round_greek_total, signed_position

FUTURE_DELTA = Decimal(1)  # an index future moves one point per index point


@dataclass(frozen=True)
class LegDelta:
    ref: str  # the leg as shown ("SELL 23500 CE"), named in a NotKnown
    side: str  # BUY / SELL
    lots: int
    delta: Decimal | None  # per unit, from the engine; None = no IV for this leg
    lot: int = field(kw_only=True)  # this contract's own lot size


@dataclass(frozen=True)
class AtmOption:
    """The nearest-ATM option of one type: its per-unit delta (None = not known) and its own lot size."""

    delta: Decimal | None
    lot: int


@dataclass(frozen=True)
class NotKnown:
    leg: str


@dataclass(frozen=True)
class Hedge:
    lots: int  # signed: + long, - short
    remaining: Decimal  # the net delta left after these lots


@dataclass(frozen=True)
class Figures:
    net_delta: Decimal
    option_type: str  # CE when the position needs delta added, PE when it needs delta taken away
    option: Hedge | None  # None: the ATM option's delta is not known (or 0)
    future: Hedge | None  # None: no index future is listed, so its lot size is not known


def _lots(need: Decimal, per_lot: Decimal) -> int:
    raw = need / per_lot
    whole = abs(raw).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return int(whole if raw >= 0 else -whole)


def _hedge(net: Decimal, unit: Decimal, lot: int) -> Hedge:
    n = _lots(-net, unit * lot)
    return Hedge(n, round_greek_total(net + n * lot * unit))


def figures(legs: Sequence[LegDelta], atm_ce: AtmOption | None, atm_pe: AtmOption | None,
            future_lot: int | None) -> Figures | NotKnown:
    """The A-23 figures of a position (module docstring)."""
    for lot in (*(x.lot for x in legs), *(x.lot for x in (atm_ce, atm_pe) if x is not None),
                *(() if future_lot is None else (future_lot,))):
        if lot < 1:
            raise ValueError(f"a lot size must be at least 1, not {lot}")
    rows: list[Decimal] = []
    for leg in legs:
        if leg.delta is None:
            return NotKnown(leg.ref)
        rows.append(signed_position(leg.delta, Action(leg.side), leg.lots * leg.lot))
    net = sum_amounts(rows)  # ADR-008: the engine signs and sums
    need = -net
    option_type = "CE" if round_greek_total(need) >= 0 else "PE"  # a net shown as 0 is 0, whatever its float remainder
    atm = atm_ce if option_type == "CE" else atm_pe
    option = None
    if atm is not None and atm.delta is not None and round_greek(atm.delta) != 0:
        option = _hedge(net, atm.delta, atm.lot)  # a delta shown as 0.0000 is 0; the figures use it unrounded
    return Figures(round_greek_total(net), option_type, option,
                   None if future_lot is None else _hedge(net, FUTURE_DELTA, future_lot))

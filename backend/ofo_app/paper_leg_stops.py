"""#774 (ADR-330 (42), ADR-016..019): the leg stops a basket takes away, said before Confirm and done at Confirm.

A leg stop is a premium level of ONE option contract (ofo.tracking.stops). When a basket closes that contract and some
other leg stays open (Change expiry, a strike step, Shift, Width: exit A + add A'), the stop has nothing to watch; the
same level means another thing on A' (it may already be crossed), so it is NOT re-pointed (fail closed) and it is not
left to vanish at the monitor's next tick: ``leaving`` names it, the confirm preview lists it and the order route
cancels it in the transaction that stores the orders. ONE function for both, so the preview is what the route does.
Pure; no clock, no database.
"""
from __future__ import annotations

import datetime
from collections.abc import Collection, Iterable, Mapping
from decimal import Decimal

from ofo.adjustment.preferences import STOP_CLOSES_WING
from ofo.engine.legs import Instrument
from ofo.settings import value_of
from ofo.tracking.stops import Trigger

#: contract id -> (instrument type, strike, expiry)
Legs = Mapping[int, tuple[str, "Decimal | None", "datetime.date"]]


def close_wing_default(values: Mapping[str, Decimal]) -> bool:
    """ADR-257, ADR-358: whether the tick box starts ticked, from the signed-in user's values (1 Ticked, 2 Not
    ticked). THE one reader of the preference; it sets only the box's start and the POST's omitted field."""
    return value_of(values, STOP_CLOSES_WING) == 1


def nearest_wing(sold: int, net: Mapping[int, int], legs: Legs) -> int | None:
    """ADR-257 (defaults ADR-345): the protective bought option of a SOLD option: open long, same type and expiry,
    further out of the money, nearest strike first. None: the leg is not a sold option, or nothing protects it."""
    if net.get(sold, 0) >= 0 or sold not in legs:
        return None
    kind, strike, expiry = legs[sold]
    if kind not in (Instrument.CE, Instrument.PE) or strike is None:
        return None
    sign = 1 if kind == Instrument.CE else -1
    found: list[tuple[Decimal, int]] = []
    for cid, quantity in net.items():
        if quantity <= 0 or cid not in legs:
            continue
        other_kind, other_strike, other_expiry = legs[cid]
        if other_kind == kind and other_expiry == expiry and other_strike is not None:
            further = sign * (other_strike - strike)
            if further > 0:
                found.append((further, cid))
    return min(found)[1] if found else None


def wing_close_quantity(sold: int, wing: int, net: Mapping[int, int], legs: Legs) -> int:
    """ADR-345 (2): the units of ``wing`` that may close with ``sold``: never a bought unit another open sold leg of
    the same type and expiry needs. A sold leg that cannot be identified: 0 (nothing bought is called spare)."""
    if any(q < 0 and cid not in legs for cid, q in net.items()):
        return 0
    kind, _, expiry = legs[sold]
    same = [cid for cid in net if cid in legs and (legs[cid][0], legs[cid][2]) == (kind, expiry)]
    bought = sum(net[cid] for cid in same if net[cid] > 0)  # contract units, not money
    others = sum(-net[cid] for cid in same if net[cid] < 0 and cid != sold)
    return max(0, min(-net[sold], net[wing], bought - others))


def wing_of(sold: int, net: Mapping[int, int], legs: Legs) -> int | None:
    """The wing that would close with ``sold``: ``nearest_wing`` when some of it is spare, else None."""
    wing = nearest_wing(sold, net, legs)
    return wing if wing is not None and wing_close_quantity(sold, wing, net, legs) > 0 else None


def leaving(armed: Iterable[Trigger], open_after: Collection[int]) -> list[Trigger]:
    """The armed leg stops whose contract is not open after the basket, while some leg is (every leg closing is the
    existing rule: every trigger of a flat strategy is cancelled, ADR-317). In trigger-id order."""
    if not open_after:
        return []
    return sorted((t for t in armed if t.kind == "leg_stop" and t.contract_id not in open_after), key=lambda t: t.id)

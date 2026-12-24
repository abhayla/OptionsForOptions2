"""The line that says how many units of a position have no cover, whatever the cause (ADR-364 (5), proposed).

Shown wherever Max Loss is, and on the plan sheet: two lot sizes, fewer lots bought than sold, a bought leg sold off, or
cover that expired all leave units nothing protects. The engine counts them (``extremes.bare_sides``); a screen prints
the sentence as sent. Where the screen already says the loss is unlimited the line is left out, never said twice.
"""
from __future__ import annotations

import datetime
from collections.abc import Iterable
from typing import Any

from ofo.engine.extremes import CoverLeg, bare_sides
from ofo.engine.legs import Instrument
from ofo.errors.explanations import ExplanationText, join_explanations, render_explanation


def no_cover_text(underlying: str, legs: Iterable[CoverLeg], *, says_unlimited: bool = False) -> ExplanationText | None:
    """One sentence per side, the side that loses as the index rises first; None when every unit has cover, or when the
    Max Loss beside it already reads unlimited (``says_unlimited``). The upper side loses without limit; the lower one
    loses until the index is at zero. ``legs``: signed units of the legs still trading."""
    if says_unlimited:
        return None
    lines = []
    for side, bare in bare_sides(legs).items():
        name = "call" if side is Instrument.CE else "put"
        kind = name if not bare.futures else f"{name}_and_future" if bare.options else f"{name}_side_future"
        index = {} if side is Instrument.CE else {"index": underlying}
        lines.append(render_explanation(f"no_cover_{kind}", units=str(bare.units), **index))
    return join_explanations(lines, " ") if lines else None


def position_no_cover_text(underlying: str, legs: Iterable[Any], today: datetime.date, *,
                           says_unlimited: bool = False) -> ExplanationText | None:
    """The same for adjustment ``PositionLeg``s; a leg that expired before ``today`` is not counted."""
    return no_cover_text(underlying, [(Instrument(x.type), x.expiry, x.units if x.side == "BUY" else -x.units)
                                      for x in legs if x.expiry >= today], says_unlimited=says_unlimited)

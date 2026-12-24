"""The line that says how many sold units have no cover because two expiries have two lot sizes (ADR-364 (5), proposed).

Shown wherever Max Loss is: with legs on more than one expiry no maximum can be worked out, so no figure there counts
those units. The engine counts them (``extremes.lot_size_shortfall``); a screen prints the sentence as sent.
"""
from __future__ import annotations

import datetime
from collections.abc import Iterable
from typing import Any

from ofo.engine.extremes import HeldLeg, lot_size_shortfall
from ofo.engine.legs import Instrument
from ofo.errors.explanations import ExplanationText, join_explanations, render_explanation


def no_cover_text(underlying: str, legs: Iterable[HeldLeg]) -> ExplanationText | None:
    """One sentence per option type, calls first; None when every sold unit has cover or other words already say it. A
    sold call loses without limit as the index rises; a sold put loses until the index is at zero."""
    bare = lot_size_shortfall(legs)
    lines = []
    if Instrument.CE in bare:
        lines.append(render_explanation("no_cover_call", units=str(bare[Instrument.CE])))
    if Instrument.PE in bare:
        lines.append(render_explanation("no_cover_put", units=str(bare[Instrument.PE]), index=underlying))
    return join_explanations(lines, " ") if lines else None


def position_no_cover_text(underlying: str, legs: Iterable[Any], today: datetime.date) -> ExplanationText | None:
    """The same for adjustment ``PositionLeg``s; a leg that expired before ``today`` is not counted."""
    return no_cover_text(underlying, [(Instrument(x.type), x.expiry, x.units if x.side == "BUY" else -x.units, x.lot)
                                      for x in legs if x.expiry >= today])

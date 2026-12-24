"""An open leg whose contract has expired but is not settled yet (ADR-362, proposed; REQ-109 AC-7).

"When the official close cannot be read from an allow-listed source the leg stays open with "settlement price not
available", never a guessed value" (AC-7). Such a leg can never be exited and never gets a live price again, so it must
not hold back the legs that still trade. This module only says WHICH open legs those are and words them; it prices
nothing and writes nothing.

- ``is_past_expiry``: the one expiry rule (``ofo.reconciliation.settlement.is_expired``): the expiry date is over, or it
  is today and the close has passed. A leg that merely has no quote, was delisted, or whose contract has no stored row
  is NOT expired: it is a live leg without a price and blocks an exit as before.
- ``split``: (the legs still trading, the expired ones), both in the order given.
- ``waiting_line``: which legs wait and why; ``exit_line``: the same beside a fired exit, naming every live sold leg
  whose cover was an expired bought leg (never left without its cover in silence).
"""
from __future__ import annotations

import datetime
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ofo.engine.legs import Instrument
from ofo.errors.explanations import ExplanationText, render_explanation
from ofo.instruments.models import FUTURE_TYPE
from ofo.reconciliation.settlement import is_expired
from ofo.timeutil import IST, SESSION_CLOSE

#: the wordings ``waiting_line`` gives (a store reads a nested line back through these ids)
WAITING_TEMPLATES = ("expired_leg_waiting", "expired_legs_waiting")


def is_past_expiry(contract: Any, now: datetime.datetime) -> bool:
    """``contract``: a ``tracked_contracts.TrackedContract``. No stored row or no expiry date: False (not known)."""
    if contract is None or contract.stored is None:
        return False
    c = contract.stored.listed.contract
    if c.expiry is None or c.instrument_type not in (FUTURE_TYPE, Instrument.CE.value, Instrument.PE.value):
        return False
    return is_expired((c.name, Instrument(c.instrument_type), c.strike, c.expiry), now)


def settle_time(expiry: datetime.date) -> datetime.datetime:
    """A settle order is placed at the exchange's 15:30 IST close of the expiry day."""
    return datetime.datetime.combine(expiry, SESSION_CLOSE, IST)


def signed(closing: Mapping[int, tuple[str, int]]) -> dict[int, int]:
    """Contract id -> signed open quantity (long above 0) of legs given as (the side that closes it, units)."""
    return {c: units if side == "SELL" else -units for c, (side, units) in closing.items()}


def split(contract_ids: Iterable[int], found: Mapping[int, Any],
          now: datetime.datetime) -> tuple[list[int], list[int]]:
    ids = list(contract_ids)
    gone = [c for c in ids if is_past_expiry(found.get(c), now)]
    return [c for c in ids if c not in gone], gone


def _joined(names: Sequence[ExplanationText]) -> ExplanationText:
    joined = names[0]
    for name in names[1:]:
        joined = render_explanation("paper_alert_legs", rest=joined, leg=name)  # the reviewed ", " join
    return joined


def waiting_line(names: Sequence[ExplanationText]) -> ExplanationText:
    """``names``: the expired legs' contract texts, at least one."""
    return render_explanation("expired_leg_waiting" if len(names) == 1 else "expired_legs_waiting",
                              legs=_joined(names))


def uncovered(net: Mapping[int, int], found: Mapping[int, Any], live: Sequence[int], gone: Sequence[int]) -> list[int]:
    """The live SOLD options an expired leg covered: a call by an expired bought call or future, a put by an expired
    bought put or sold future. ``net``: contract id -> signed open quantity (long above 0)."""
    def kind(cid: int) -> str:
        return found[cid].stored.listed.contract.instrument_type

    covered = {("CE" if net[g] > 0 else "PE") if kind(g) == FUTURE_TYPE else kind(g)
               for g in gone if net[g] > 0 or kind(g) == FUTURE_TYPE}
    return [c for c in live if net[c] < 0 and found[c].stored is not None and kind(c) in covered]


def exit_line(net: Mapping[int, int], found: Mapping[int, Any], live_gone: tuple[Sequence[int], Sequence[int]],
              texts: Mapping[int, ExplanationText], *, exited: bool) -> ExplanationText | None:
    """The line beside a fired index exit; None when no leg waits. ``exited``: True = the app closed the live legs
    (paper), False = it only recorded them (a real position: nothing is sent)."""
    live, gone = live_gone
    if not gone:
        return None
    line = waiting_line([texts[g] for g in gone])
    sold = uncovered(net, found, live, gone)
    if sold:
        line = render_explanation("expired_leg_was_cover" if exited else "expired_leg_was_cover_real", waiting=line,
                                  sold=_joined([texts[c] for c in sold]))
    return render_explanation("exit_ran_on_live_legs" if exited else "exit_reached_on_live_legs", waiting=line)

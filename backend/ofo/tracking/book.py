"""The paper order book shown as tracking legs: one leg per contract (GC-TP step 1a part 4; REQ-109 AC-4; ADR-207).

Spec basis: REQ-109 AC-4 "The one engine derives the net position per contract from the orders". Every figure here comes
from ofo.engine.orderbook.lifecycles; this module only picks which of its values a leg shows.

- One leg per contract, in the order of the contract's first order: its LAST lifecycle (open -> flat, ADR-321 (6)), the
  same row as the legs table's (ADR-328 (3)); lifecycles closed before it are the tracking reply's ``earlier_legs``.
- An open contract (net not 0): side = the side of its net, quantity = its open quantity, average = the engine's exact
  average; its booked part (a partial exit) stays in the book's booked figure.
- A flat contract (net 0, exited): the whole closed lifecycle, however many exits closed it: the side that opened it,
  every unit it opened, its average entry and average exit, and the time of its last exit.
Answer states: no orders -> refused (ValueError, the engine's); open / partly exited / fully exited as above.
Standard library only; no clock is read here.
"""
from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from ofo.tracking.orderbook import PaperOrder, Side, lifecycles


@dataclass(frozen=True)
class ContractLeg:
    instrument_id: str  # the order book's key (the stored contract id)
    side: Side
    quantity: int  # open quantity; for an exited contract all the units its last lifecycle opened (and closed)
    average: Decimal  # exact (display rounds)
    entry_at: datetime.datetime  # the first order of the lifecycle shown (a reopening or a flip starts a new one)
    exit_price: Decimal | None  # set only when exited (net 0): the exact average exit (display rounds)
    exited_at: datetime.datetime | None
    booked: Decimal  # every closed part of the lifecycle shown, exact
    exit_fills: int = 0  # how many exit orders ``exit_price`` is the average of; 0 while open

    @property
    def exited(self) -> bool:
        return self.exit_price is not None


def _side(net: int) -> Side:
    return "BUY" if net > 0 else "SELL"


def contract_legs(orders: Sequence[PaperOrder]) -> tuple[ContractLeg, ...]:
    """The legs of a paper book (module docstring), in the order of each contract's first order."""
    view = lifecycles(orders, {})
    last_closed = {c.instrument_id: c for c in view.closed}  # in closing order: the last one stays
    legs = []
    for p in view.positions:
        if p.net_quantity != 0 and p.average is not None:
            legs.append(ContractLeg(p.instrument_id, _side(p.net_quantity), abs(p.net_quantity), p.average,
                                    p.first_at, None, None, p.booked))
            continue
        c = last_closed[p.instrument_id]
        legs.append(ContractLeg(c.instrument_id, c.side, c.quantity, c.average_entry, c.opened_at, c.average_exit,
                                c.closed_at, c.booked, c.exit_fills))
    return tuple(legs)

"""REQ-163 (ADR-214, ADR-008, F-74): a strategy's adjustment history and its whole-trade totals, from its orders.

Spec basis: REQ-163 AC-1 (the entry, then each adjustment with its time, orders, cash in or out, booked P&L, why and
fill state; a paper strategy shows "Paper - not sent to Zerodha" in place of a fill state), AC-2 (whole-trade totals,
each computed by the one engine and equal to the sum of its rows), AC-3 (an adjustment whose fills Zerodha has not
confirmed, or whose answer failed, is listed with that state and its booked P&L "pending", never in the totals);
REQ-109 AC-4 (the order book; the engine's average-price rule); REQ-112 AC-3 (fill states only from Zerodha's fills).

Batch rule (measured, GC-ADJ2 step 6): one placement request stores every one of its orders with ONE ``placed_at``
(``routes.paper.place_paper_orders`` sets ``placed_at = now()`` once per call). ``scripts/seed_scenario.py``
``placement_batches`` places a scenario as it was traded: one entry batch at the entry clock (every leg with no
``opened_by``), then one batch per adjustment at ``position.adjustment_times[n]`` (its exits, then the legs it
opened); ADJ-13 = entry (4 opens, 28 Oct 10:00) + adjustment 1 (2 exits + 2 opens, 29 Oct 11:00). So a step is every
order sharing one ``placed_at`` (whatever the id order), steps in time order. The first step is the entry; each later
one an adjustment. Inside a step, ``settle`` and ``stop`` orders form their own row, labelled by kind (server-written,
not the user's change). Inside a row, EXITS ARE APPLIED BEFORE OPENS (an exit closes what the earlier steps held, at
that average; an open in the same batch never changes the average an exit books at).

Per row:
- cash: of the OPTION orders only (the generator's credit rule, tests/adjust_scenarios_gen.py ``open_cash``: a
  future is not premium): SELL price x qty in, BUY price x qty out (``adjust_money.trade_credit``).
- booked: the P&L of the legs the row closes, each at the engine's average entry of that contract just before the
  closing order (``ofo.tracking.orderbook.net_positions``) through ``adjust_money.closed_booked`` (no new formula).
- charges: the sum of the caller's per-order charges (``ofo.charges.paper_charges``), exact; None when not given.
- why: the rule id of the suggestion the row acted on (the caller reads the link: an acted-on record names the paper
  orders its basket placed, ``ofo_app.playbook_store.link_orders``); None = "Your own change".
- fill: ``paper`` / ``confirmed`` / ``unconfirmed`` / ``failed``. Any order unconfirmed or failed makes the row that
  state (failed first); its booked is None ("pending") and the row is left out of every total, and its orders out of
  the position the totals are read from (an unfilled order holds nothing).

Totals (the filled rows only): booked (sum of rows; asserted equal to the engine book's booked), credit collected
(sum of rows' cash; asserted equal to the engine's cash of the option orders), open P&L (the engine's unbooked of the
open contracts at the live prices, futures included), P&L (booked + open; asserted equal to the engine's total),
premium still left (``adjust_money.premium_left`` over the OPEN OPTION contracts at the live prices, the generator's
``premium_left`` rule), adjustments used (filled adjustment rows) of the plan's maximum (None when the caller has
none), charges (sum of rows; None when any row's is None). A total that does not equal the sum of its rows raises
``HistoryMismatch``: a figure that does not add up is never shown.

Reasons (``open_reason`` for open P&L and P&L, ``premium_reason`` for premium left; None when the figure is shown):
- ``pending``: any row is pending; the position after it is not known, so no open figure is invented.
- ``prices``: a live price is absent for an open contract (the reader's None-with-reason path).
- ``no_option_leg``: (premium only) no option contract is open.
- ``net_long_premium``: (premium only) the open options are net long premium (left below 0): there is no premium to
  earn, never a negative "premium still left to earn" (the generator's rule, debit books).

Answer states: no orders -> ``ValueError`` (the caller answers not found); a float or a price finer than a paisa ->
``ValueError`` (the engine's checks); a live price absent for an open contract -> the price-dependent totals None.
Standard library only; no clock is read here.
"""
from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Final, Literal

from ofo.engine.adjust_money import closed_booked, premium_left, trade_credit
from ofo.engine.orderbook import OrderKind, PaperOrder, Side, net_positions

FillState = Literal["paper", "confirmed", "unconfirmed", "failed"]
FILL_STATES: Final[tuple[FillState, ...]] = ("paper", "confirmed", "unconfirmed", "failed")
PENDING_FILLS: Final = frozenset({"unconfirmed", "failed"})
Step = Literal["entry", "adjustment", "settle", "stop"]
Reason = Literal["pending", "prices", "no_option_leg", "net_long_premium"]
OWN_KINDS: Final = frozenset({"settle", "stop"})  # each is its own row, labelled by kind

#: The words shown (paper fill, "Your own change", "pending") are catalogue texts (``adjust_history_*``), worded by
#: the route; nothing here is shown text.


class HistoryMismatch(ValueError):
    """A total does not equal the sum of its rows (REQ-163 AC-2): nothing is shown rather than a wrong figure."""


@dataclass(frozen=True)
class HistoryOrder:
    instrument_id: str
    side: Side
    quantity: int
    price: Decimal
    kind: OrderKind
    placed_at: datetime.datetime
    fill: FillState = "paper"
    rule_id: str | None = None  # the suggestion's rule id, when the order is linked to one
    is_option: bool = True  # False for a future: not premium (credit collected, premium left)

    def __post_init__(self) -> None:
        if not isinstance(self.placed_at, datetime.datetime):
            raise ValueError(f"placed_at must be a datetime, got {self.placed_at!r}")
        if type(self.is_option) is not bool:
            raise ValueError(f"is_option must be a bool, got {self.is_option!r}")
        if self.fill not in FILL_STATES:
            raise ValueError(f"a fill state is one of {FILL_STATES}, got {self.fill!r}")
        self.as_paper()  # refuses a bad side, kind, quantity or price (a float included)

    def as_paper(self) -> PaperOrder:
        return PaperOrder(self.instrument_id, self.side, self.quantity, self.price, self.kind, self.placed_at)


@dataclass(frozen=True)
class HistoryRow:
    step: Step
    number: int | None  # the adjustment's number (1, 2, ...); None for the entry, settle and stop rows
    at: datetime.datetime
    orders: tuple[HistoryOrder, ...]
    cash: Decimal  # + in, - out
    booked: Decimal | None  # None = pending (unconfirmed or failed fills)
    charges: Decimal | None
    fill: FillState
    rule_id: str | None  # None = "Your own change"
    #: ADR-255: the closing Exit all, or (ADR-358) a part exit its owner does not count: not an adjustment; "Exit"
    is_exit: bool = False

    @property
    def pending(self) -> bool:
        return self.fill in PENDING_FILLS


@dataclass(frozen=True)
class HistoryTotals:
    pnl: Decimal | None
    booked: Decimal
    open_pnl: Decimal | None
    credit: Decimal
    premium_left: Decimal | None
    adjustments_used: int
    adjustments_max: int | None
    charges: Decimal | None
    open_reason: Reason | None = None  # why open P&L and P&L are None
    premium_reason: Reason | None = None  # why premium left is None
    adjustment_charges: Decimal | None = None  # GC-ICGUIDE g23: charges of the adjustment rows (None: any unknown)
    #: GC-ICGUIDE g32: the same two figures without the closing batch (the last adjustment row, when it leaves nothing
    #: open): it is the exit, not an adjustment. ``adjustment_charges_before_exit`` None: any unknown.
    adjustments_before_exit: int = 0
    adjustment_charges_before_exit: Decimal | None = None


@dataclass(frozen=True)
class History:
    rows: tuple[HistoryRow, ...]
    totals: HistoryTotals


def _steps(orders: Sequence[HistoryOrder]) -> list[list[int]]:
    """Order indexes per row: runs of one ``placed_at`` (the batch rule), each split into its non-settle/stop part,
    then its settle part, then its stop part (empty parts dropped)."""
    by_time: dict[datetime.datetime, list[int]] = {}
    for i, o in enumerate(orders):  # every order of one placed_at, wherever its id falls (measured: the seed
        by_time.setdefault(o.placed_at, []).append(i)  # interleaves each history leg's open and exit ids)
    batches = [by_time[t] for t in sorted(by_time)]
    return [part for batch in batches
            for part in ([i for i in batch if orders[i].kind not in OWN_KINDS],
                         *([i for i in batch if orders[i].kind == k] for k in ("settle", "stop"))) if part]


def _row_fill(orders: Sequence[HistoryOrder]) -> FillState:
    states = {o.fill for o in orders}
    if "failed" in states:
        return "failed"
    if "unconfirmed" in states:
        return "unconfirmed"
    if len(states) != 1:
        raise ValueError(f"a step mixes paper and real fills: {sorted(states)}")
    return next(iter(states))


def _row_rule(orders: Sequence[HistoryOrder]) -> str | None:
    rules = {o.rule_id for o in orders if o.rule_id is not None}
    if len(rules) > 1:
        raise ValueError(f"one step is linked to several suggestions: {sorted(rules)}")
    return next(iter(rules), None)


def _closing(book: Sequence[PaperOrder], order: PaperOrder) -> tuple[str, Decimal, Decimal, int] | None:
    """The leg ``order`` closes, as closed_booked's (side, entry, exit, quantity), or None when it closes nothing."""
    if not book:
        return None
    found = [p for p in net_positions(book, {}).positions if p.instrument_id == order.instrument_id]
    if not found or found[0].net_quantity == 0 or found[0].average is None:
        return None
    net = found[0].net_quantity
    if (net > 0) == (order.side == "BUY"):
        return None  # same side: it adds
    return ("BUY" if net > 0 else "SELL", found[0].average, order.price, min(order.quantity, abs(net)))


def _check_inputs(orders: Sequence[HistoryOrder], adjustments_max: int | None,
                  per_order_charges: Sequence[Decimal] | None) -> None:
    if not orders:
        raise ValueError("an adjustment history needs at least one order")
    if per_order_charges is not None:
        if len(per_order_charges) != len(orders):
            raise ValueError("per_order_charges must be parallel to orders")
        for c in per_order_charges:
            if type(c) is not Decimal or not c.is_finite() or c < 0:
                raise ValueError(f"a charge is a finite Decimal of at least 0, got {c!r}")
    if len({o.placed_at.tzinfo is None for o in orders}) > 1:
        raise ValueError("placed_at mixes naive and timezone-aware times")
    if adjustments_max is not None and (type(adjustments_max) is not int or adjustments_max < 0):
        raise ValueError(f"adjustments_max is a whole number of at least 0, got {adjustments_max!r}")


def _booked(part: Sequence[HistoryOrder], filled: list[PaperOrder]) -> Decimal:
    """The row's booked P&L through closed_booked; appends the row's orders to ``filled`` in order."""
    closes = []
    for o in sorted(part, key=lambda x: x.kind != "exit"):  # exits before opens (module docstring)
        p = o.as_paper()
        leg = _closing(filled, p)
        if leg is not None:
            closes.append(leg)
        filled.append(p)
    return closed_booked(closes)


def adjustment_history(orders: Sequence[HistoryOrder], live_prices: Mapping[str, Decimal], *,
                       adjustments_max: int | None,
                       per_order_charges: Sequence[Decimal] | None = None,
                       part_exit_counts: bool = True) -> History:
    """The rows and totals of one strategy (module docstring). ``orders`` in placement order; ``live_prices`` the
    open contracts' current prices (an absent one -> the price-dependent totals None); ``per_order_charges``
    parallel to ``orders`` (None -> charges None). ``part_exit_counts`` False (ADR-358): a batch of exits only is not
    an adjustment (no number, ``is_exit``)."""
    _check_inputs(orders, adjustments_max, per_order_charges)
    for key, price in live_prices.items():
        if type(price) is not Decimal or not price.is_finite() or price <= 0:
            raise ValueError(f"live_prices[{key!r}] must be a finite Decimal above 0, got {price!r}"
                             " (a missing price is left out of live_prices)")
    filled: list[PaperOrder] = []  # the book of filled orders so far (the averages each close is booked at)
    rows: list[HistoryRow] = []
    adjustments = 0
    for index in _steps(orders):
        part = tuple(orders[i] for i in index)
        kind = part[0].kind
        step: Step = "settle" if kind == "settle" else "stop" if kind == "stop" else (
            "entry" if not rows else "adjustment")
        number = None
        part_exit = not part_exit_counts and step == "adjustment" and all(o.kind == "exit" for o in part)
        if step == "adjustment" and not part_exit:
            adjustments += 1
            number = adjustments
        fill = _row_fill(part)
        booked = None if fill in PENDING_FILLS else _booked(part, filled)
        charges = None if per_order_charges is None else sum((per_order_charges[i] for i in index), Decimal(0))
        rows.append(HistoryRow(step, number, part[0].placed_at, part,
                               trade_credit((o.side, o.price, o.quantity) for o in part if o.is_option), booked,
                               charges, fill,
                               _row_rule(part), is_exit=part_exit))
    options = {o.instrument_id for o in orders if o.is_option}
    totals = _totals(rows, filled, live_prices, adjustments_max, options)
    adjusting = [r.charges for r in rows if r.step == "adjustment" and not r.pending]
    cost = None if any(c is None for c in adjusting) else sum((c for c in adjusting if c is not None), Decimal(0))
    last = rows[-1] if rows else None
    closing = (last is not None and last.step == "adjustment" and not last.pending
               and all(p.net_quantity == 0 for p in net_positions(filled, {}).positions))
    # ADR-255: one count for the page, the limit and Completed
    made = totals.adjustments_used - (1 if closing and not last.is_exit else 0)
    if closing:
        rows[-1] = replace(rows[-1], is_exit=True)
    before_exit = cost if not closing or cost is None else (None if last.charges is None else cost - last.charges)
    return History(tuple(rows), replace(totals, adjustment_charges=cost, adjustments_before_exit=made,
                                        adjustments_used=made,
                                        adjustment_charges_before_exit=before_exit))


def _totals(rows: Sequence[HistoryRow], filled: Sequence[PaperOrder],
            live_prices: Mapping[str, Decimal], adjustments_max: int | None, options: set[str]) -> HistoryTotals:
    done = [r for r in rows if not r.pending]
    booked = sum((r.booked for r in done if r.booked is not None), Decimal(0))
    credit = sum((r.cash for r in done), Decimal(0))
    used = sum(1 for r in done if r.step == "adjustment" and not r.is_exit)
    charges = None if any(r.charges is None for r in done) else sum((r.charges for r in done if r.charges is not None),
                                                                    Decimal(0))
    if not filled:  # every step pending: nothing is held, nothing booked
        return HistoryTotals(None, Decimal(0), None, Decimal(0), None, 0, adjustments_max, charges, "pending",
                             "pending")
    view = net_positions(filled, live_prices)
    if view.booked != booked:
        raise HistoryMismatch(f"booked: rows add to {booked}, the engine's book says {view.booked}")
    option_orders = [o for o in filled if o.instrument_id in options]
    option_cash = net_positions(option_orders, {}).cash if option_orders else Decimal(0)
    if option_cash != credit:
        raise HistoryMismatch(f"credit collected: rows add to {credit}, the engine's option cash is {option_cash}")
    if len(done) != len(rows):  # a pending row: the position after it is not known (never an invented one)
        return HistoryTotals(None, booked, None, credit, None, used, adjustments_max, charges, "pending", "pending")
    open_pnl, pnl = view.unbooked, view.total
    if pnl is not None and open_pnl is not None and pnl != booked + open_pnl:
        raise HistoryMismatch(f"P&L {pnl} is not booked {booked} + open {open_pnl}")
    open_reason: Reason | None = None if open_pnl is not None else "prices"
    open_options = [p for p in view.positions if p.net_quantity != 0 and p.instrument_id in options]
    left: Decimal | None = None
    premium_reason: Reason | None = None
    if not open_options:
        premium_reason = "no_option_leg"
    elif not all(p.instrument_id in live_prices for p in open_options):
        premium_reason = "prices"
    else:
        left = premium_left(("BUY" if p.net_quantity > 0 else "SELL", live_prices[p.instrument_id],
                             abs(p.net_quantity)) for p in open_options)
        if left < 0:
            left, premium_reason = None, "net_long_premium"
    return HistoryTotals(pnl, booked, open_pnl, credit, left, used, adjustments_max, charges, open_reason,
                         premium_reason)

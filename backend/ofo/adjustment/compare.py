"""Compare the adjustment approaches on named criteria (REQ-156 AC-1..AC-4, ADR-214 (2a); GC-ADJ1 row 13).

Each approach that was built (REQ-155 AC-8 refusals take no part) is one column, "No change" (A-36) first, then the
catalogue order of ``approaches.APPROACH_IDS`` (never sorted by how many rows it leads). Every row names its leader in
plain words; a tie names every leader; a value that cannot be computed is "-" with its reason and cannot lead; a row
no approach can compute names no leader. No overall winner, score or rank exists here (ADR-003).

Every number comes from the one engine (ADR-008): the whole-trade After (``whole_trade.whole_trade_after``) for max
loss, max profit, breakevens and POP; ``Strategy.expiry_pnl_at`` plus the booked shift less every charge line for the
spot moves and the payoff curves (no second formula); the charge calculator for the fresh trade. This module only
reads those answers, compares them and words them through the catalogue (``render_explanation``).

Definitions (technical calls of the GC-ADJ1 contract, "Found during the run" row 13):

- Credit or debit: the approach's own trades, SELL +, BUY -, at the planned prices (no trade: 0).
- Charges plus bid-ask cost: this adjustment's own charges plus half the bid-ask spread of each traded contract times
  its quantity (the cost of trading at bid or ask rather than mid). A traded row without a bid or an ask -> "-".
- Cost as % of premium left, change in max profit (ADR-230 (3)): see ``compare_cost_rows``; the cost row's breakdown
  (brokerage, STT, exchange, GST, stamp, SEBI, bid-ask) rides on the cost cell.
- Margin change: Zerodha's basket margin of the After minus that of the current legs; an After with no open leg needs
  0. Either side not stated -> "-" with that side's reason.
- Max loss, max profit, breakevens: the whole-trade After AFTER charges; charges unknown -> "-" with that reason.
  An unlimited max loss shows "Unlimited" and cannot lead "Smallest max loss"; an unlimited max profit leads
  "Highest max profit" (it is above every finite one).
- Spot moves: whole-trade at-expiry P&L after charges at spot x (1 + p), p = -2, -1, +1, +2 %, the level rounded
  half-even to the paisa (finding interpolated-level-finer-than-paise-refused: a derived level never carries more
  than 2 decimals into the engine).
- Breakevens: leader = the widest profit range: two or more breakevens -> upper minus lower; one -> a range open on one
  side ("Profit below / above X", decided from the engine's loss regions), ranked above every finite width and below
  profit at every level; one touching point (loss at both ends) -> its distance from spot; none -> 0 when the trade
  loses at every level, unlimited when it profits at every level.
- Premium still left to earn: over the After's open legs, short legs' current price x quantity minus long legs'
  (current price = the planned-price rule of ADR-068 (1)); a leg without a price -> "-".
- POP: the whole-trade After's POP; held switch OFF or unavailable -> "-" with the reason (the route's POP words).
- Greeks after: the After's open legs' per-unit unrounded engine Greeks (``leg_greeks``, by trading symbol) x signed
  quantity, summed then rounded once to 4 dp; theta per calendar day, vega per 1 vol point. A leg without Greeks ->
  "-". No open leg (exit) -> "-" with "No position left after exit", never 0, so it cannot lead (ADR-215).
  Leader: |delta| lowest, |gamma| lowest, theta highest, |vega| lowest.
- Adjustments used: the position's count, +1 when this approach trades, shown "used of max" when the accepted plan
  sets ``max_adjustments`` (F-93), else "used; no plan maximum set"; leader = fewest.
- Strike liquidity: the widest (ask - bid) / mid in % among the contracts the approach OPENS; no new contract -> "-"
  (nothing to measure); a new contract without a bid or an ask -> "-". The low-OI warnings stay on the approach.
- Would you open this fresh: the After's open legs as a new trade at current prices (round-trip charges, no booked
  P&L): fresh max profit and fresh max loss; leader = smallest fresh max loss (unlimited cannot lead).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

from ofo.adjustment import compare_cost_rows, liquidity
from ofo.adjustment.approaches import (
    APPROACH_IDS,
    NO_CHANGE,
    ApproachLegs,
    ChainRow,
    Position,
    PositionLeg,
    planned_price,
    split_variant,
)
from ofo.adjustment.preferences import CompareView
from ofo.charges import ChargeRates
from ofo.charges.calculator import ChargeOrder, charges_for_orders
from ofo.charges.round_trip import charge_segment, to_paise_up
from ofo.engine import adjust_money
from ofo.engine.black_scholes import Greeks
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.metrics import UNLIMITED
from ofo.engine.model import live_book
from ofo.engine.pop import Why
from ofo.engine.position import round_greek_total
from ofo.engine.strategy import Strategy
from ofo.engine.whole_trade import NearExpiryAfter, WholeTradeAfter, near_pnl_at, whole_pnl_at, whole_trade_after
from ofo.errors.explanations import (
    _TOKEN_MAX,
    ADJUSTMENT_CRITERION_LABEL_TEXT,
    ExplanationText,
    join_explanations,
    render_explanation,
)
from ofo.money import HUNDREDTH, PAISE
from ofo.strategy.no_cover import position_no_cover_text

MONEY_NOW, RISK_AFTER, REWARD_AFTER, GREEKS_AFTER, PRACTICAL = (
    "money_now", "risk_after", "reward_after", "greeks_after", "practical")
HIGH, LOW, LOW_ABS = "high", "low", "low_abs"
#: (row id, group, leader direction), in REQ-156 AC-2's order; the shown words are the catalogue's
ROWS: tuple[tuple[str, str, str], ...] = (
    ("credit", MONEY_NOW, HIGH), ("cost", MONEY_NOW, LOW), ("cost_pct", MONEY_NOW, LOW),
    ("max_profit_change", MONEY_NOW, HIGH), ("margin_change", MONEY_NOW, LOW),
    ("max_loss", RISK_AFTER, LOW), ("move_m2", RISK_AFTER, HIGH), ("move_m1", RISK_AFTER, HIGH),
    ("move_p1", RISK_AFTER, HIGH), ("move_p2", RISK_AFTER, HIGH), ("breakevens", RISK_AFTER, HIGH),
    ("max_profit", REWARD_AFTER, HIGH), ("premium_left", REWARD_AFTER, HIGH), ("pop", REWARD_AFTER, HIGH),
    ("delta", GREEKS_AFTER, LOW_ABS), ("gamma", GREEKS_AFTER, LOW_ABS), ("theta", GREEKS_AFTER, HIGH),
    ("vega", GREEKS_AFTER, LOW_ABS),
    ("adjustments", PRACTICAL, LOW), ("liquidity", PRACTICAL, LOW), ("fresh", PRACTICAL, LOW),
)
#: The move rows' percents, the curve range and its steps are the user's preferences (REQ-168 AC-1), ``Context.view``.
INFINITE = Decimal("Infinity")  # the rank of an unlimited figure in a "highest" row
#: D-21 round 3: the rank of a profit range open on ONE side (a single breakeven): above every finite width, below
#: "profit at every level" (INFINITE), so the two never tie for the widest range
OPEN_SIDE_RANK = Decimal("1E+999")

#: POP's named reasons -> the catalogue's words (shared with the route, one home)
POP_TEXT: Mapping[Why, str] = {Why.NO_VOLATILITY: "adjust_pop_no_volatility", Why.NO_FORWARD: "adjust_pop_no_forward",
                               Why.MIXED_EXPIRIES: "adjust_pop_different_expiries",
                               Why.SPOT_STALE_OR_MISSING: "adjust_pop_spot_stale_or_missing"}

if tuple(r for r, _, _ in ROWS) != tuple(ADJUSTMENT_CRITERION_LABEL_TEXT):  # fail closed at import
    raise RuntimeError("compare ROWS and the catalogue's criterion rows differ")


@dataclass(frozen=True)
class MarginRead:
    """Zerodha's basket margin answer: ``value`` when stated (0 when nothing stays open), else ``reason``."""

    value: Decimal | None
    reason: ExplanationText | None = None


@dataclass(frozen=True)
class Column:
    """One built approach (no refusal) with its engine answers. ``whole`` None -> ``no_whole_reason`` says why."""

    built: ApproachLegs
    whole: WholeTradeAfter | None
    no_whole_reason: ExplanationText | None
    charges_known: bool
    margin: MarginRead
    #: this approach's own charges when no whole trade exists because the After spans two expiries (A-04, ADR-239
    #: (2)): the cost needs only the trades, never the After; None = not known (the reason above stands)
    adjustment_charges: Decimal | None = None
    #: C12 (REQ-148): the After valued at the nearer expiry when it spans two expiries (``whole`` is then None); the
    #: spot moves and the curve are estimates from it, the single at-expiry figures stay "-" with ADR-143's reason
    near: NearExpiryAfter | None = None


@dataclass(frozen=True)
class Context:
    position: Position
    spot: Decimal
    chain: Sequence[ChainRow]
    rates: ChargeRates | None
    pop_on: bool
    before_margin: MarginRead
    leg_greeks: Mapping[str, Greeks]  # trading symbol -> per-unit UNROUNDED engine Greeks
    adjustments_used: int | None  # None: could not be read
    view: CompareView  # the user's Compare range, steps and move columns (REQ-168 AC-1; required)
    limits: liquidity.Limits | None = None  # the playbook's saved liquidity limits (ADR-230 (1)); None: not applied
    adjustments_max: int | None = None  # the plan's guards.max_adjustments (F-93); None: the plan sets none
    #: REQ-159 AC-6: the playbook's warn_cost_pct_of_premium_left (``compare_cost_rows.warn_threshold``); None: no
    #: warning, and ``warn_cost_off`` (when set) is the reason the cost % cells carry
    warn_cost_pct: Decimal | None = None
    warn_cost_off: ExplanationText | None = None
    #: D-12 (ADR-320 (1)): on expiry day, trading symbol -> the engine's per-unit Decay left today (unsigned,
    #: ``unit_decay_left_today``); the Theta row then shows the position's Decay left today. None: another day
    leg_decay_left: Mapping[str, Decimal] | None = None
    part_exits_count: bool = True  # ADR-358: the user's own choice; True is ADR-255


@dataclass(frozen=True)
class Cell:
    text: ExplanationText
    value: Decimal | None = None
    unavailable_reason: ExplanationText | None = None
    rank: Decimal | None = None  # what the leader rule compares; None -> cannot lead
    breakdown: tuple[tuple[str, Decimal], ...] | None = None  # the cost cell's charge lines (ADR-230 (3))
    warning: ExplanationText | None = None  # REQ-159 AC-6: cost % above the playbook's warning level (numbers only)
    warning_off: ExplanationText | None = None  # why no warning could be judged (level missing / unreadable)
    at_index_zero: bool = False  # #685 item 5c: the max profit cell's figure is the payoff if the index falls to 0
    no_cover: ExplanationText | None = None  # ADR-364 (5): beside a max loss figure, the units with no cover


@dataclass(frozen=True)
class Criterion:
    id: str
    group: str
    label: ExplanationText
    leader_label: ExplanationText
    leaders: tuple[str, ...]
    values: Mapping[str, Cell]


@dataclass(frozen=True)
class Comparison:
    criteria: tuple[Criterion, ...]
    leads: Mapping[str, tuple[int, int]]  # approach id -> (rows it leads, rows with a leader)
    curves: Mapping[str, tuple[tuple[Decimal, Decimal], ...]]  # "before" / approach id -> (level, P&L after charges)
    estimated: tuple[str, ...] = ()  # C12: the curves valued at the nearer expiry close (legs on two expiries)


# ---- cells -------------------------------------------------------------------------------------------------------

def _dash(reason: ExplanationText | None) -> Cell:
    return Cell(render_explanation("adjust_cmp_dash"), None, reason, None)


def _rupees(value: Decimal, rank: Decimal | None = None) -> Cell:
    shown = value.quantize(PAISE, rounding=ROUND_HALF_EVEN)
    return Cell(render_explanation("adjust_cmp_rupees", amount=shown), shown, None, shown if rank is None else rank)


def _number(value: Decimal, rank: Decimal) -> Cell:
    return Cell(render_explanation("adjust_cmp_value", value=value), value, None, rank)


def _from(f: compare_cost_rows.Figure) -> Cell:
    return Cell(f.text, f.value, f.reason, f.rank)


def leaders(cells: Mapping[str, Cell], direction: str) -> tuple[str, ...]:
    """REQ-156 AC-3: the column(s) whose rank is highest (HIGH) or lowest (LOW / LOW_ABS, the rank already absolute);
    a cell without a rank cannot lead; every tied column leads; no rankable cell -> no leader. Order = column order."""
    ranked = {k: c.rank for k, c in cells.items() if c.rank is not None}
    if not ranked:
        return ()
    target = max(ranked.values()) if direction == HIGH else min(ranked.values())
    return tuple(k for k in cells if k in ranked and ranked[k] == target)


# ---- this adjustment's cost: the ONE function (ADR-008, ADR-221) ---------------------------------------------------

@dataclass(frozen=True)
class CostAnswer:
    """An approach's "This adjustment" cost: ``value`` to the paisa, or ``reason`` (an ExplanationText) why none."""

    value: Decimal | None
    reason: ExplanationText | None = None


def chain_index(chain: Sequence[ChainRow]) -> dict[tuple, ChainRow]:
    return {(r.expiry, r.type, r.strike): r for r in chain}


def approach_cost(col: Column, rows: Mapping[tuple, ChainRow]) -> CostAnswer:
    """The Compare's "This adjustment" cost of one built column (REQ-156 AC-2, ADR-221): the approach's own charges
    (the whole-trade After's ``adjustment_charges``) plus half the bid-ask spread of each traded contract times its
    quantity (``adjust_money.cost_with_spread``), rounded half-even to the paisa as the cell shows it. No trade -> 0.
    No whole trade or charges unknown -> that reason; a traded contract without a live book (ADR-172 ``live_book``: both
    sides, ask >= bid, health available) -> named.

    The Compare's cost cell and the T-19 trigger (``cheapest_approach``) both read this; no second formula exists."""
    trades = col.built.trades
    if not trades:
        return CostAnswer(Decimal(0).quantize(PAISE))
    charges = col.whole.adjustment_charges if col.whole is not None else col.adjustment_charges
    if charges is None:
        return CostAnswer(None, col.no_whole_reason)
    if not col.charges_known:
        return CostAnswer(None, render_explanation("adjust_charges_unknown"))
    quotes = []
    for t in trades:
        row = rows.get((t.expiry, t.type, t.strike))
        if row is None or not live_book(row.bid, row.ask, row.health):
            return CostAnswer(None, render_explanation("adjust_cmp_no_bid_ask", leg=t.tradingsymbol))
        quotes.append((row.bid, row.ask, t.quantity))
    value = adjust_money.cost_with_spread(charges, quotes)
    return CostAnswer(value.quantize(PAISE, rounding=ROUND_HALF_EVEN))


#: T-19's not-checked reason codes (catalogue templates ``adjust_trigger_*``, backend/ofo/errors/templates.py)
NO_APPROACH_OFFERED = "adjust_trigger_no_approach_offered"
NO_APPROACH_PRICED = "adjust_trigger_no_approach_priced"


@dataclass(frozen=True)
class Cheapest:
    """The cheapest approach the playbook offers now: ``approach`` and ``cost``, or ``reason`` (a reason code)."""

    approach: str | None
    cost: Decimal | None
    reason: str | None = None
    unpriced: int = 0  # offered approaches that were built but whose cost is "-" (left out, and said so)


def offered_approaches(body: Mapping | None) -> tuple[str, ...]:
    """The adjustment approaches a playbook body offers, in the playbook's order: its ``approaches.applicable`` list
    without "No change" (A-36 trades nothing, so its cost is 0 and would make T-19 meaningless)."""
    approaches = (body or {}).get("approaches") if isinstance(body, Mapping) else None
    listed = approaches.get("applicable") if isinstance(approaches, Mapping) else None
    if not isinstance(listed, list):
        return ()
    return tuple(dict.fromkeys(a for a in listed if isinstance(a, str) and a != NO_CHANGE))


def cheapest_approach(offered: Sequence[str], columns: Mapping[str, Column], chain: Sequence[ChainRow]) -> Cheapest:
    """ADR-221: the cheapest ``approach_cost`` among the ``offered`` approaches (playbook order) that were built and
    priced. An offered approach this app cannot build, that was refused, or whose cost is "-" is left out. A tie keeps
    the first in playbook order. Nothing offered -> NO_APPROACH_OFFERED; nothing priced -> NO_APPROACH_PRICED."""
    if not offered:
        return Cheapest(None, None, NO_APPROACH_OFFERED)
    rows = chain_index(chain)
    best: tuple[str, Decimal] | None = None
    unpriced = 0
    for a in offered:
        col = columns.get(a)
        if col is None or col.built.refusal is not None or not col.built.trades:
            continue
        answer = approach_cost(col, rows)
        if answer.value is None:
            unpriced += 1
        elif best is None or answer.value < best[1]:
            best = (a, answer.value)
    if best is None:
        return Cheapest(None, None, NO_APPROACH_PRICED, unpriced)
    return Cheapest(best[0], best[1], None, unpriced)


# ---- engine reads ------------------------------------------------------------------------------------------------

def _strategy(legs: Sequence[PositionLeg], price: Callable[[PositionLeg], Decimal] | None = None) -> Strategy:
    return Strategy(tuple(Leg(Action(x.side), Instrument(x.type), x.strike, x.expiry, x.units,
                              x.entry if price is None else price(x), exact_entry=True) for x in legs))


def _pnl_at(legs: Sequence[PositionLeg], whole: WholeTradeAfter, level: Decimal) -> Decimal:
    """The engine's whole-trade P&L after charges at ``level`` (``whole_trade.whole_pnl_at``)."""
    return whole_pnl_at(_strategy(legs) if legs else None, whole, level)


#: public names for the sibling module that words the "What changes" block (D-21): the SAME cells and the SAME engine
#: P&L read, never a second copy (a module may not import another module's private name)
pnl_at = _pnl_at


def joined_token(items: Sequence[str], sep: str = "/") -> str:
    """#654 / #623 class: a list shown in a one-token ``Recorded`` slot (at most ``_TOKEN_MAX`` characters): as many
    items as fit, then ``+Nmore`` for the rest, so a long list never raises."""
    for n in range(len(items), 0, -1):
        token = sep.join(items[:n]) + ("" if n == len(items) else f"{sep}+{len(items) - n}more")
        if len(token) <= _TOKEN_MAX:
            return token
    return f"+{len(items)}more"


def _move_level(spot: Decimal, percent: Decimal) -> Decimal:
    return (spot * (100 + percent) / 100).quantize(PAISE, rounding=ROUND_HALF_EVEN)


class _Rows:
    """Every cell of one column."""

    def __init__(self, col: Column, ctx: Context, before_top: object = None, before_at_zero: bool = False) -> None:
        self.col, self.ctx, self.b = col, ctx, col.built
        self.before_top = before_top  # the current legs' max profit after charges; None: not worked out
        self.before_at_zero = before_at_zero  # ... and whether that figure is only the value at index 0 (#692)
        self.rows = {(r.expiry, r.type, r.strike): r for r in ctx.chain}

    def _row(self, leg: PositionLeg | object) -> ChainRow | None:
        return self.rows.get((leg.expiry, leg.type, leg.strike))  # type: ignore[attr-defined]

    def _after_reason(self) -> ExplanationText | None:
        """Why no after-charges figure exists (no whole trade, or charges unknown); None when it does."""
        if self.col.whole is None and (self.col.near is None or self.col.charges_known):
            return self.col.no_whole_reason
        if not self.col.charges_known:  # C12: a nearer-expiry value exists, only the charges are missing
            return render_explanation("adjust_charges_unknown")
        return None

    def _no_single(self, key: str) -> ExplanationText | None:
        """ADR-143 / REQ-148 AC-4: legs on two expiries have no single at-expiry figure; the catalogue's reason."""
        return render_explanation(key) if self.col.whole is None and self.col.near is not None else None

    def credit(self) -> Cell:
        return _rupees(adjust_money.trade_credit((t.action, t.price, t.quantity) for t in self.b.trades))

    def cost(self) -> Cell:
        answer = approach_cost(self.col, self.rows)  # ADR-221: the one cost function (T-19 reads it too)
        if answer.value is None:
            return _dash(answer.reason)
        shown = _rupees(answer.value)
        if not self.b.trades or self.ctx.rates is None:
            return shown
        try:
            segment = charge_segment(self.ctx.position.underlying)
            orders = [ChargeOrder(segment, t.action, t.quantity, t.price) for t in self.b.trades]
        except ValueError:  # no known segment / a price the calculator refuses: the figure stays, no breakdown
            return shown
        charges = self.col.whole.adjustment_charges if self.col.whole is not None else self.col.adjustment_charges
        lines = compare_cost_rows.charge_breakdown(orders, self.ctx.rates, charges,  # type: ignore[arg-type]
                                                   shown.value)  # type: ignore[arg-type]
        return replace(shown, breakdown=lines)

    def cost_pct(self) -> Cell:
        # the numerator is the cost cell, i.e. ADR-221's one cost function (approach_cost)
        cost, left = self.cost(), self.premium_left()
        cell = _from(compare_cost_rows.cost_pct_of_premium_left(cost.value, cost.unavailable_reason, left.value,
                                                                left.unavailable_reason))
        if cell.value is None:  # a dash has no figure to judge
            return cell
        # REQ-159 AC-6: the playbook's warning level, judged here on the server's figure (the browser computes nothing)
        return replace(cell, warning=compare_cost_rows.cost_warning(cell.value, self.ctx.warn_cost_pct),
                       warning_off=self.ctx.warn_cost_off if self.ctx.warn_cost_pct is None else None)

    def max_profit_change(self) -> Cell:
        if (single := self._no_single("summary_make_mixed_expiry")) is not None:
            return _dash(single)
        after = None if self._after_reason() is not None else self.col.whole.after_charges.max_profit  # type: ignore[union-attr]
        cell = _from(compare_cost_rows.max_profit_change(after, self.before_top, self._after_reason(),
                                                         self.before_top is not None))
        if cell.value is None:  # a dash states no figure
            return cell
        at_zero = self.before_at_zero or self.col.whole.after_charges.max_profit_at_zero  # type: ignore[union-attr]
        return replace(cell, at_index_zero=at_zero)

    def margin_change(self) -> Cell:
        before, after = self.ctx.before_margin, self.col.margin
        if after.value is None:
            return _dash(after.reason)
        if before.value is None:
            return _dash(render_explanation("adjust_cmp_margin_before_unknown"))
        return _rupees(adjust_money.margin_change(after.value, before.value))

    def max_loss(self) -> Cell:
        reason = self._no_single("mixed_expiry_worst_case") or self._after_reason()
        bare = position_no_cover_text(self.ctx.position.underlying, self.b.after, self.ctx.position.today)
        if reason is not None:  # ADR-364 (5)
            return _dash(reason if bare is None else join_explanations([reason, bare], " "))
        loss = self.col.whole.after_charges.max_loss  # type: ignore[union-attr]
        if loss is UNLIMITED:
            return Cell(render_explanation("adjust_cmp_unlimited"))  # shown, cannot lead (AC-3, attack 4)
        return replace(_rupees(loss), no_cover=bare)  # type: ignore[arg-type]

    def move(self, p: Decimal) -> Cell:
        near = self.col.near
        if self.col.whole is None and near is not None and self.col.charges_known:  # C12: valued at the nearer expiry
            v = near_pnl_at(near, _move_level(self.ctx.spot, p))
            return Cell(render_explanation("adjust_cmp_rupees_estimated", amount=v), v, None, v)
        reason = self._after_reason()
        if reason is not None:
            return _dash(reason)
        return _rupees(_pnl_at(self.b.after, self.col.whole, _move_level(self.ctx.spot, p)))  # type: ignore[arg-type]

    def breakevens(self) -> Cell:
        reason = self._no_single("summary_start_mixed_expiry") or self._after_reason()
        if reason is not None:
            return _dash(reason)
        f = self.col.whole.after_charges  # type: ignore[union-attr]
        levels = f.breakevens
        if not levels:
            if f.loss_regions:
                return Cell(render_explanation("adjust_cmp_no_breakeven_loss"), Decimal(0), None, Decimal(0))
            return Cell(render_explanation("adjust_cmp_no_breakeven_profit"), None, None, INFINITE)
        if len(levels) == 1:  # D-21 round 2: one breakeven = a range open on one side, unbounded, never a narrow one
            side = self._open_side(f.loss_regions)
            if side is not None:
                return Cell(render_explanation(side, level=levels[0]), None, None, OPEN_SIDE_RANK)
        width = levels[-1] - levels[0] if len(levels) > 1 else abs(levels[0] - self.ctx.spot)
        text = render_explanation("adjust_cmp_breakevens", levels=joined_token([format(x, "f") for x in levels]),
                                  width=width)
        return Cell(text, width, None, width)

    @staticmethod
    def _open_side(regions: Sequence[tuple[Decimal | None, Decimal | None]]) -> str | None:
        """The template of the side a single breakeven's profit runs to, from the engine's loss regions (ADR-089): the
        first region open below -> profit above; the last open above -> profit below; loss at both ends (one touching
        point) or no region -> None, and the old width stands."""
        low_open = bool(regions) and regions[0][0] is None
        high_open = bool(regions) and regions[-1][1] is None
        if low_open == high_open:
            return None
        return "adjust_cmp_breakeven_above" if low_open else "adjust_cmp_breakeven_below"

    def max_profit(self) -> Cell:
        reason = self._no_single("summary_make_mixed_expiry") or self._after_reason()
        if reason is not None:
            return _dash(reason)
        figures = self.col.whole.after_charges  # type: ignore[union-attr]
        if figures.max_profit is UNLIMITED:
            return Cell(render_explanation("adjust_cmp_unlimited"), None, None, INFINITE)
        return replace(_rupees(figures.max_profit), at_index_zero=figures.max_profit_at_zero)  # type: ignore[arg-type]

    def premium_left(self) -> Cell:
        legs = []
        for x in self.b.after:
            price = planned_price(self._row(x))
            if price is None:
                return _dash(render_explanation("adjust_cmp_no_price", leg=x.tradingsymbol))
            legs.append((x.side, price, x.units))
        return _rupees(adjust_money.premium_left(legs))

    def pop(self) -> Cell:
        if not self.ctx.pop_on:
            return _dash(render_explanation("adjust_pop_held"))
        if self.col.whole is None:
            return _dash(self._no_single("adjust_pop_different_expiries") or self.col.no_whole_reason)
        if not self.col.charges_known:
            return _dash(render_explanation("adjust_charges_unknown"))
        if self.col.whole.pop is None:
            return _dash(render_explanation(POP_TEXT[self.col.whole.pop_unavailable or Why.NO_VOLATILITY]))
        pct = (self.col.whole.pop * 100).quantize(HUNDREDTH, rounding=ROUND_HALF_UP)
        return Cell(render_explanation("adjust_cmp_percent", value=pct), self.col.whole.pop, None, pct)

    def greeks(self) -> Mapping[str, Cell] | Cell:
        if not self.b.after:  # ADR-215: nothing stays open (exit) -> no Greeks after, never a 0 that could lead
            return _dash(render_explanation("adjust_cmp_no_position_left"))
        total = {"delta": Decimal(0), "gamma": Decimal(0), "theta": Decimal(0), "vega": Decimal(0)}
        for x in self.b.after:
            g = self.ctx.leg_greeks.get(x.tradingsymbol)
            if g is None:
                return _dash(render_explanation("adjust_cmp_no_greeks", leg=x.tradingsymbol))
            qty = x.units * (1 if x.side == "BUY" else -1)
            total["delta"] += g.delta * qty
            total["gamma"] += g.gamma * qty
            total["theta"] += g.theta * qty
            total["vega"] += g.vega * qty
        out = {}
        for name, v in total.items():
            shown = round_greek_total(v)  # ADR-008: rounded once, after the sum
            out[name] = _number(shown, shown if name == "theta" else abs(shown))
        if self.ctx.leg_decay_left is not None:  # D-12: expiry day: the theta place is the rupees left until the close
            out["theta"] = self._decay_left()
        return out

    def _decay_left(self) -> Cell:
        """D-12 (ADR-320 (1)): the engine's per-unit Decay left today x lots x lot size x sign, summed over the legs
        after; a leg without the figure: a dash, never a partial sum."""
        left = Decimal(0)
        for x in self.b.after:
            unit = self.ctx.leg_decay_left.get(x.tradingsymbol)  # type: ignore[union-attr]
            if unit is None:
                return _dash(render_explanation("adjust_cmp_no_greeks", leg=x.tradingsymbol))
            left += unit * x.units * (1 if x.side == "BUY" else -1)
        shown = left.quantize(PAISE, rounding=ROUND_HALF_EVEN)
        return Cell(render_explanation("decay_left_today_text", amount=shown), shown, None, shown)

    def adjustments(self) -> Cell:
        if self.ctx.adjustments_used is None:
            return _dash(render_explanation("adjust_cmp_adjustments_unknown"))
        stored = self.ctx.adjustments_used
        if self.b.trades and not self.b.after:  # ADR-318 (3) / ADR-255: closing every open leg is not an adjustment
            return Cell(render_explanation("adjust_cmp_adjustments_exit"), Decimal(stored), None, Decimal(stored))
        mx = self.ctx.adjustments_max  # F-93: the accepted plan's maximum, shown as "used of max"
        held = {(x.type, x.strike, x.expiry, x.side): x.lots for x in self.ctx.position.legs}
        free = not self.ctx.part_exits_count and all(  # ADR-358: a part exit this user does not count
            x.lots <= held.get((x.type, x.strike, x.expiry, x.side), 0) for x in self.b.after)
        used = stored + (1 if self.b.trades and not free else 0)  # ADR-318 (2): the true count, never capped
        if mx is None:
            text = render_explanation("adjust_cmp_adjustments", used=used)
        elif used > mx and self.b.trades:
            text = render_explanation("adjust_cmp_adjustments_over", used=used, max=mx)
        else:
            text = render_explanation("adjust_cmp_adjustments_of", used=used, max=mx)
        return Cell(text, Decimal(used), None, Decimal(used))

    def liquidity(self) -> Cell:
        before = {(x.type, x.strike, x.expiry, x.side) for x in self.ctx.position.legs}
        new = [x for x in self.b.after if (x.type, x.strike, x.expiry, x.side) not in before]
        if not new:
            return _dash(render_explanation("adjust_cmp_no_new_leg"))
        widest = Decimal(0)
        unknown_oi: list[str] = []
        for x in new:
            row = self._row(x)
            if row is None or not live_book(row.bid, row.ask, row.health):
                return _dash(render_explanation("adjust_cmp_no_bid_ask", leg=x.tradingsymbol))
            if row.low_oi_state != "stated":  # the builder's low-OI warning, carried into this cell too
                unknown_oi.append(x.tradingsymbol)
            mid = (row.bid + row.ask) / 2
            widest = max(widest, (row.ask - row.bid) / mid * 100)
        pct = widest.quantize(HUNDREDTH, rounding=ROUND_HALF_UP)
        if self.ctx.limits is not None:  # ADR-230 (1): flag beside the strike, never hide it
            flagged = self._flagged(new, pct)
            if flagged is not None:
                return Cell(flagged, pct, None, pct)
        text = render_explanation("adjust_cmp_low_oi", value=pct, legs=tuple(unknown_oi)) if unknown_oi else \
            render_explanation("adjust_cmp_percent", value=pct)
        return Cell(text, pct, None, pct)

    def _flagged(self, new: Sequence[PositionLeg], pct: Decimal) -> ExplanationText | None:
        """The cell text when a new contract breaks a saved liquidity limit or has no known open interest, else None."""
        by_flag: dict[str, list[str]] = {liquidity.FLAG_BELOW: [], liquidity.FLAG_OI_UNKNOWN: []}
        for x in new:
            row = self._row(x)
            state = liquidity.evaluate_strike(self.ctx.limits, getattr(row, "oi", None), getattr(row, "bid", None),  # type: ignore[arg-type]
                                              getattr(row, "ask", None))
            for flag in state.flags:
                by_flag[flag].append(x.tradingsymbol)
        hit = [(f, tuple(legs)) for f, legs in by_flag.items() if legs]
        if not hit:
            return None
        first = render_explanation(hit[0][0])
        if len(hit) == 1:
            return render_explanation("adjust_cmp_flagged", value=pct, flag=first, legs=hit[0][1])
        return render_explanation("adjust_cmp_flagged_both", value=pct, flag=first, legs=hit[0][1],
                                  flag2=render_explanation(hit[1][0]), legs2=hit[1][1])

    def fresh(self) -> Cell:
        legs = self.b.after
        if not legs:
            return _dash(render_explanation("adjust_cmp_nothing_open"))
        prices = {}
        for x in legs:
            price = planned_price(self._row(x))
            if price is None:
                return _dash(render_explanation("adjust_cmp_no_price", leg=x.tradingsymbol))
            prices[x.tradingsymbol] = price
        if self.ctx.rates is None:
            return _dash(render_explanation("adjust_charges_unknown"))
        segment = charge_segment(self.ctx.position.underlying)
        try:
            entry = to_paise_up(charges_for_orders([ChargeOrder(segment, x.side, x.units,
                                                                prices[x.tradingsymbol]) for x in legs],
                                                   self.ctx.rates).total)
            exits = to_paise_up(charges_for_orders([ChargeOrder(segment, "SELL" if x.side == "BUY" else "BUY",
                                                                x.units, prices[x.tradingsymbol])
                                                    for x in legs], self.ctx.rates).total)
            w = whole_trade_after(_strategy(legs, lambda x: prices[x.tradingsymbol]), booked_pnl=Decimal(0),
                                  paid_charges=Decimal(0), adjustment_charges=entry, open_exit_charges=exits)
        except ValueError:  # MultiExpiryError is a ValueError; a rate the table cannot price
            return _dash(render_explanation("adjust_needs_one_expiry" if not _single(legs)
                                            else "adjust_charges_unknown"))
        top, loss = w.after_charges.max_profit, w.after_charges.max_loss

        def shown(v: object) -> ExplanationText:
            return render_explanation("adjust_cmp_unlimited") if v is UNLIMITED else \
                render_explanation("adjust_cmp_rupees", amount=v)

        rank = None if loss is UNLIMITED else loss
        return Cell(render_explanation("adjust_cmp_fresh", profit=shown(top), loss=shown(loss)), rank, None, rank,  # type: ignore[arg-type]
                    at_index_zero=w.after_charges.max_profit_at_zero)


Rows = _Rows  # D-21: see ``pnl_at`` above


def _single(legs: Sequence[PositionLeg]) -> bool:
    return len({x.expiry for x in legs}) == 1


# ---- the comparison ------------------------------------------------------------------------------------------------

def column_order(ids: Sequence[str]) -> list[str]:
    """AC-4: "No change" first, then the catalogue order; never sorted by how many rows a column leads."""
    last = len(APPROACH_IDS)
    def place(a: str) -> int:  # a side variant (ADR-361 (6)) sits where its approach does
        base = split_variant(a)[0]
        return APPROACH_IDS.index(base) if base in APPROACH_IDS else last
    return sorted(ids, key=lambda a: (a != NO_CHANGE, place(a)))


def _curve_levels(ctx: Context, cols: Sequence[Column]) -> list[Decimal]:
    span = ctx.view.range_percent.scaleb(-2)  # exact percent -> fraction
    steps = ctx.view.steps
    lo = (ctx.spot * (1 - span)).quantize(PAISE, rounding=ROUND_HALF_EVEN)
    hi = (ctx.spot * (1 + span)).quantize(PAISE, rounding=ROUND_HALF_EVEN)
    step = (hi - lo) / steps
    grid = {(lo + step * k).quantize(PAISE, rounding=ROUND_HALF_EVEN) for k in range(steps)} | {lo, hi}
    strikes = {x.strike for x in ctx.position.legs} | {x.strike for c in cols for x in c.built.after}
    return sorted(grid | {k for k in strikes if lo <= k <= hi})


def compare(columns: Sequence[Column], ctx: Context, before: WholeTradeAfter | None = None,
            before_charges_known: bool = False, before_near: NearExpiryAfter | None = None) -> Comparison:
    """The criteria rows, each column's leads and the payoff curves of the built approaches (refused ones are never
    passed in: AC-1). ``before`` = the current legs' whole-trade answer, for the Before curve only; ``before_near`` its
    nearer-expiry value when the current legs span two expiries (C12)."""
    ids = [c.built.id for c in columns]
    if len(set(ids)) != len(ids):
        raise ValueError(f"an approach appears twice in the compare: {ids}")
    if any(c.built.refusal is not None for c in columns):
        raise ValueError("a refused approach takes no part in the criteria (REQ-156 AC-1)")
    by_id = {c.built.id: c for c in columns}
    order = column_order(ids)
    cells: dict[str, dict[str, Cell]] = {r: {} for r, _, _ in ROWS}
    before_top = before.after_charges.max_profit if before is not None and before_charges_known else None
    for a in order:
        r = _Rows(by_id[a], ctx, before_top,
                  before_top is not None and before.after_charges.max_profit_at_zero)  # type: ignore[union-attr]
        cells["cost_pct"][a], cells["max_profit_change"][a] = r.cost_pct(), r.max_profit_change()
        cells["credit"][a], cells["cost"][a], cells["margin_change"][a] = r.credit(), r.cost(), r.margin_change()
        cells["max_loss"][a] = r.max_loss()
        for row, p in ctx.view.moves().items():
            cells[row][a] = r.move(p)
        cells["breakevens"][a], cells["max_profit"][a] = r.breakevens(), r.max_profit()
        cells["premium_left"][a], cells["pop"][a] = r.premium_left(), r.pop()
        g = r.greeks()
        for name in ("delta", "gamma", "theta", "vega"):
            cells[name][a] = g if isinstance(g, Cell) else g[name]
        cells["adjustments"][a], cells["liquidity"][a], cells["fresh"][a] = r.adjustments(), r.liquidity(), r.fresh()
    criteria = tuple(Criterion(row, group, render_explanation("table_column_decay_left_today")
                               if row == "theta" and ctx.leg_decay_left is not None  # D-12: the row is renamed
                               else render_explanation(f"adjust_cmp_row_{row}"),
                               render_explanation(f"adjust_cmp_lead_{row}"), leaders(cells[row], direction),
                               cells[row]) for row, group, direction in ROWS)
    m = sum(1 for c in criteria if c.leaders)
    leads = {a: (sum(1 for c in criteria if a in c.leaders), m) for a in order}
    curves, estimated = _curves(columns, ctx, before, before_charges_known, before_near)
    return Comparison(criteria, leads, curves, estimated)


def _curves(columns: Sequence[Column], ctx: Context, before: WholeTradeAfter | None, before_charges_known: bool,
            before_near: NearExpiryAfter | None = None) -> tuple[dict[str, tuple[tuple[Decimal, Decimal], ...]],
                                                                 tuple[str, ...]]:
    """At-expiry whole-trade P&L after charges on one grid; a column with no after-charges figure has no curve. Legs on
    two expiries (C12): the nearer-expiry estimate instead, its id listed in the second value."""
    levels = _curve_levels(ctx, columns)
    out: dict[str, tuple[tuple[Decimal, Decimal], ...]] = {}
    estimated: list[str] = []
    if before is not None and before_charges_known:
        out["before"] = tuple((k, _pnl_at(ctx.position.legs, before, k)) for k in levels)
    elif before_near is not None and before_charges_known:
        out["before"] = tuple((k, near_pnl_at(before_near, k)) for k in levels)
        estimated.append("before")
    for c in columns:
        if c.whole is not None and c.charges_known:
            out[c.built.id] = tuple((k, _pnl_at(c.built.after, c.whole, k)) for k in levels)
        elif c.near is not None and c.charges_known:
            out[c.built.id] = tuple((k, near_pnl_at(c.near, k)) for k in levels)
            estimated.append(c.built.id)
    return out, tuple(estimated)


__all__ = ["NO_APPROACH_OFFERED", "NO_APPROACH_PRICED", "OPEN_SIDE_RANK", "POP_TEXT", "Cell", "Cheapest", "Column",
           "Comparison", "Context", "CostAnswer", "Criterion", "MarginRead", "Rows", "approach_cost",
           "cheapest_approach", "column_order", "compare", "leaders", "offered_approaches", "pnl_at"]

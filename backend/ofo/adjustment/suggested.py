"""The "Suggested for you" cards (ADR-248, ADR-249; the open choices: ADR-365, proposed).

The first ``SHOWN`` approaches inside the trade's limits, in the order of the setting ``adjustments.suggestion_order``
in force; every other candidate is counted, or listed as not offered with its reason. Suggest-only (ADR-003): the block
states whose order it is and never judges an approach.

Every figure is a Compare cell (``compare.Rows``) or an engine answer (``side_max_losses``, ``max_loss_change``): no
second formula (ADR-008). The Compare table is not read back, changed or re-ordered (REQ-156 AC-4).

Not a card, and not listed: "No change" (A-36) and the full exits (kind "exit"). Not offered, with the reason, in this
order of checks: refused by the builder (the roll-debit limit among them); a new strike the plan flags as illiquid;
a bought leg moved farther out while a tested-side alert is open (``alert_open`` None = the records could not be read:
held back, fail closed); an ordering figure that cannot be worked out (never 0), or no limit on the loss under order 3.
Equal figures keep the catalogue order. Probability of profit is never an order (REQ-082 AC-6) and is a row only while
its held switch is on (AC-1: absent, not a placeholder).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Final

from ofo.adjustment.approaches import (
    APPROACH_IDS,
    CALL,
    KINDS,
    NO_CHANGE,
    ApproachLegs,
    PositionLeg,
    tested_side,
)
from ofo.adjustment.compare import Cell, Column, Context, Rows
from ofo.engine import adjust_money
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.metrics import UNLIMITED
from ofo.engine.pop import whole_percent
from ofo.engine.strategy import Strategy
from ofo.engine.whole_trade import side_max_losses
from ofo.errors.explanations import ExplanationText, render_explanation
from ofo.money import PAISE

AS_LISTED, CREDIT, WORSE_LOSS, SMALL_MOVE, MAX_PROFIT = 1, 2, 3, 4, 5  # the setting's codes (registry.json "choices")
ORDERS: Final = (AS_LISTED, CREDIT, WORSE_LOSS, SMALL_MOVE, MAX_PROFIT)
SHOWN: Final = 2  # ADR-249: "one or two suggestions"
#: the tested-side triggers: spot within a percent / points of a short strike, and the short's delta
TESTED_SIDE_TRIGGERS: Final = frozenset({"T-01", "T-01b", "T-03"})


def tested_side_open(records: Sequence[tuple[str, str | None]], rules: Sequence[Mapping] | None) -> bool | None:
    """ADR-248 / ADR-365 (7): does an open record (rule id, the ONE trigger stored) include a tested-side trigger?
    ``rules``: the plan's rules (None: no plan). A combined rule stores one member only: "all of" fired with every
    member true; "any of" does not say which others were true. True: yes; False: no; None: cannot be told (the rule is
    gone or changed, or an "any of" rule has a tested-side member that was not the stored one)."""
    by_id = {r["id"]: r for r in rules or ()}
    unknown = False
    for rule_id, trigger_id in records:
        if trigger_id in TESTED_SIDE_TRIGGERS:
            return True
        rule = by_id.get(rule_id)
        if rule is None:  # the app's own checks are one condition each: rule id = trigger id, or no trigger at all
            unknown = unknown or trigger_id not in (None, rule_id)
            continue
        members = rule.get("any_of") or rule["all_of"]
        tested = not TESTED_SIDE_TRIGGERS.isdisjoint(members)
        if trigger_id is not None and trigger_id not in members:  # the rule changed since the alert
            unknown = True
        elif tested and "all_of" in rule:
            return True
        elif tested:
            unknown = True
    return None if unknown else False


@dataclass(frozen=True)
class Row:
    """One figure of a card: ``text``, or "-" with ``reason``. ``orders``: the figure the order uses."""

    id: str
    label: ExplanationText
    text: ExplanationText
    reason: ExplanationText | None = None
    orders: bool = False
    at_index_zero: bool = False


@dataclass(frozen=True)
class Card:
    id: str
    rows: tuple[Row, ...]


@dataclass(frozen=True)
class NotOffered:
    id: str
    reason: ExplanationText


@dataclass(frozen=True)
class Suggestions:
    cards: tuple[Card, ...]
    not_offered: tuple[NotOffered, ...]
    more: int  # inside the limits, beyond the cards shown


def is_candidate(approach_id: str) -> bool:
    """Every approach but "No change" and the full exits, which stay in the Compare table only."""
    return approach_id != NO_CHANGE and KINDS[approach_id] != "exit"


def moves_long_outward(built: ApproachLegs) -> bool:
    """True when a bought leg is closed and one of its type is opened farther from the market (call higher, put lower),
    on any expiry."""
    closed = [c for c in built.closed if c.side == "BUY"]
    opened = {t.tradingsymbol for t in built.trades if t.action == "BUY"}
    new = [x for x in built.after if x.side == "BUY" and x.tradingsymbol in opened]
    return any(x.strike > c.strike if x.type == "CE" else x.strike < c.strike
               for x in new for c in closed if c.type == x.type)


def _toward(ctx: Context) -> tuple[str, Decimal] | None:
    """The tested side and the user's smaller Compare move signed toward it; None when the shape has no tested side."""
    side = tested_side(ctx.position, ctx.spot)
    return None if side is None else (side, ctx.view.move_small if side == CALL else -ctx.view.move_small)


def order_words(code: int, ctx: Context, source: ExplanationText) -> ExplanationText:
    """What the cards are ordered by and whose setting that is; order 4 names the real percent and side."""
    if code != SMALL_MOVE:
        return render_explanation(f"adjust_sug_order_{code}", source=source)
    toward = _toward(ctx)
    if toward is None:
        return render_explanation("adjust_sug_order_4_no_side", source=source)
    return render_explanation("adjust_sug_order_4", index=ctx.position.underlying, percent=_percent(toward[1]),
                              side=toward[0], source=source)


def _percent(move: Decimal) -> str:
    return format(abs(move).normalize(), "f")


def _order_cell(code: int, rows: Rows, ctx: Context) -> Cell | None:
    """The Compare cell the order reads; None: the fixed list, or no tested side (order 4)."""
    if code == CREDIT:
        return rows.credit()
    if code == WORSE_LOSS:
        return rows.max_loss()
    if code == MAX_PROFIT:
        return rows.max_profit()
    toward = _toward(ctx) if code == SMALL_MOVE else None
    return None if toward is None else rows.move(toward[1])


def _no_figure(code: int, cell: Cell | None) -> ExplanationText | None:
    """Why the ordering figure cannot be used; None when it can."""
    if code == AS_LISTED:
        return None
    if cell is None:
        return render_explanation("adjust_sug_no_side")
    if cell.rank is not None:
        return None
    return cell.unavailable_reason or render_explanation("adjust_sug_unlimited")


def _held_back(built: ApproachLegs, flags: Sequence[ExplanationText],
               alert_open: bool | None) -> ExplanationText | None:
    """The trade's own limits, before any figure is read (ADR-248)."""
    if flags:
        text = flags[0]
        for f in flags[1:]:
            text = render_explanation("adjust_sug_flags_join", first=text, second=f)
        return render_explanation("adjust_sug_flagged", flags=text)
    if alert_open is not False and moves_long_outward(built):
        return render_explanation("adjust_sug_alerts_unread" if alert_open is None else "adjust_sug_long_leg")
    return None


# ---- a card's rows -------------------------------------------------------------------------------------------------

def _strategy(legs: Sequence[PositionLeg]) -> Strategy:
    return Strategy(tuple(Leg(Action(x.side), Instrument(x.type), x.strike, x.expiry, x.units, x.entry,
                              exact_entry=True) for x in legs))


def _dash(row_id: str, label: ExplanationText, reason: ExplanationText) -> Row:
    return Row(row_id, label, render_explanation("adjust_cmp_dash"), reason)


def _row_of(row_id: str, label: ExplanationText, cell: Cell, orders: bool = False) -> Row:
    return Row(row_id, label, cell.text, cell.unavailable_reason, orders, cell.at_index_zero)


def _credit_row(cell: Cell, orders: bool) -> Row:
    value = cell.value if cell.value is not None else Decimal(0)
    text = render_explanation("adjust_wc_debit", amount=-value) if value < 0 else \
        render_explanation("adjust_wc_credit", amount=value)
    return Row("credit", render_explanation("adjust_sug_row_credit"), text, orders=orders)


def _sides(col: Column, ctx: Context) -> tuple | ExplanationText:
    """The engine's max loss when the index falls and when it rises, or why there is none (the max loss cell's own)."""
    reason = Rows(col, ctx).max_loss().unavailable_reason
    if reason is not None:
        return reason
    index = ctx.spot.quantize(PAISE, rounding=ROUND_HALF_EVEN)
    return side_max_losses(_strategy(col.built.after), col.whole, index)  # type: ignore[arg-type]


def _loss_text(before: object, after: object) -> ExplanationText:
    def one(v: object) -> ExplanationText:
        return render_explanation("adjust_cmp_unlimited") if v is UNLIMITED else \
            render_explanation("adjust_cmp_rupees", amount=v)
    if before is UNLIMITED or after is UNLIMITED:
        return render_explanation("adjust_sug_now_after", before=one(before), after=one(after))
    b, a = (v.quantize(PAISE, rounding=ROUND_HALF_EVEN) for v in (before, after))  # type: ignore[attr-defined]
    change = adjust_money.max_loss_change(a, b)
    if change == 0:
        return render_explanation("adjust_sug_loss_same", after=a)
    return render_explanation("adjust_sug_loss_larger" if change > 0 else "adjust_sug_loss_smaller",
                              before=b, after=a, change=abs(change))


def _loss_rows(col: Column, ctx: Context, before_col: Column) -> list[Row]:
    before, after = _sides(before_col, ctx), _sides(col, ctx)
    out = []
    for n, side in enumerate(("falls", "rises")):
        label = render_explanation(f"adjust_sug_row_loss_{side}", index=ctx.position.underlying)
        missing = next((x for x in (after, before) if not isinstance(x, tuple)), None)
        out.append(_dash(f"loss_{side}", label, missing) if missing is not None else
                   Row(f"loss_{side}", label, _loss_text(before[n], after[n])))  # type: ignore[arg-type]
    return out


def _pop_row(rows: Rows, before: Rows) -> Row:
    """REQ-082 AC-3: whole percents with the label; the before and the after, or the reason of the missing side."""
    label = render_explanation("adjust_sug_row_pop")
    b, a = before.pop(), rows.pop()
    for cell in (a, b):
        if cell.value is None:
            return _dash("pop", label, cell.unavailable_reason or render_explanation("adjust_wc_unknown"))
    shown = [render_explanation("adjust_cmp_percent", value=whole_percent(x.value)) for x in (b, a)]  # type: ignore[arg-type]
    return Row("pop", label, render_explanation("adjust_sug_now_after", before=shown[0], after=shown[1]))


def _card(col: Column, ctx: Context, before_col: Column, code: int, cell: Cell | None) -> Card:
    rows, index = Rows(col, ctx), ctx.position.underlying
    out: list[Row] = []
    if cell is not None and code == WORSE_LOSS:
        out.append(_row_of("worse_loss", render_explanation("adjust_sug_row_max_loss"), cell, True))
    elif cell is not None and code == MAX_PROFIT:
        out.append(_row_of("max_profit", render_explanation("adjust_sug_row_max_profit"), cell, True))
    elif cell is not None and code == SMALL_MOVE:
        out.append(_row_of("small_move", _move_label(_toward(ctx)[1], index), cell, True))  # type: ignore[index]
    out.append(_credit_row(rows.credit(), code == CREDIT))
    out.extend(_loss_rows(col, ctx, before_col))
    for row_id, move in (("large_down", -ctx.view.move_large), ("large_up", ctx.view.move_large)):
        out.append(_row_of(row_id, _move_label(move, index), rows.move(move)))
    if ctx.pop_on:
        out.append(_pop_row(rows, Rows(before_col, ctx)))
    return Card(col.built.id, tuple(out))


def _move_label(move: Decimal, index: str) -> ExplanationText:
    return render_explanation("adjust_sug_row_up" if move > 0 else "adjust_sug_row_down", index=index,
                              percent=_percent(move))


# ---- the block -----------------------------------------------------------------------------------------------------

def suggest(columns: Sequence[Column], refused: Sequence[ApproachLegs], ctx: Context, before_col: Column,  # noqa: PLR0913 - one per input of the rule
            code: int, flags: Mapping[str, Sequence[ExplanationText]], alert_open: bool | None) -> Suggestions:
    """The module docstring's rule. ``columns``: the built approaches as the Compare priced them; ``refused``: the
    builder's refusals; ``before_col``: the position as it stands; ``flags``: approach id -> liquidity flags of the
    strikes it opens; ``alert_open``: a tested-side alert of this trade is open (None: not known)."""
    if code not in ORDERS:
        raise ValueError(f"unknown suggestion order {code!r}")
    why: dict[str, ExplanationText] = {b.id: render_explanation("adjust_sug_refused", reason=b.refusal_message)
                                       for b in refused if is_candidate(b.id)}
    inside: list[tuple[Column, Cell | None]] = []
    for col in columns:
        if not is_candidate(col.built.id):
            continue
        reason = _held_back(col.built, flags.get(col.built.id, ()), alert_open)
        cell = None
        if reason is None:
            cell = _order_cell(code, Rows(col, ctx), ctx)
            reason = _no_figure(code, cell)
        if reason is None:
            inside.append((col, cell))
        else:
            why[col.built.id] = reason

    def key(item: tuple[Column, Cell | None]) -> tuple[Decimal, int]:
        col, cell = item
        rank = Decimal(0) if cell is None or cell.rank is None else cell.rank
        return (rank if code == WORSE_LOSS else -rank, APPROACH_IDS.index(col.built.id))
    inside.sort(key=key)
    return Suggestions(tuple(_card(c, ctx, before_col, code, cell) for c, cell in inside[:SHOWN]),
                       tuple(NotOffered(a, why[a]) for a in APPROACH_IDS if a in why),
                       max(len(inside) - SHOWN, 0))


__all__ = ["ORDERS", "SHOWN", "TESTED_SIDE_TRIGGERS", "Card", "NotOffered", "Row", "Suggestions", "is_candidate",
           "moves_long_outward", "order_words", "suggest",
           "tested_side_open"]

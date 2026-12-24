"""Issue #957 (ADR-338 proposed): the plain-language answers and the Reward/Risk ratio of a WHOLE paper trade.

With "Add Booked P&L" on, the Builder's Max Profit, Max Loss and Breakeven are the paper book's: booked P&L in, the
charges off (ADR-207 (2), ADR-263). The sentences and the ratio beside them are built here from those same engine
figures (``extremes_charges.max_after_charges``, ``extremes.book_breakevens``), never from the open legs' summary. Every
sentence with a figure ends with the booked amount it includes.

Answer states: charges priced -> the figures and levels are after them and say so; charges not priced (no rates, a
futures leg, a price not live) -> before charges and the sentence says that, with no ratio; legs on more than one
expiry -> the "cannot be estimated" sentences; nothing open -> the closed result; an unlimited side -> the "no fixed
limit" sentence. A sentence that names no loss level also carries the exercise STT line when an option is bought: that
tax is not inside the charges and can still make a loss.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from ofo.engine.extremes import MULTI_EXPIRY, UNLIMITED, BookExtremes, ContractTerms, book_breakevens
from ofo.engine.legs import Instrument
from ofo.engine.metrics import loss_magnitude
from ofo.engine.orderbook import BookView
from ofo.errors.explanations import ExplanationText, join_explanations, render_explanation
from ofo.outcome.money import reward_risk
from ofo.outcome.summary_words import make_words, no_profit_words, placed_lose_words, under_half_words


@dataclass(frozen=True)
class WholeTradeWords:
    what_can_i_make: ExplanationText
    what_can_i_lose: ExplanationText
    where_do_i_start_losing: ExplanationText
    reward_risk: Any
    risk_reward: Any
    reward_risk_reason: ExplanationText | None
    max_profit_note_text: ExplanationText | None = None  # #713: why Max Profit is not above zero; None when it is

    def reply_fields(self) -> dict[str, Any]:
        return {"what_can_i_make": self.what_can_i_make, "what_can_i_lose": self.what_can_i_lose,
                "where_do_i_start_losing": self.where_do_i_start_losing, "reward_risk": self.reward_risk,
                "risk_reward": self.risk_reward, "reward_risk_reason": self.reward_risk_reason,
                "max_profit_note_text": self.max_profit_note_text}


def closed_words(text: ExplanationText) -> WholeTradeWords:
    """Nothing is open: the one answer to every question is the closed result (ADR-306 (5))."""
    return WholeTradeWords(text, text, text, None, None, text)


def _start(regions: Any, index: str, charges: Decimal | None, exit_now: bool) -> ExplanationText:
    """Where the whole trade's P&L, booked in and the same ``charges`` off, is below zero (the breakevens beside it).
    ``exit_now``: it is the expiry day, so those charges are an exit's (ADR-364 proposed)."""
    suffix, tail = (("", {}) if charges is None else
                    ("_exit_now" if exit_now else "_with_charges", {"charges": charges}))
    if not regions:
        return render_explanation(f"whole_start_never{suffix}" if tail else "summary_start_never", **tail)
    if regions == ((None, None),):
        return render_explanation(f"whole_start_everywhere{suffix}", **tail)
    if len(regions) == 1 and regions[0][:2] == (None, None):
        return render_explanation(f"whole_start_touch{suffix}", levels=regions[0][2], **tail)
    return render_explanation(f"whole_start_regions{suffix}", index=index, regions=regions, **tail)


def whole_trade_words(index: str,  # noqa: PLR0913 - the book, its terms, its figures, the charges and which pair
                      view: BookView, terms: Mapping[str, ContractTerms], got: BookExtremes,
                      charges: Decimal | None, *, exit_now: bool = False) -> WholeTradeWords:
    """``got`` = the book's maximums as shown, with ``charges`` inside them (None: before charges). ``view`` has at
    least one open contract; a closed book uses :func:`closed_words`. ``exit_now``: it is the trade's expiry day
    (ADR-320 (2)), so ``got`` is the "If exited now" figures and the words say so."""
    if got.max_profit is None or got.max_loss is None or got.reason == MULTI_EXPIRY:
        ratio = reward_risk(None, None, single_expiry=False, charges_priced=charges is not None)
        return WholeTradeWords(render_explanation("summary_make_mixed_expiry"),
                               render_explanation("mixed_expiry_worst_case"),
                               render_explanation("summary_start_mixed_expiry"), None, None, ratio.reason)
    top = None if got.max_profit is UNLIMITED else got.max_profit
    worst = None if got.max_loss is UNLIMITED else got.max_loss  # signed, as the Max Loss tile shows it (ADR-341)
    loss = None if worst is None else loss_magnitude(worst)  # type: ignore[arg-type]
    bought = any(p.net_quantity > 0 and terms[p.instrument_id].instrument is not Instrument.FUT for p in view.positions)
    stt = render_explanation("summary_lose_exercise_stt_note") if bought else None
    regions = book_breakevens(view, terms, charges or Decimal(0)).loss_regions
    start = [_start(regions, index, charges, exit_now), *([stt] if stt is not None and not regions else [])]
    basis = render_explanation("whole_trade_booked", amount=view.booked)

    def said(*parts: ExplanationText) -> ExplanationText:
        return join_explanations([*parts, basis], " ")

    none = no_profit_words(top, charges, exit_now=exit_now)
    note = None if none is None else said(none)  # it stands alone on the cards (ADR-338 (1))
    ratio = reward_risk(top, loss, charges_priced=charges is not None, no_profit=note, placed_worst=worst)
    under = under_half_words(top, charges, exit_now=exit_now)  # ADR-364: a note only, never the ratio's reason
    note = note if under is None else said(under)
    return WholeTradeWords(said(make_words(top, index, charges, got.max_profit_at_zero, exit_now=exit_now)),
                           said(placed_lose_words(worst, index, charges, stt, exit_now=exit_now)),
                           said(*start), ratio.reward_risk, ratio.risk_reward, ratio.reason, note)

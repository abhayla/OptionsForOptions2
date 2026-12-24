"""The "What can I lose?" / "What can I make?" sentences of the outcome summary and of a whole trade (ADR-082 (2),
ADR-071): one home, so a plan and a paper trade can never word the same figure differently. Nothing is computed here:
the caller passes the engine's figure (``None`` = no fixed limit) and the charges inside it (``None`` = not priced)."""
from __future__ import annotations

from decimal import Decimal

from ofo.engine.metrics import loss_magnitude, profit_before_charges_shown_as_zero, profit_used_by_charges
from ofo.errors.explanations import ExplanationText, join_explanations, render_explanation


def lose_words(max_loss: Decimal | None, index: str, charges: Decimal | None,
               stt_line: ExplanationText | None, *, exit_now: bool = False) -> ExplanationText:
    """A zero maximum loss reads "At most ₹0.00 at expiry, ..." ("cannot lose" is a banned phrase, ADR-003).
    ``exit_now``: it is the trade's expiry day, so the sentence says the charges are counted as if exited now; the
    loss stays the one at expiry (ADR-366 proposed)."""
    if max_loss is None:
        return render_explanation("summary_lose_unlimited", index=index)
    if charges is None:
        return render_explanation("summary_lose_at_most", amount=max_loss)
    said = render_explanation("summary_lose_at_most_exit_now" if exit_now else "summary_lose_at_most_with_charges",
                              amount=max_loss, charges=charges)
    return join_explanations([said, *filter(None, [stt_line])], " ")


def no_profit_words(max_profit: Decimal | None, charges: Decimal | None, *,
                    exit_now: bool = False) -> ExplanationText | None:
    """Issue #713 (ADR-346 proposed): why a Max Profit is not above zero, or ``None`` when it is (or has no limit).
    ``max_profit`` is the figure shown, ``charges`` the charges inside it. When there was a profit before them the
    sentence names both amounts; otherwise the position cannot make money at any level.
    ``charges`` count an exit, which settlement never charges (ADR-320 (2)), so the sentence is about exiting and never
    says they use up what is made AT EXPIRY. ``exit_now``: the figure stands beside "If held to expiry"."""
    if max_profit is None or max_profit > 0:
        return None
    before = profit_used_by_charges(max_profit, charges)
    if before is None:
        return render_explanation("summary_make_none")
    return render_explanation("summary_make_none_exit_now" if exit_now else "summary_make_none_after_charges",
                              charges=charges, before=before)


def under_half_words(max_profit: Decimal | None, charges: Decimal | None) -> ExplanationText | None:
    """ADR-366 (proposed): why a Max Profit above zero shows as 0, or ``None`` when it does not. It is only the note
    beside a figure shown in whole rupees: the "What can I make?" sentence and the ratio are unchanged. A placed
    trade's whole-trade figures are in paise, so they never get it."""
    if max_profit is None:
        return None
    shown_as_zero, before = profit_before_charges_shown_as_zero(max_profit, charges)
    if not shown_as_zero:
        return None
    if before is None:
        return render_explanation("summary_make_under_half_before_charges", amount=max_profit)
    return render_explanation("summary_make_under_half", charges=charges, amount=max_profit, before=before)


def placed_lose_words(worst: Decimal | None, index: str, charges: Decimal | None,
                      stt_line: ExplanationText | None, *, exit_now: bool = False) -> ExplanationText:
    """ADR-341, ADR-354, ADR-356 (1) (proposed): the same answer for a PLACED trade with a paper book (paper, or
    held at the broker), from its signed worst result (``None`` =
    no fixed limit). Above zero it says that result, as the Max Loss tile does: after the charges with the exercise STT
    that is not in it, or "before charges and taxes" when they are not priced. Else :func:`lose_words` on the loss."""
    if worst is None or worst <= 0:
        loss = None if worst is None else loss_magnitude(worst)
        return lose_words(loss, index, charges, stt_line, exit_now=exit_now)  # type: ignore[arg-type]
    if charges is None:
        return render_explanation("placed_worst_result", amount=worst)
    said = render_explanation("placed_worst_result_exit_now" if exit_now else "placed_worst_result_with_charges",
                              amount=worst, charges=charges)
    return join_explanations([said, *filter(None, [stt_line])], " ")


def make_words(max_profit: Decimal | None, index: str, charges: Decimal | None,
               at_zero: bool = False, *, exit_now: bool = False) -> ExplanationText:
    """``at_zero`` = the figure is the value with the index at 0 only (#692 item 1), and the sentence says so, also
    beside the expiry-day pair (``exit_now``). A figure not above zero gives its reason first (#713)."""
    if max_profit is None:
        return render_explanation("summary_make_unlimited", index=index)
    none = no_profit_words(max_profit, charges, exit_now=exit_now)
    if none is not None:
        return none
    if at_zero:
        if charges is None:
            return render_explanation("summary_make_at_most_at_zero", amount=max_profit, index=index)
        return render_explanation("summary_make_at_most_at_zero_exit_now" if exit_now else
                                  "summary_make_at_most_at_zero_with_charges", amount=max_profit, index=index,
                                  charges=charges)
    if charges is None:
        return render_explanation("summary_make_at_most", amount=max_profit)
    return render_explanation("summary_make_at_most_exit_now" if exit_now else "summary_make_at_most_with_charges",
                              amount=max_profit, charges=charges)

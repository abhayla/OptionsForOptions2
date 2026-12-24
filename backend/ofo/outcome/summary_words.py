"""The "What can I lose?" / "What can I make?" sentences of the outcome summary and of a whole trade (ADR-082 (2),
ADR-071): one home, so a plan and a paper trade can never word the same figure differently. Nothing is computed here:
the caller passes the engine's figure (``None`` = no fixed limit) and the charges inside it (``None`` = not priced)."""
from __future__ import annotations

from decimal import Decimal

from ofo.engine.metrics import profit_used_by_charges
from ofo.errors.explanations import ExplanationText, join_explanations, render_explanation


def lose_words(max_loss: Decimal | None, index: str, charges: Decimal | None,
               stt_line: ExplanationText | None) -> ExplanationText:
    """A zero maximum loss reads "At most ₹0.00 at expiry, ..." ("cannot lose" is a banned phrase, ADR-003)."""
    if max_loss is None:
        return render_explanation("summary_lose_unlimited", index=index)
    if charges is None:
        return render_explanation("summary_lose_at_most", amount=max_loss)
    said = render_explanation("summary_lose_at_most_with_charges", amount=max_loss, charges=charges)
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


def make_words(max_profit: Decimal | None, index: str, charges: Decimal | None, *,
               exit_now: bool = False) -> ExplanationText:
    if max_profit is None:
        return render_explanation("summary_make_unlimited", index=index)
    none = no_profit_words(max_profit, charges, exit_now=exit_now)
    if none is not None:
        return none
    if charges is None:
        return render_explanation("summary_make_at_most", amount=max_profit)
    return render_explanation("summary_make_at_most_exit_now" if exit_now else "summary_make_at_most_with_charges",
                              amount=max_profit, charges=charges)

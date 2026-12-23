"""#692: a plan target worked from a max profit that is only the value at index 0 says so; the number is unchanged."""
from __future__ import annotations

from decimal import Decimal

from ofo_app.routes.adjustment_plan import TARGET_KEY, Bases, _level_out, with_rupee_figures

AT_ZERO = "50 % of max profit (if the index falls to 0)"


def test_typed_target_level_says_it_and_keeps_the_rupees() -> None:
    plain = _level_out("50", None, Decimal("1000"), 1, "target_rupees", "plan_target_words")
    marked = _level_out("50", None, Decimal("1000"), 1, "target_rupees", "plan_target_words", at_zero=True)
    assert (marked["words"], plain["words"]) == (AT_ZERO, "50 % of max profit")
    assert marked["rupees"] == plain["rupees"]


def test_saved_plan_target_says_it_and_keeps_the_rupees() -> None:
    values = {"target": Decimal("50"), "target_words": "50 % of max profit", "stop": None}
    body = {"guards": {TARGET_KEY: "50"}}
    plain = with_rupee_figures(values, body, Bases(Decimal("1000"), None, 1))
    marked = with_rupee_figures(values, body, Bases(Decimal("1000"), None, 1, max_profit_at_zero=True))
    assert (marked["target_words"], plain["target_words"]) == (AT_ZERO, "50 % of max profit")
    assert marked["target_rupees"] == plain["target_rupees"]

"""Item 90 (ADR-267 amendment): no screen text shows a raw rule id. A day rule is named by its own words, a level
watch or a plan line by its label. No database: the functions alone."""
from __future__ import annotations

from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from ofo.adjustment import playbook_eval as pe
from ofo_app import adjustment_check as check
from ofo_app.routes import plan_watch
from ofo_app.routes.adjustment_check import result_out

CARRY = "day.beforeWeekend.1500.0"
CARRY_WORDS = "The last session before a weekend, 15:00: "


def _plain(text: str, rule_id: str) -> None:
    assert rule_id not in text and "day." not in text, text


@pytest.mark.parametrize("label", ["Run the carry check", None])
def test_a_day_rule_flag_the_percent_line_refuses_names_the_rule(label):
    text = str(check.condition_line(CARRY, label, "%", "15:02", "15:00"))
    _plain(text, CARRY)
    assert text.startswith(CARRY_WORDS), text


@pytest.mark.parametrize("rule_id", ["watch.level.above", "stop.credit_x", "plan.rupee_loss", "plan.rupee_profit",
                                     "some.unknown.id"])
def test_an_app_made_id_is_never_the_words(rule_id):
    assert rule_id not in str(check.condition_line(rule_id, None, None, "@@", "0.0000"))


@pytest.mark.parametrize(("rule_id", "body"), [(CARRY, None), (CARRY, {}), ("day.weekday.1100.2", None),
                                               ("day:expiry.1430.5", None), ("watch.level.below", None)])
def test_a_not_checked_row_carries_words(rule_id, body):
    row = result_out(pe.NotChecked(rule_id, rule_id, pe.DAY_RULE_NOT_CHECKED), None, body=body)
    text = str(row["condition"])
    _plain(text, rule_id)
    assert text


def test_a_not_checked_row_uses_the_neutral_words_not_a_label_that_reads_as_fired():
    body = {"triggers": {"T-10b": {"label": "Time exit reached", "unit": "time"}}}
    row = result_out(pe.NotChecked("R-time", "T-10b", pe.DAY_RULE_NOT_CHECKED), None, body=body)
    assert str(row["condition"]) == "Time exit"


@pytest.mark.parametrize("rule_id", ["T-04", "T-99", "S-02"])
def test_a_catalogue_number_with_no_label_is_words(rule_id):
    texts = [str(check.condition_line(rule_id, None, None, "1.0000", "2.0000")),
             str(result_out(pe.NotChecked(rule_id, rule_id, pe.DAY_RULE_NOT_CHECKED), None, body={})["condition"])]
    assert not any(rule_id in text for text in texts), texts


@pytest.mark.parametrize("rule_id", [CARRY, "plan.rupee_profit", "stop.credit_x"])
def test_the_plan_watch_label_is_never_a_raw_id(rule_id):
    label = plan_watch._label_of(SimpleNamespace(body={}), rule_id)
    _plain(label, rule_id)
    assert label


def test_a_plan_limit_with_no_sentence_is_not_labelled_by_its_id():
    lim = SimpleNamespace(rule_id="plan.rupee_profit", trigger_id="plan.rupee_profit", state="not_checked",
                          amount=D("500"), threshold=None)
    run = SimpleNamespace(out=SimpleNamespace(results=[], limits=[SimpleNamespace(text=None, reason=None)]),
                          state=SimpleNamespace(pnl=None, max_profit=None),
                          ev=SimpleNamespace(limits=[lim], values=[]), body={})
    (line,) = plan_watch._plan_lines_all(run, False)
    assert "plan." not in str(line["label"]), line

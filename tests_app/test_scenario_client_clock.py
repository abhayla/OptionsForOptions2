"""Issues #905 / #902: a scenario client judges its readings on the SCENARIO's clock in every module that uses it, so
the result never depends on the time of day the suite runs (market hours made the stamped REST spot read stale).
"""
from __future__ import annotations

import datetime

from ofo.timeutil import IST
from ofo_app.routes import outcome
from test_adjustment_approaches_route import client_for, load


def test_905_client_for_judges_on_the_scenario_clock() -> None:
    sc = load("ADJ-02")
    client_for(sc)
    assert outcome.server_now() == datetime.datetime.fromisoformat(sc["clock"]["ist"])


def test_905_a_second_scenario_moves_the_clock() -> None:
    client_for(load("ADJ-02"))
    later = load("ADJ-14")
    client_for(later)
    assert outcome.server_now() == datetime.datetime.fromisoformat(later["clock"]["ist"])


def test_905_a_test_that_set_its_own_clock_keeps_it(monkeypatch) -> None:
    own = datetime.datetime(2030, 1, 7, 12, 0, tzinfo=IST)
    monkeypatch.setattr(outcome, "server_now", lambda: own)
    client_for(load("ADJ-02"))
    assert outcome.server_now() == own


def test_905_the_real_clock_is_back_after_a_scenario_test() -> None:
    """Runs after the tests above (file order): the patch never outlives its test."""
    assert abs(outcome.server_now() - datetime.datetime.now(datetime.UTC)) < datetime.timedelta(seconds=5)


def test_905_patching_after_the_client_leaves_the_scenario_clock_behind_at_teardown(monkeypatch) -> None:
    """Review finding: ``monkeypatch`` is undone after the restore fixture, and it saved the scenario clock as "old"."""
    client_for(load("ADJ-02"))
    monkeypatch.setattr(outcome, "server_now", lambda: datetime.datetime(2030, 1, 7, 12, 0, tzinfo=IST))


def test_905_the_next_test_still_reads_the_real_clock() -> None:
    """Runs after the test above (file order)."""
    assert abs(outcome.server_now() - datetime.datetime.now(datetime.UTC)) < datetime.timedelta(seconds=5)

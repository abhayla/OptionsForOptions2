"""A rule that combines the plan's time exit with a loss stop alerts exactly as it did before ADR-351: the time exit
being told (or passed) never silences it, in either member order and either rule order, before, on and after the exit
day, again after "continue", a recovery and a second loss, with either choice of "a missed time exit". The expected
rows are what ``main`` (91254be95) gives for the same runs; ADR-351's own row (``plan.time_exit``) and the rule that
is the time exit alone are not part of the comparison. Real worker process, PATH-97 (loss from 11:42, none from 11:46,
loss again from 12:01, Fri 6 Nov 2026). The worker is stepped frame by frame (``_stepped_worker.py``), never slept for.

Spec basis: ADR-351; ADR-330 (3).
"""
from __future__ import annotations

import asyncio
import datetime
import os
import subprocess
import sys
import time

import _stepped_worker as stepped
import _worker_chain as wc
import pytest
import t19_support as t19
from _scenario_catalogue import load_library
from conftest import ADMIN_SKIP_REASON, DB_SKIP_REASON, _url_or_skip, _with_db, clone_for_file
from ofo.adjustment import plan_diff
from ofo.timeutil import IST
from ofo_app import actionable_alerts as aa
from ofo_app import adjustment_check as check
from ofo_app import scenario_mode
from sqlalchemy.ext.asyncio import create_async_engine
from test_adjustment_opportunities import _call
from test_missed_time_exit_setting import ALERT, QUIET, _choose

pytestmark = pytest.mark.real_preferences
OK = 200
AT = "11:39"
DAYS = {"before": "2026-11-10", "on": "2026-11-06", "after": "2026-11-05"}
ALONE = {"id": "T-10b", "any_of": ["T-10b"]}
LOSS, TIME = "plan_loss_stop", "plan_time_exit"
FIRST_LOSS, RECOVERED, SECOND_LOSS = 2, 5, 8
FRAME_TIMEOUT = 30
MIXES = {"any-loss-first": ("any_of", ["T-06", "T-10b"]), "any-time-first": ("any_of", ["T-10b", "T-06"]),
         "all-loss-first": ("all_of", ["T-06", "T-10b"]), "all-time-first": ("all_of", ["T-10b", "T-06"])}


def expected(mix: str, day: str) -> list[str]:
    """The kinds of the combined rule's rows, oldest first, as main raises them."""
    op, members = MIXES[mix]
    if op == "any_of" and day == "on":  # the time exit holds it open all day (on main too: ADR-351, known fault)
        return [TIME]
    if op == "any_of":
        return [LOSS, LOSS]
    if day != "on":  # all of: no time exit on this day
        return []
    kind = TIME if members[0] == "T-10b" else LOSS
    return [kind, kind]


CASES = [pytest.param(mix, day, alone_first, value, id=(f"{mix}-{day}-{'alone' if alone_first else 'mix'}-first-"
                                                        f"{'alert' if value == ALERT else 'quiet'}"))
         for i, mix in enumerate(MIXES) for j, day in enumerate(DAYS)
         for alone_first, value in [((i + j) % 2 == 0, ALERT if (i // 2 + j) % 2 == 0 else QUIET)]]


class SteppedChain(wc.Chain):
    """``wc.Chain`` whose worker is ``_stepped_worker.py`` and whose ``go_to`` waits for its word on the frame."""

    def start_worker(self) -> None:
        self.done = self.tmp / "frame-done"
        self.done.unlink(missing_ok=True)
        env = dict(os.environ, DATABASE_URL=self.app_url, APP_ENV="test", OFO_SCENARIO=self.path_id,
                   DB_POOL_SIZE="2", DB_MAX_OVERFLOW="0", PYTHONUNBUFFERED="1", **{stepped.DONE_ENV: str(self.done)})
        for name in ("TEST_DATABASE_URL", "TEST_ADMIN_DATABASE_URL", "ALEMBIC_DATABASE_URL"):
            env.pop(name, None)
        env["PYTHONPATH"] = os.pathsep.join([str(wc.ROOT / "backend"), env.get("PYTHONPATH", "")])
        with open(self.log_path, "w") as out:
            self.proc = subprocess.Popen([sys.executable, stepped.__file__], env=env,  # noqa: S603 - our own script
                                         cwd=str(wc.ROOT), stdout=out, stderr=subprocess.STDOUT, text=True)
        deadline = time.monotonic() + wc.START_TIMEOUT
        while "strategies monitored" not in self.log():
            assert self.proc.poll() is None, "the worker process ended at start-up:\n" + self.log()[-1500:]
            assert time.monotonic() < deadline, "the worker process did not start in time:\n" + self.log()[-1500:]
            time.sleep(0.05)

    async def go_to(self, frame: int, settle: float = FRAME_TIMEOUT) -> None:
        """Writes the frame and returns when the worker has checked it and its writes are stored; else it fails."""
        self.done.unlink(missing_ok=True)  # a word written from here on names the frame its cycle really used
        async with self.engine.begin() as conn:
            await scenario_mode.write_frame(conn, self.path_id, frame)
        self.frame = frame
        deadline = time.monotonic() + settle
        while not (self.done.exists() and self.done.read_text() == str(frame)):
            assert self.proc.poll() is None, "the worker process ended:\n" + self.log()[-1500:]
            assert time.monotonic() < deadline, f"frame {frame} not finished in {settle} s:\n{self.log()[-1500:]}"
            await asyncio.sleep(0.02)


@pytest.fixture(scope="module")
async def library_db():
    """One copy of the file's database with the scenario library already in its catalogue: each case is copied from it
    (the catalogue is written once, not once per case)."""
    _url_or_skip("TEST_DATABASE_URL", DB_SKIP_REASON)
    _url_or_skip("TEST_ADMIN_DATABASE_URL", ADMIN_SKIP_REASON)
    app_url, admin_url = await asyncio.to_thread(wc.make_database)
    engine = create_async_engine(app_url)
    try:
        await load_library(engine)
    finally:
        await engine.dispose()  # a connected database cannot be copied
    yield app_url, admin_url
    await asyncio.to_thread(wc.drop_database, app_url, admin_url)


@pytest.fixture
async def chain_for(library_db, monkeypatch, tmp_path):
    made: list[tuple[SteppedChain, str, str]] = []

    async def make(path_id: str) -> SteppedChain:
        app_url, admin_url = library_db
        name = await asyncio.to_thread(clone_for_file, admin_url, app_url)
        urls = _with_db(app_url, name), _with_db(admin_url, name)
        chain = SteppedChain(path_id, urls[0], tmp_path)
        made.append((chain, *urls))
        return chain
    yield make
    for chain, app_url, admin_url in made:
        await chain.close()
        await asyncio.to_thread(wc.drop_database, app_url, admin_url)


async def _mix_rows(c) -> list[dict]:
    return [r for r in await c.alerts() if r["rule_id"] == "MIX"]


async def _continue_all(c) -> None:
    status, active = await _call("GET", "/api/alerts/active")
    assert status == OK, active
    for row in active["alerts"]:
        if row["strategy_id"] == c.sid:
            status, reply = await _call("POST", f"/api/alerts/{row['id']}/answer", {"answer": "continue"})
            assert status == OK, reply


@pytest.mark.parametrize(("mix", "day", "alone_first", "value"), CASES)
async def test_a_combined_rule_alerts_as_before(chain_for, monkeypatch, mix, day, alone_first, value):  # noqa: PLR0913
    c = await chain_for("PATH-97")
    await c.seed(monkeypatch, plan=False)
    monkeypatch.setattr(plan_diff, "added", lambda *_: [])  # a combined rule comes from an own playbook
    op, members = MIXES[mix]
    rules = [{"id": "MIX", op: members}, ALONE]
    await c.type_plan(guards={}, t06_percent="5", time_exit=AT, time_exit_on=DAYS[day], keep=("T-06",),
                      rules=rules[::-1] if alone_first else rules)
    await _choose(value)(c)
    c.start_worker()
    for frame in range(FIRST_LOSS + 1):
        await c.go_to(frame)
    kinds = expected(mix, day)
    assert [r["kind"] for r in await _mix_rows(c)] == kinds[:1], (await c.alerts(), c.log()[-1500:])
    await _continue_all(c)
    for frame in range(FIRST_LOSS + 1, SECOND_LOSS + 1):
        await c.go_to(frame)
    assert [r["kind"] for r in await _mix_rows(c)] == kinds, (await c.alerts(), c.log()[-1500:])


@pytest.mark.parametrize("row_id", ["MIX", "MIX.x261106"], ids=["whole_trade", "one_legs_expiry"])
async def test_the_time_exits_telling_never_writes_a_combined_rules_row(chain_for, monkeypatch, row_id):
    """An open alert of a rule "time AND loss" is not the time exit's row: the time exit raises its own. ADR-360 (8):
    also when that alert is kept under one sold leg's expiry."""
    c = await chain_for("PATH-97")
    await c.seed(monkeypatch, plan=False)
    at = datetime.datetime(2026, 11, 6, 11, 40, tzinfo=IST)
    since = datetime.datetime(2026, 11, 5, 11, 39, tzinfo=IST)
    async with c.engine.begin() as conn:
        mixed = await aa.raise_actionable(conn, "owner", c.sid, row_id, TIME, at=at, value=None, threshold=None,
                                          trigger_id="T-10b", label="Time exit reached")
        own = await aa.raise_time_exit(conn, "owner", c.sid, "T-10b", since=since, words="the date passed", at=at,
                                       combined=frozenset({"MIX"}), value=None, threshold=None, trigger_id="T-10b")
    assert own.id != mixed.id, own
    async with c.engine.connect() as conn:
        kept = await aa._get(conn, "owner", mixed.id)
    assert kept.rule_id == row_id and kept.timeline == mixed.timeline and kept.escalated_at is None, kept


def test_the_cheapest_figure_never_takes_the_time_exit_of_a_passed_day(monkeypatch):
    """T-19 is not the time exit: its cheapest approach reads A-35 as before ADR-351, whatever the user's choice."""
    seen = []
    real = check.exit_inputs_of
    monkeypatch.setattr(check, "exit_inputs_of",
                        lambda *a, **kw: seen.append(kw.get("missed_quiet")) or real(*a, **kw))
    sc = t19.load("ADJ-02")
    t19.cheapest(sc)
    assert seen == [True], seen

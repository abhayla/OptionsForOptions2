"""D-36 (GC-ICLIVE-D): the adjustment check and the Review adjustment drawer, COUNTED.

Both routes run for real (real readers, real OutcomeMargin, real KiteMargin) on the seeded ADJ-02 iron condor (four
legs, NIFTY) in scenario mode on a fresh migrated database. Only the broker's HTTP transport is replaced by a counting
wrapper over the scenario's own recorded-shape transport (``Scenario.margin_transport``): it records every Kite call
(GET /user/margins = available funds, POST /margins/basket = basket), the most in flight at once, and how many pool
connections are checked out at the moment of a broker call. A SQLAlchemy ``before_cursor_execute`` listener counts
statements. Nothing reaches Kite.

BEFORE the fix (code of 23 Nov, measured by this file; cold margin cache, one request each, ADJ-02 = 15 approaches
asked, 7 with an After leg and a figure, 6 distinct baskets because A-26 and A-27 share one):

    route                         funds basket kite-total SQL  conns held in broker wait  max in flight
    POST adjustment-approaches      7      6      13      12            1                      1
    GET  adjustment-check           2      1       3      20            1                      1

One of the funds calls per request is the regime read (``regime_inputs.in_scenario`` -> ``available_margin``), a
separate reader; the margin reads own 6 (approaches) and 1 (check). Live (23 Nov) had ~15 distinct baskets, so ~30
sequential Kite calls, and the pool (DB_POOL_SIZE=2, no overflow) was held across every one of them.

The replies of both routes for these inputs are the goldens in tests_app/golden_d36/ (recorded BEFORE the fix); the
reply-unchanged tests compare the full JSON, every number and the order, after any change.
Run: /root/ofo-db-fresh.sh python -m pytest -q -p no:cacheprovider -c pytest-app.ini \
  tests_app/test_d36_adjustment_counts.py
"""
from __future__ import annotations

import json
import os
import pathlib
import threading
import time
from dataclasses import dataclass, field

import test_adjustment_check as base
from _stand_in_worker import stand_in_worker
from httpx import ASGITransport, AsyncClient
from ofo_app import db as app_db
from ofo_app import scenario_mode
from sqlalchemy import event

_reset_engine, _seeded = base._reset_engine, base._seeded
app_db_url = base.app_db_url  # the fixture, by name

GOLDEN = pathlib.Path(__file__).resolve().parent / "golden_d36"
SCENARIO = "ADJ-02"
OK = 200
SLEEP = 0.03  # each fake Kite call takes this long, so an overlap shows as in-flight > 1


@dataclass
class Counts:
    funds: int = 0
    basket: int = 0
    sql: int = 0
    held_in_wait: int = 0  # most pool connections checked out at the moment of a broker call
    in_flight: int = 0
    max_in_flight: int = 0
    baskets: list = field(default_factory=list)  # the basket request bodies, in order
    lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def kite(self) -> int:
        return self.funds + self.basket


def _wrap_transport(monkeypatch, counts: Counts, fail_basket_number: int | None = None,
                    fail_funds: bool = False) -> None:
    """The counting wrapper over the scenario's transport; ``fail_basket_number`` makes that one basket call a
    Kite network failure (HTTP 503) to prove a failed read stays its own."""
    real = scenario_mode.Scenario.margin_transport

    def counting(self, method, url, headers, body):
        engine = app_db.get_engine()
        with counts.lock:
            counts.in_flight += 1
            counts.max_in_flight = max(counts.max_in_flight, counts.in_flight)
            counts.held_in_wait = max(counts.held_in_wait, engine.pool.checkedout())
            if method == "GET":
                counts.funds += 1
                number = None
            else:
                counts.basket += 1
                counts.baskets.append(body)
                number = counts.basket
        try:
            time.sleep(SLEEP)
            if fail_funds and method == "GET":
                return 503, '{"status": "error", "error_type": "NetworkException"}'
            if number is not None and number == fail_basket_number:
                return 503, '{"status": "error", "error_type": "NetworkException"}'
            return real(self, method, url, headers, body)
        finally:
            with counts.lock:
                counts.in_flight -= 1

    monkeypatch.setattr(scenario_mode.Scenario, "margin_transport", counting)


async def _run(method: str, strategy_id: int, counts: Counts, body: dict | None = None):
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    _reset_engine()
    engine = app_db.get_engine()

    def count_sql(*_a):
        counts.sql += 1
    event.listen(engine.sync_engine, "before_cursor_execute", count_sql)
    app = stand_in_worker(create_app())
    url = f"/api/strategies/{strategy_id}/" + ("adjustment-approaches" if method == "POST" else "adjustment-check")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await (ac.post(url, json=body or {}) if method == "POST" else ac.get(url))
    await app_db.close_db()
    return r.status_code, r.json()


def _no_ids(value):
    """FD3 item 6: the strategy's id is whatever the database's sequence gave (1 on a fresh database, 123 on a used
    one); the golden files carry 1, so the id is normalised, nothing else."""
    if isinstance(value, dict):
        return {k: (1 if k == "strategy_id" and isinstance(v, int) else _no_ids(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_no_ids(v) for v in value]
    return value


def _clean(reply: dict) -> dict:
    reply = dict(reply)
    reply.pop("timing", None)  # a wall-clock field of the dev reply; the only one
    return _no_ids(json.loads(json.dumps(reply, sort_keys=True)))


def _golden(name: str, reply: dict) -> None:
    path = GOLDEN / f"{name}.json"
    if os.environ.get("D36_WRITE_GOLDEN") == "1":
        path.write_text(json.dumps(_clean(reply), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    assert _clean(reply) == json.loads(path.read_text(encoding="utf-8")), f"{name}: the reply changed"


async def _counted(app_db_url, monkeypatch, method, fail=None, fail_funds=False):
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    counts = Counts()
    _wrap_transport(monkeypatch, counts, fail, fail_funds)
    status, body = await _run(method, sid, counts)
    return counts, status, body


async def test_approaches_counts_and_reply(app_db_url, monkeypatch, capsys):
    counts, status, body = await _counted(app_db_url, monkeypatch, "POST")
    assert status == OK, body
    with capsys.disabled():
        print(f"\nD36 APPROACHES funds={counts.funds} basket={counts.basket} kite={counts.kite} sql={counts.sql} "
              f"held={counts.held_in_wait} max_in_flight={counts.max_in_flight} "
              f"approaches={len(body['approaches'])}")
    # ADR-248 / ADR-365 added one key: pinned here (a saved plan, real store), taken out, the golden guards the rest
    cards = body.pop("suggested")
    assert cards["message"] is None and [c["id"] for c in cards["cards"]] == ["A-11", "A-01"]
    for c in body["criteria"]:  # later than the golden (ADR-364 (5)): every approach here is covered, so no cell has it
        for cell in c["values"].values():
            assert cell.pop("no_cover_text") is None
    _golden("approaches", body)


async def test_check_counts_and_reply(app_db_url, monkeypatch, capsys):
    counts, status, body = await _counted(app_db_url, monkeypatch, "GET")
    assert status == OK, body
    with capsys.disabled():
        print(f"\nD36 CHECK funds={counts.funds} basket={counts.basket} kite={counts.kite} sql={counts.sql} "
              f"held={counts.held_in_wait} max_in_flight={counts.max_in_flight}")
    _golden("check", _without_later_additions(body))


# The check golden predates two additions to the reply. Each is pinned here exactly and taken out, so the golden still
# guards every other key, figure and order.
NOT_CHECKED_NAMES = [  # item 90: a not-checked result is named in words (was null), in the reply's order
    "Gap at the open of at least this %",
    "Premium still left to earn is this many x the adjustment's cost or below",
    "Loss reaches this % of the margin blocked",
    "Time exit reached",
]
WATCHED = [  # item 88 (ADR-350 (2)): (rule, its one condition line), in the reply's order; none needs all conditions
    ("T-02", "Spot crosses a breakeven: profit or loss at expiry if the index stays at its current level "
             "\u20b95,726.50 (rule: below \u20b90.00)"),
    ("T-14", "Loss from a 1% move (gamma) at least this % of margin: 1.0631 % (rule 3.0000 %)"),
    ("T-11", "Options' IV changed this many points since entry: 0.0523 pts (rule 3.0000 pts)"),
    ("T-06", "Loss reaches this % of max loss: 7.9512 % (rule 50.0000 %)"),
    ("T-07", "Profit reaches this % of max profit: 0.0000 % before charges (rule 50.0000 %)"),
    ("T-18", "Adjustments used reach the plan's maximum: 0 (rule 2)"),
    ("stop.credit_x", "Loss reached 2x the net credit collected so far: \u20b91,612.00 (rule \u20b911,453.00)"),
]


def _without_later_additions(body: dict) -> dict:
    body = dict(body)
    assert body.pop("watched") == [
        {"rule_id": rule, "trigger_id": rule, "needs_all": False, "conditions": [line]} for rule, line in WATCHED]
    assert [r["condition"] for r in body["results"] if r["kind"] == "not_checked"] == NOT_CHECKED_NAMES
    body["results"] = [{**r, "condition": None} if r["kind"] == "not_checked" else r for r in body["results"]]
    return body


# ---- AFTER (Tests first: the targets of the fix, D-36) ----------------------------------------------------------
# The margin reads' available-funds figure is read once per request (the regime read is one more, its own reader),
# every basket is still asked once, no connection is held while the broker is waited on, and the independent basket
# reads run together but bounded (the limiter's 10/s and 5 s rules; MAX_TOGETHER below).
MAX_TOGETHER = 4
FUNDS_READS = 2  # one for the margins (this request) + the regime read
MIN_TOGETHER = 2
DISTINCT_BASKETS = 6


async def test_after_approaches_one_funds_read_for_margins_no_connection_held_reads_together(
        app_db_url, monkeypatch):
    counts, status, _body = await _counted(app_db_url, monkeypatch, "POST")
    assert status == OK
    assert counts.funds <= FUNDS_READS, "one funds read for the margins + the regime read"
    assert counts.basket == DISTINCT_BASKETS, "a basket asked N times is asked once, none is skipped"
    assert counts.held_in_wait == 0, "no database connection is checked out while the broker is waited on"
    assert MIN_TOGETHER <= counts.max_in_flight <= MAX_TOGETHER, "independent reads together, bounded"


async def test_after_check_no_connection_held_in_the_broker_wait(app_db_url, monkeypatch):
    counts, status, _body = await _counted(app_db_url, monkeypatch, "GET")
    assert status == OK
    assert counts.held_in_wait == 0
    assert (counts.basket, counts.funds) == (1, 2)  # one margin read + the regime read, unchanged


async def test_after_a_failed_basket_read_is_its_own_figure_not_available_no_retry(app_db_url, monkeypatch):
    """One basket call fails (HTTP 503 from Kite): that approach says plainly it could not be read, no figure, the
    others keep their golden figures, and the failed basket is not asked again (ADR-016 to ADR-019)."""
    counts, status, body = await _counted(app_db_url, monkeypatch, "POST", fail=3)
    assert status == OK, body
    assert counts.basket == DISTINCT_BASKETS, "no automatic retry"
    golden = {a["id"]: a for a in json.loads((GOLDEN / "approaches.json").read_text(encoding="utf-8"))["approaches"]}
    failed = [a for a in body["approaches"] if (a.get("margin") or {}).get("state") not in
              (None, "stated", "not_needed")]
    assert len(failed) >= 1
    for a in failed:
        assert a["margin"]["value"] is None
        assert "could not be read" in a["margin"]["reason"]
    stated_gold = {i for i, a in golden.items() if (a.get("margin") or {}).get("state") == "stated"}
    for a in body["approaches"]:
        if a not in failed and a["id"] in stated_gold:
            assert a["margin"] == golden[a["id"]]["margin"]
            assert a["after_legs"] == golden[a["id"]]["after_legs"]  # the other figures stay


async def test_round2_a_failed_funds_read_makes_every_approach_not_available_one_funds_call_no_retry(
        app_db_url, monkeypatch):
    """D-36 round 2: Kite's funds read fails. Every approach with an After leg says its margin could not be read (no
    figure, nothing guessed); the margins asked Kite for funds exactly once (+ the regime read's own), no basket was
    asked without the funds figure, and nothing was retried (ADR-016 to ADR-019)."""
    counts, status, body = await _counted(app_db_url, monkeypatch, "POST", fail_funds=True)
    assert status == OK, body
    assert counts.funds == FUNDS_READS, "one for the margins (shared by all approaches) + the regime read, no retry"
    assert counts.basket == 0
    golden = json.loads((GOLDEN / "approaches.json").read_text(encoding="utf-8"))["approaches"]
    stated = {a["id"] for a in golden if (a.get("margin") or {}).get("state") == "stated"}
    shown = [a for a in body["approaches"] if a["id"] in stated]
    assert len(shown) == len(stated) >= 1
    for a in shown:
        assert a["margin"]["state"] != "stated"
        assert a["margin"]["value"] is None
        assert "could not be read" in a["margin"]["reason"]

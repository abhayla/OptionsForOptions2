"""REQ-165 AC-6 (REQ-115 AC-4 / AC-6, ADR-309): every answer state of GET /api/strategies/{id}/adjustment-check.

The seeded scenario iron condor ADJ-02 with one open alert record. The worker's monitoring answer and its stored result
are given through the route's two seams; the stored result itself is the product's own check, written and read through
``check_results`` (``_stand_in_worker``). The real two-process chain is ``test_adjustment_check_worker_result.py``."""
from __future__ import annotations

import datetime
import logging
from decimal import Decimal

import pytest
from _stand_in_worker import stand_in_worker
from httpx import ASGITransport, AsyncClient
from ofo_app import adjustment_check as check
from ofo_app import check_results, playbook_store, side_closed, strategy_pause_store
from ofo_app import db as app_db
from ofo_app.routes import adjustment as approaches
from ofo_app.routes import adjustment_check as route
from ofo_app.routes.monitoring_status import get_reader
from test_adjustment_check import _reset_engine, _seeded, app_db_url  # noqa: F401 - app_db_url is a fixture

OK = 200
SCENARIO = "ADJ-02"
FIRED_AT = datetime.datetime(2026, 11, 2, 9, 45, tzinfo=datetime.UTC)
NOT_CHECKED = "Not checked yet."


async def _record(engine, sid: int, rule: str = "T-06", **over) -> None:
    facts = {"trigger_id": "T-06", "stage": "Middle", "value": Decimal("61.0000"), "threshold": Decimal("50.0000"),
             "cmp": "ge", "label": "Loss as % of max loss", "unit": "%"} | over
    async with engine.begin() as conn:
        await playbook_store.open_suggestion(conn, "owner", sid, rule, shown_at=FIRED_AT, **facts)


async def _get(sid: int, entry: tuple[str, str] | None = None, result: str = "worker",
               age: datetime.timedelta = datetime.timedelta()) -> dict:
    """``entry``: the monitoring answer as (status, reason), None = active. ``result``: the stored result the worker
    has: "worker" (checked from these inputs), "none", or "must_not_be_read"."""
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    _reset_engine()
    app = stand_in_worker(create_app(), age=age)
    if entry is not None:
        async def monitoring():
            async def read(ids, _now):
                return {i: route.monitoring_state.Entry(i, *entry, "", None) for i in ids}
            return read
        app.dependency_overrides[get_reader] = monitoring
    if result != "worker":
        async def results():
            async def read(_sid, _now, _fingerprint):
                assert result != "must_not_be_read", "a result was read while the worker is not to be trusted"
            return read
        app.dependency_overrides[route.get_result_reader] = results
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/adjustment-check")
    await app_db.close_db()
    assert r.status_code == OK, r.text
    return r.json()


def _no_values(body: dict) -> None:
    assert (body["limits"], body["withheld"], body["stage"]) == ([], None, {"name": None, "index": None})
    assert (body["as_of"], body["as_of_text"]) == (None, None)
    assert not [x for x in body["results"] if x["kind"] != "flag" or x.get("live_value") is not None]


def _record_row(body: dict, rule: str = "T-06") -> dict:
    row, = [x for x in body["results"] if x["rule_id"] == rule and x["kind"] == "flag"]
    assert row["fired_at"].startswith("2026-11-02") and row["suggestion_id"] and row["wording"], row
    return row


@pytest.mark.parametrize("reason", ["workers_down", "no_bus", "state_unreadable"])
async def test_a_worker_down_or_unreadable_shows_the_paused_answer_the_open_alert_and_nothing_old(
        app_db_url, monkeypatch, reason):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid)
    body = await _get(sid, ("paused", reason), "must_not_be_read")
    _no_values(body)
    assert body["monitoring"]["badge_text"] == "Monitoring paused" and body["monitoring"]["reason"] == reason
    assert body["monitoring"]["reason_text"].startswith("Not being watched")
    assert body["not_checked_text"] is None
    row = _record_row(body)
    assert (row["value"], row["threshold"], row["condition"]) == (
        "61.0000", "50.0000", "Loss as % of max loss: 61.0000 % (rule 50.0000 %)")
    assert [x["rule_id"] for x in body["results"]] == ["T-06"]


NO_BUS_SENTENCE = ("Not being watched here: this server is not set up to share prices with its background worker, "
                   "so it cannot tell.")
NO_WORKER_SENTENCE = "Not being watched: no worker has reported in the last 2 minutes."


async def _real_get(sid: int, monkeypatch, redis_url, mode: str | None) -> tuple[dict, str]:
    """The real app in one feed mode with an empty bus: the real route, monitoring reader and result reader."""
    import redis.asyncio as aioredis  # noqa: PLC0415
    if mode is None:
        monkeypatch.delenv("FEED_MODE", raising=False)
    else:
        monkeypatch.setenv("FEED_MODE", mode)
    monkeypatch.setenv("REDIS_URL", redis_url)
    bus = aioredis.from_url(redis_url, decode_responses=True)
    await bus.flushdb()  # no heartbeat, no state, no result
    await bus.aclose()
    from ofo_app.main import create_app  # noqa: PLC0415
    _reset_engine()
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/adjustment-check")
    await app_db.close_db()
    assert r.status_code == OK, r.text
    return r.json(), r.text


def _paused_badge(body: dict, reason: str, sentence: str, text: str) -> None:
    said = body["monitoring"]
    assert (said["watch_state"], said["reason"], said["badge_text"], said["reason_text"]) == (
        "paused", reason, "Monitoring paused", sentence)
    assert body["not_checked_text"] is None and NOT_CHECKED not in text


#: what origin/main's route answers for this scenario in the default feed mode (read from origin/main on 24 Dec 2026):
#: rule -> (limit shown, stop loss in rupees, the card's sentence)
MAIN_LIMITS = {
    "T-07": ("50.0000", None, "Target: profit of 50 % of max profit, before charges"),
    "T-06": ("50.0000", "10136.7500", "Stop: loss of 50 % of max loss (\u20b910,136.75); 40 % nearer expiry"),
    "stop.credit_x": ("2.0000", "11453.0000",
                      "Stop: loss of 2 x credit (\u20b911,453.00), whichever comes first"),
}
MAIN_FLAGS = {"T-01": ("0.3416", "0.5000"), "T-03": ("0.4103", "0.3500"), "T-09": ("2.7000", "3.0000"),
              "sit.S-02": ("0.2120", "0.1500")}


@pytest.mark.parametrize("mode", [None, "inprocess"])  # None: FEED_MODE unset, the default
async def test_in_process_computes_its_own_check_under_the_paused_badge(app_db_url, monkeypatch, redis_url, mode):  # noqa: F811
    """No worker runs in this mode: the screen shows the check it makes itself, never "Not checked yet.", and says
    nothing is watching. The open record stays."""
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid)
    body, text = await _real_get(sid, monkeypatch, redis_url, mode)
    _paused_badge(body, "no_bus", NO_BUS_SENTENCE, text)
    assert (body["as_of"], body["as_of_text"]) == ("2026-11-06T11:40:00+05:30", "As of 11:40:00 IST")
    assert body["stage"] == {"name": "Middle", "index": 1}
    limits = {x["rule_id"]: (x["threshold"], x["amount"], x["text"]) for x in body["limits"] if x["state"] == "checked"}
    assert limits == MAIN_LIMITS
    flags = {x["rule_id"]: (x["value"], x["threshold"]) for x in body["results"]
             if x["kind"] == "flag" and x["rule_id"] != "T-06"}
    assert flags == MAIN_FLAGS
    _record_row(body)


async def test_in_process_an_open_record_of_a_rule_the_check_does_not_read_is_still_shown(
        app_db_url, monkeypatch, redis_url):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-03")
    await _record(app_db_url, sid, "watch.level.above", trigger_id="watch.level.above")
    body, _text = await _real_get(sid, monkeypatch, redis_url, None)
    assert body["limits"]
    _record_row(body, "watch.level.above")


async def test_bus_mode_with_no_worker_computes_and_shows_nothing(app_db_url, monkeypatch, redis_url):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid)

    def never(*_a, **_k):
        raise AssertionError("bus mode computed a check")
    monkeypatch.setattr(route, "run_check", never)
    body, text = await _real_get(sid, monkeypatch, redis_url, "bus")
    _no_values(body)
    _paused_badge(body, "workers_down", NO_WORKER_SENTENCE, text)
    _record_row(body)


async def test_in_process_a_paused_check_and_a_trade_with_no_plan_keep_the_open_alert(
        app_db_url, monkeypatch, redis_url):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid)
    async with app_db_url.begin() as conn:
        now = await route.settings_store.database_now(conn)
    monkeypatch.setattr(strategy_pause_store, "pause_of", _until(now + datetime.timedelta(days=3650)))
    paused, _text = await _real_get(sid, monkeypatch, redis_url, None)
    assert paused["paused"]["text"] and paused["limits"] == [] and [x["rule_id"] for x in paused["results"]] == ["T-06"]
    monkeypatch.setattr(strategy_pause_store, "pause_of", _until(None))
    none = await _seeded(app_db_url, monkeypatch, "ADJ-01", plan=False)
    await _record(app_db_url, none)
    body, _text = await _real_get(none, monkeypatch, redis_url, None)
    assert body["playbook"]["source"] == "none" and body["limits"] == [] and body["monitoring"] is None
    _record_row(body)


async def test_a_trade_the_live_worker_does_not_list_yet_says_not_checked_and_shows_no_result(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    body = await _get(sid, ("paused", "not_listed"), "must_not_be_read")
    _no_values(body)
    assert body["not_checked_text"] == NOT_CHECKED and body["monitoring"]["reason"] == "not_listed"


async def test_a_live_worker_with_no_matching_result_says_not_checked(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid)
    body = await _get(sid, result="none")
    _no_values(body)
    assert body["not_checked_text"] == NOT_CHECKED and body["monitoring"] is None
    _record_row(body)


async def test_a_matching_result_is_shown_with_its_time_also_while_the_market_is_closed(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    live = await _get(sid)
    assert live["monitoring"] is None and live["not_checked_text"] is None
    assert live["as_of_text"].startswith("As of ") and live["results"] and live["limits"]
    closed = await _get(sid, ("paused", "market_closed"))
    assert closed["monitoring"]["reason_text"] == "The market is closed."
    assert (closed["as_of"], closed["results"], closed["limits"]) == (live["as_of"], live["results"], live["limits"])


async def test_an_old_result_is_not_current_while_the_worker_says_it_is_watching(app_db_url, monkeypatch):  # noqa: F811
    """The stand-in's interval is 30 s, so the 300 s floor applies."""
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid)
    edge = await _get(sid, age=datetime.timedelta(seconds=300))
    assert edge["as_of"] is not None and edge["limits"] and edge["not_checked_text"] is None
    old = await _get(sid, age=datetime.timedelta(seconds=301))
    _no_values(old)
    assert old["not_checked_text"] == NOT_CHECKED and old["monitoring"] is None
    _record_row(old)
    for reason in ("market_closed", "stale"):  # not watching now: the last check stays, with its time
        kept = await _get(sid, ("paused", reason), age=datetime.timedelta(seconds=301))
        assert kept["as_of"] is not None and kept["limits"] and kept["not_checked_text"] is None


@pytest.mark.parametrize(("every", "limit"), [("0", 300), ("100", 300), ("120", 360), ("200.5", "601.5")])
def test_the_age_limit_is_three_intervals_and_never_under_five_minutes(every, limit):
    at = datetime.datetime(2026, 11, 2, 5, 0, tzinfo=datetime.UTC)
    micros = int(Decimal(limit) * 1_000_000)
    assert not check_results.too_old(at, Decimal(every), at + datetime.timedelta(microseconds=micros))
    assert check_results.too_old(at, Decimal(every), at + datetime.timedelta(microseconds=micros + 1))


async def test_yesterdays_result_is_shown_with_its_day(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    today = await _get(sid, ("paused", "market_closed"))
    later = await _get(sid, ("paused", "market_closed"), age=datetime.timedelta(days=1))
    at = datetime.datetime.fromisoformat(later["as_of"])
    day = at.astimezone(route.IST).date()
    assert later["as_of"] == today["as_of"]
    assert today["as_of_text"] == route.render_explanation("check_as_of", time=at)
    assert later["as_of_text"] == route.render_explanation("check_as_of_day", date=day, time=at)


async def test_a_result_worked_out_from_other_inputs_is_not_shown(app_db_url, monkeypatch, redis_url):  # noqa: F811
    """The real reader on a real bus: the stored check carries another fingerprint than the route's own."""
    import redis.asyncio as aioredis  # noqa: PLC0415
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    monkeypatch.setenv("FEED_MODE", "bus")
    monkeypatch.setenv("REDIS_URL", redis_url)
    bus = aioredis.from_url(redis_url, decode_responses=True)
    at = datetime.datetime(2026, 11, 2, 5, 0, tzinfo=datetime.UTC)
    evaluation = route.pe.Evaluation(None, None, (), {}, (), None)
    figures = check_results.Figures(None, None, None, None, None, None, 0)
    await check_results.write(bus, sid, at=at, every=Decimal(30), fingerprint="0" * 64, evaluation=evaluation,
                              state=figures)
    from ofo_app.main import create_app  # noqa: PLC0415
    _reset_engine()
    app = stand_in_worker(create_app())
    del app.dependency_overrides[route.get_result_reader]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        body = (await ac.get(f"/api/strategies/{sid}/adjustment-check")).json()
    await app_db.close_db()
    await bus.delete(check_results.key(sid))
    await bus.aclose()
    _no_values(body)
    assert body["not_checked_text"] == NOT_CHECKED


async def test_in_bus_mode_the_get_computes_nothing_and_reads_no_market_spot_or_margin(app_db_url, monkeypatch):  # noqa: F811
    monkeypatch.setenv("FEED_MODE", "bus")
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid)

    def never(*_a, **_k):
        raise AssertionError("the screen's GET computed or read a price")
    for name in ("state_of", "evaluate_stored", "evaluate_and_remember"):
        monkeypatch.setattr(check, name, never)
    monkeypatch.setattr(route, "run_check", never)
    from ofo_app.main import create_app  # noqa: PLC0415
    _reset_engine()
    app = create_app()  # no stand-in: a stored result is given, the route's own dependencies run

    async def monitoring():
        async def read(ids, _now):
            return {i: route.monitoring_state.Entry(i, "active", "", "", None) for i in ids}
        return read

    async def results():
        async def read(_sid, now, _fingerprint):
            return check_results.CheckResult(now, Decimal(30), "x", route.pe.Evaluation(None, None, (), {}, (), None),
                                             check_results.Figures(None, None, None, None, None, None, 0))
        return read

    async def refuse_reader():
        return never
    app.dependency_overrides[get_reader] = monitoring
    app.dependency_overrides[route.get_result_reader] = results
    for dependency in (approaches.get_market_reader, approaches.get_rest_spot_reader, approaches.get_approach_margin):
        app.dependency_overrides[dependency] = refuse_reader
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/adjustment-check")
    await app_db.close_db()
    assert r.status_code == OK, r.text
    assert r.json()["as_of"] is not None
    _record_row(r.json())


async def test_a_paused_check_and_a_trade_with_no_plan_keep_the_open_alert(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid)
    async with app_db_url.begin() as conn:
        now = await route.settings_store.database_now(conn)
        monkeypatch.setattr(strategy_pause_store, "pause_of", _until(now + datetime.timedelta(hours=1)))
    paused = await _get(sid, result="must_not_be_read")
    assert paused["paused"]["text"] and paused["limits"] == [] and [x["rule_id"] for x in paused["results"]] == ["T-06"]
    assert (paused["as_of"], paused["as_of_text"]) == (None, None)  # nothing was checked: no "As of"
    monkeypatch.setattr(strategy_pause_store, "pause_of", _until(None))
    none = await _seeded(app_db_url, monkeypatch, "ADJ-01", plan=False)
    await _record(app_db_url, none)
    body = await _get(none, result="must_not_be_read")
    assert body["playbook"]["source"] == "none" and body["limits"] == [] and body["monitoring"] is None
    assert (body["as_of"], body["as_of_text"]) == (None, None)
    _record_row(body)


def _until(at):
    async def pause_of(*_args):
        return at
    return pause_of


async def test_an_alert_with_no_comparison_stays_and_a_side_closed_notice_is_not_a_rule_row(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, SCENARIO)
    await _record(app_db_url, sid, "T-10b", trigger_id="T-10b", value=None, threshold=None, cmp=None,
                  label="Time exit", unit="time")
    await _record(app_db_url, sid, side_closed.RULE_PREFIX + "call", trigger_id=None, value=None, threshold=None,
                  cmp=None, label=None, unit=None)
    body = await _get(sid, ("paused", "workers_down"))
    row = _record_row(body, "T-10b")
    assert row["value"] is None and row["cmp"] is None
    assert not [x for x in body["results"] if x["rule_id"].startswith(side_closed.RULE_PREFIX)]


def test_a_fingerprint_that_cannot_be_taken_is_none_and_logged_by_type_only(caplog):
    with caplog.at_level(logging.WARNING, logger="ofo_app.check_results"):
        assert check_results.safe_fingerprint(resolved=object()) is None
    assert "TypeError" in caplog.text

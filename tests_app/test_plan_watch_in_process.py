"""Plan watch in the default feed mode (FEED_MODE unset = in-process, REQ-165 AC-6, REQ-115 AC-6): no worker runs
there, so the route makes its own check and shows the plan's levels, with every plan line "Paused" and the monitoring
badge; an armed line reads "watching" only while this process's paper monitor says it judges the trade. In bus mode
the screen shows the worker's stored check or nothing, never a computed value."""
from __future__ import annotations

import datetime

import pytest
from httpx import ASGITransport, AsyncClient
from ofo_app import db as app_db
from ofo_app import monitoring_state, paper_monitor, settings_store
from ofo_app.routes import plan_watch as pw
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_adjustment_check import (
    _reset_engine,
    _seeded,
    app_db_url,  # noqa: F401 - the fixture of the check tests
)
from test_index_live import FakeProvider, quote
from test_paper_monitor import INDEX, Market
from test_plan_watch import _arm

OK = 200

#: what main's route answers for this scenario (ADJ-01 with one index exit and two leg stops armed), read from
#: origin/main 971d737de: key -> (unit, fires at, now, distance, distance percent)
MAIN_PLAN = {
    "T-07": ("pnl_rupees", "2609.75", "32.50", "2577.25", "98.75"),
    "T-06": ("pnl_rupees", "-10390.25", "32.50", "10422.75", "100.31"),
    "stop.credit_x": ("pnl_rupees", "-10439.00", "32.50", "10471.50", "100.31"),
    "T-01": ("percent", "0.75", "1.74", None, "0.99"),
    "T-02": ("rule_unit", "0.00", "5219.50", None, None),
    "T-03": ("rule_unit", "0.30", "0.18", None, None),
    "T-14": ("percent", "3.00", "0.33", None, "2.67"),
    "T-11": ("rule_unit", "3.00", "0.00", None, None),
    "T-09": ("rule_unit", "3.00", "34.00", None, None),
    "T-18": ("rule_unit", "2.00", "0.00", None, None),
    "sit.S-02": ("rule_unit", "0.15", "0.03", None, None),
    "sit.S-12": ("percent", "40.00", "0.62", None, "39.38"),
}
MAIN_NOT_CHECKED = {"T-13", "T-19", "T-10b"}
MAIN_ARMED = [  # (kind, fires at, now, distance); no monitor claims them, so no price beside a stop (ADR-340 (3))
    ("leg_stop", "90.00", None, None), ("leg_stop", "90.00", None, None), ("index_exit", "23400.00", None, None)]


def _in_process(monkeypatch) -> None:
    monkeypatch.delenv("FEED_MODE", raising=False)


async def _read(sid: int) -> dict:
    """The single route on the real app (no stand-in), and the batch row equal to it."""
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    _reset_engine()
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/plan-watch")
        many = await ac.get(f"/api/plan-watch?strategy_ids={sid}")
    await app_db.close_db()
    assert r.status_code == OK and many.status_code == OK, (r.text, many.text)
    row = many.json()["items"][0]
    assert row["state"] == "ok" and row["watch"] == r.json(), (row, r.json())
    return r.json()


def _section(out: dict, section: str) -> list[dict]:
    return [x for x in out["lines"] if x["section"] == section]


async def test_in_process_shows_mains_plan_lines_paused_with_the_badge(app_db_url, monkeypatch):  # noqa: F811
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _arm(app_db_url, sid)
    out = await _read(sid)
    plan = {x["key"]: x for x in _section(out, "plan")}
    assert set(plan) == set(MAIN_PLAN) | MAIN_NOT_CHECKED, plan
    for key, figures in MAIN_PLAN.items():
        x = plan[key]
        assert (x["unit"], x["fires_at"], x["now"], x["distance_rs"], x["distance_pct"]) == figures, x
        assert x["state"] == "paused", x  # nothing watches a plan line here
    assert {plan[k]["state"] for k in MAIN_NOT_CHECKED} == {"not_computable"}
    assert [(x["kind"], x["fires_at"], x["now"], x["distance_rs"]) for x in _section(out, "armed")] == MAIN_ARMED
    assert {x["state"] for x in _section(out, "armed")} == {"paused"}  # no monitor runs (no LIVE_MARKET)
    assert out["monitoring"]["badge_text"] == "Monitoring paused" and out["monitoring"]["reason"] == "no_bus"
    assert out["as_of"] == "2026-10-28T14:00:00+05:30" and out["not_checked_text"] is None


class _Held(FakeProvider):
    def held_quote(self, instrument_id, now=None):
        return self.quotes.get(instrument_id)


class _Clock:
    at = 0.0

    def __call__(self) -> float:
        return self.at


async def _running_monitor(engine, monkeypatch, *, ticks: bool = True):
    """This process's paper monitor on the real database and a fake live feed, stepped once: (monitor, its clock)."""
    market = Market()
    market.provider = _Held({"NIFTY": INDEX})
    market.feed = type(market.feed)(type(market.feed.ctx)(market.provider, lambda: market.at,
                                                          market.feed.ctx.rate, None), type(market.feed.fanout)(
        market.provider))
    clock = _Clock()

    async def read_settings():
        async with async_sessionmaker(engine)() as session:
            return await settings_store.settings_in_force(session)
    monitor = paper_monitor.PaperMonitor(async_sessionmaker(engine, expire_on_commit=False), lambda: market.feed,
                                         leg_prices=market.leg_prices, read_settings=read_settings, monotonic=clock)
    monkeypatch.setattr(paper_monitor, "_current", monitor)
    await monitor.reload()
    if ticks:
        for key in set(monitor.watched()) | market.provider.vendor_subscribed:  # every held leg, as a live feed quotes
            market.provider.tick(quote(key, "NIFTY", "23050.00" if key == INDEX else "40.00", market.at))
    await monitor.step()
    assert monitor.fires == 0
    return monitor, clock


async def test_in_process_an_armed_line_reads_watching_only_while_the_monitor_judges_it(app_db_url,  # noqa: F811
                                                                                       monkeypatch):
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _arm(app_db_url, sid)
    monitor, clock = await _running_monitor(app_db_url, monkeypatch)
    out = await _read(sid)
    assert {x["state"] for x in _section(out, "armed")} == {"watching"}, out
    assert "watching" not in {x["state"] for x in _section(out, "plan")}
    assert out["monitoring"]["reason"] == "no_bus"
    clock.at = monitoring_state.WATCH_FRESH_S + 1  # the monitor has not passed since
    assert {x["state"] for x in _section(await _read(sid), "armed")} == {"paused"}
    await monitor.step()
    assert {x["state"] for x in _section(await _read(sid), "armed")} == {"watching"}
    monkeypatch.setattr(paper_monitor, "_current", None)  # the monitor stopped
    assert {x["state"] for x in _section(await _read(sid), "armed")} == {"paused"}
    monitor.close()


async def test_in_process_a_monitor_that_cannot_judge_the_exits_claims_nothing(app_db_url, monkeypatch):  # noqa: F811
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _arm(app_db_url, sid)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch, ticks=False)
    assert {x["state"] for x in _section(await _read(sid), "armed")} == {"paused"}
    monitor.close()


async def test_in_process_an_open_record_reads_fired_also_while_checks_are_paused(app_db_url,  # noqa: F811
                                                                                 monkeypatch):
    from ofo_app import playbook_store  # noqa: PLC0415

    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02", plan=False)  # no plan: run_check evaluates nothing
    async with app_db_url.begin() as conn:
        await playbook_store.open_suggestion(
            conn, "owner", sid, "T-06", shown_at=datetime.datetime(2026, 10, 28, 8, 0, tzinfo=datetime.UTC),
            trigger_id="T-06", stage="Middle", value=61, threshold=50, cmp="ge", label="Loss as % of max loss",
            unit="%")
    out = await _read(sid)
    assert [(x["key"], x["state"]) for x in _section(out, "plan")] == [("T-06", "fired")], out


@pytest.mark.parametrize("armed", [False, True])
async def test_bus_mode_with_the_worker_down_computes_and_shows_no_value(app_db_url, monkeypatch, redis_url,  # noqa: F811
                                                                         armed):
    import redis.asyncio as aioredis  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    if armed:
        await _arm(app_db_url, sid)
    monkeypatch.setenv("FEED_MODE", "bus")
    monkeypatch.setenv("REDIS_URL", redis_url)
    bus = aioredis.from_url(redis_url)
    await bus.flushdb()
    await bus.aclose()

    async def never(*_a, **_k):
        raise AssertionError("bus mode computed a check")
    monkeypatch.setattr(pw, "run_check", never)
    if armed:  # this process's monitor claim is not the bus deployment's: the report on the bus is
        monitor, _c = await _running_monitor(app_db_url, monkeypatch)
    out = await _read(sid)
    assert out["monitoring"]["reason"] == "workers_down", out
    assert (out["as_of"], out["not_checked_text"]) == (None, None)
    plan = _section(out, "plan")
    assert all((x["fires_at"], x["now"], x["state"]) == (None, None, "fired") for x in plan), plan
    assert "watching" not in {x["state"] for x in out["lines"]}
    if armed:
        monitor.close()

"""FastAPI application builder. No module-level app, no create_all: the schema comes only from Alembic.

Lifespan pattern referenced from abhayla/algochanakya@bf9faf7:backend/app/main.py (ADR-047, REFERENCE only). Unlike
its global handler (main.py:293-307), no handler here returns str(exc): every error body comes from
`ofo_app.errors` (W-024 round 9 part 6), only from a render() catalogue message.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from ofo.broker import egress as _egress
from ofo.broker import rate_limit as _rate_limit

from ofo_app import (
    catalogue_refresh,
    cross_site,
    errors,
    event_loop,
    execute_replay_switch,
    feed_mode,
    held_switches,
    last_close_store,
    live_market,
    paper_monitor,
    paper_settlement,
    pinned_clock,
    rate_limit_alert,
    real_settlement,
    replay_mode,
    scenario_guard,
    scenario_mode,
    worker_watch,
)
from ofo_app.broker_config import BrokerConfig, load_broker_config
from ofo_app.config import Settings, app_env
from ofo_app.db import close_db, get_db, verify_pool_budget
from ofo_app.routes import (
    adjustment,
    adjustment_check,
    adjustment_history,
    adjustment_opportunities,
    adjustment_plan,
    adjustment_preferences,
    alert_style,
    alerts,
    broker,
    broker_capabilities,
    broker_status,
    builder_state,
    catalogue,
    chain,
    execute,
    execution_return,
    exit_market,
    features,
    health,
    indices,
    leg_edit,
    leg_picker,
    level_watch,
    live,
    monitoring_pause,
    monitoring_status,
    outcome,
    paper,
    plan_watch,
    plan_watch_batch,
    planned_entry,
    playbooks,
    positions,
    ready_made,
    scenario_frame,
    settings,
    strategies,
    strategy_templates,
    system_playbooks,
    tracking,
    zerodha_account,
)

log = logging.getLogger(__name__)

#: The only APP_ENV values that serve /docs, /redoc and /openapi.json (ADR-073).
DOCS_ENVS = frozenset({"development", "test"})


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    event_loop.require_selector_loop()  # W-080 r7: refuses to start on a loop whose connects the egress gate can't see
    if not _egress.installed():  # W-080: create_app installs it; an app built any other way does not start
        raise _egress.EgressRefused("the egress gate is not installed; the API starts only through create_app")
    await verify_pool_budget()  # GC-6: a pool above the role's connection limit refuses to start
    market = None
    if live_market.live_requested():  # W-065: off unless LIVE_MARKET is set
        last_close_store.expect_seed(True)  # Lane N M1: a book waits for its first stored-close read
        market = live_market.LiveMarket()
        live_market.set_current(market)
        try:
            await market.start(app.state.broker.config)
        except Exception as exc:  # the app still serves; live data stays "not connected". Never the message.  # noqa: BLE001
            market.state = live_market.NOT_CONNECTED
            log.error("live market data did not start: %s", type(exc).__name__)
    refresh = catalogue_refresh.start() if catalogue_refresh.refresh_requested() else None  # W-133: off unless asked
    monitor = paper_monitor.start() if market is not None else None  # GC-TP 7a: paper stops, live only
    settlement = paper_settlement.start() if market is not None else None  # GC-TP 5b: expiry settlement, live only
    real_task = real_settlement.start_if(market)  # GC-ICGUIDE g22 (C6): live only
    watch = worker_watch.start_if(market)  # ADR-286: live + bus only; tells the owner when the worker stops
    close_task = last_close_store.start(market)  # Lane N A1: writes the close, seeds the book while closed; live only
    try:
        yield
    finally:
        try:
            await _stop_background([
                ("last_close_store", functools.partial(last_close_store.stop, close_task)),
                ("last_close_seed", _as_step(last_close_store.expect_seed, False)),
                ("worker_watch", functools.partial(worker_watch.stop, watch)),
                ("real_settlement", functools.partial(real_settlement.stop, real_task)),
                # a strategy's settle, a fire or a run in flight is cancelled and rolls back
                ("paper_settlement", functools.partial(paper_settlement.stop, settlement)),
                ("paper_monitor", functools.partial(paper_monitor.stop, monitor)),
                ("catalogue_refresh", functools.partial(catalogue_refresh.stop, refresh)),
                # a login arriving now finds no market (#296)
                *([] if market is None else [("live_market_unset", _as_step(live_market.set_current, None)),
                                             ("live_market", market.close)]),
            ])
        finally:
            await close_db()


def _as_step(call: Callable[[object], None], value: object) -> Callable[[], Awaitable[None]]:
    async def step() -> None:
        call(value)

    return step


async def _stop_background(steps: list[tuple[str, Callable[[], Awaitable[None]]]]) -> None:
    """Attempts every shutdown step whatever an earlier one raised; a failure is logged, never its message."""
    for name, step in steps:
        try:
            await step()
        except (Exception, asyncio.CancelledError) as exc:  # noqa: BLE001 - the next step runs whatever this raised
            log.error("shutdown step %s failed: %s", name, type(exc).__name__)


def _mount_routes(app: FastAPI, config: BrokerConfig) -> None:
    """Every router and door socket, in the one order the app has always mounted them (one include per route)."""
    app.include_router(health.router)
    app.include_router(exit_market.router)  # ADR-330 (60): the Exit dialog's market-closed answer
    app.include_router(outcome.router)
    errors.add_socket_route(app, live.socket_route())  # W-065: the strategy live push, a door socket
    errors.add_socket_route(app, chain.socket_route())  # W-116: the read-only Option Chain push, a door socket
    app.include_router(chain.router)  # W-116: the chain's first paint and socket-down fallback
    app.include_router(adjustment.router)  # W-196: adjustment approaches (REQ-155)
    app.include_router(adjustment_plan.router)  # GC-ADJ2 4: the strategy plan sheet (REQ-161)
    app.include_router(plan_watch.router)  # P10: the live Plan watch lines (ADR-330 (13))
    app.include_router(plan_watch_batch.router)  # Lane H: the whole Positions list's Plan watch in one request
    app.include_router(adjustment_check.router)  # GC-ADJ2 1C: the playbook check (REQ-158 AC-5)
    app.include_router(adjustment_history.router)  # GC-ADJ2 6: history + totals (REQ-163)
    app.include_router(adjustment_opportunities.router)  # GC-ADJ2 5: the opportunities inbox (REQ-162, REQ-112)
    app.include_router(alerts.router)  # ADR-330 (3)(4): Active, answer, History of actionable alerts
    app.include_router(playbooks.router)  # GC-ADJ2 2: playbooks (REQ-158)
    app.include_router(settings.router)  # GC-SET 2: the admin Settings page (REQ-167)
    app.include_router(system_playbooks.router)  # REQ-169: the admin's system playbook versions
    app.include_router(adjustment_preferences.router)  # REQ-168: per-user adjustment preferences
    app.include_router(alert_style.router)  # GC-ALERT1 (REQ-170 Q-AD-2): a strategy's alert-style pin
    app.include_router(monitoring_pause.router)  # GC-IC1 4a (A-38): pause adjustment checks
    app.include_router(monitoring_status.router)  # Lane Y item 1: is each running trade being watched
    app.include_router(level_watch.router)  # GC-IC1 4c (A-37): watch an index level, alert through the gate
    app.include_router(leg_edit.router)  # W-148: one leg edit, answered by the engine
    app.include_router(leg_picker.router)  # W-147: the leg picker's strikes, futures and depth reads (REQ-080)
    errors.add_socket_route(app, indices.socket_route())  # W-114: the read-only index push, a door socket
    app.include_router(strategy_templates.router)  # W-117: the Learn page's reviewed templates (read-only, no DB)
    app.include_router(indices.router)  # W-114: the index view's first paint and socket-down fallback
    broker.mount(app, config)
    app.include_router(broker_capabilities.router)  # W-132: the seven named broker flags (read-only, no DB)
    app.include_router(broker_status.router)  # W-089: Settings -> Broker & Market Data
    app.include_router(zerodha_account.router)  # RD-013: masked Zerodha id + Zerodha's own margin (read only)
    app.include_router(builder_state.router)  # REQ-154, REQ-138: the unsaved strategy and builder settings per user
    app.include_router(strategies.router)  # W-061: Save Draft and activity history
    app.include_router(execute.router)  # W-095: Execute -> gate -> read-only Kite basket, plan stored first
    app.include_router(execution_return.router)  # W-096: return from Kite - read back by tag, close, reconcile
    app.include_router(features.router)  # W-121: which switchable features are on (the order path)
    app.include_router(ready_made.router)  # W-125: ready-made shapes, held (Q211)
    app.include_router(catalogue.router)  # W-068: the leg picker's expiries and contracts (read-only)
    app.include_router(planned_entry.router)  # W-068: planned entry captured only from a live price
    app.include_router(positions.router)  # W-111: Positions read - own lots per strategy, outside lots apart, no money
    app.include_router(tracking.router)  # W-122: paper tracking of a saved strategy + Q253 condition 1
    app.include_router(paper.router)  # GC-TP 1b: the paper order book (net positions, orderbook, typed orders)
    app.include_router(scenario_frame.router)  # IC e2e 2: dev/test scenario frame index (404 when the mode is off)


def _wire_isolation_sessions(app: FastAPI) -> None:
    """#659: the isolation guard's session source, wired onto this app's dependency overrides."""

    async def isolation_sessions() -> object:  # the isolation guard opens what replaces get_db here, and only if needed
        return app.dependency_overrides.get(get_db, get_db)

    app.dependency_overrides[scenario_guard.session_source] = isolation_sessions


def create_app(broker_config: BrokerConfig | None = None) -> FastAPI:
    """Builds the app. The broker routes refuse to start without a valid broker configuration (W-058):
    ``load_broker_config`` raises BrokerConfigError, so the app is never built without its token key.

    The FIRST thing it does is install the runtime egress gate (REQ-073 AC-4, ``ofo.broker.egress``): from here on
    this process connects only to loopback, the database and the Kite doors, and starts no process. Unconditional:
    no environment value or flag skips it, and an audit hook cannot be removed."""
    _egress.install()
    config = broker_config if broker_config is not None else load_broker_config()
    _rate_limit.install_app_key(config.api_key)  # REQ-118 AC-1: a keyless call (instrument file) uses the app's bucket
    rate_limit_alert.install()  # REQ-118 AC-6: the 429 burst alert reaches the Notifier
    # ADR-073: the framework docs page and API description exist only in development and test; in production
    # (and any other APP_ENV) they are not mounted, so they answer 404.
    docs: dict[str, None] = {} if app_env() in DOCS_ENVS else {
        "docs_url": None, "redoc_url": None, "openapi_url": None}
    app = FastAPI(title="OptionsForOptions2 API", version="0.1.0", lifespan=_lifespan, redirect_slashes=False,
                  # #659: every route asks first; it acts only on a mutating request that names a stored strategy
                  dependencies=[Depends(scenario_guard.guard_strategy_isolation)], **docs)
    app.router.route_class = errors.ClosedRoute  # every route added on the app itself goes through the response door
    # issue #401: every state-changing route, present and future, refuses another website's page
    errors.install(app, refused=functools.partial(cross_site.refuses_change, frontend_origin=config.frontend_origin))
    _wire_isolation_sessions(app)
    errors.set_frontend_origin(config.frontend_origin)  # write-once (#159)
    if scenario_mode.scenario_requested():  # first: scenario test data and the real Kite feed never run together
        scenario_mode.require_no_live_market(live_market.live_requested())
    feed_mode.require_valid(app_env() or "", live_market.live_requested())  # REQ-113: an allow-list, before serving
    if live_market.live_requested():  # refused before anything is served when a test would reach the real Kite
        live_market.require_safe(app_env() or "",
                                 os.environ.get("KITE_WS_URL", live_market.REAL_KITE_WS))
        Settings()  # type: ignore[call-arg]  # ADR-078: raises (the factory fails) on a test/unnamed database; the lifespan catch never sees it
    held_switches.require_valid_configuration()  # W-125: a held feature on without a reference refuses to start
    live.set_replay_feed(None)
    scenario = None
    if scenario_mode.scenario_requested():  # GC-ADJ1 1b dev/test only; refused elsewhere, before anything is served
        scenario_mode.require_dev_or_test(app_env())
        scenario = scenario_mode.current()  # also refuses a malformed or unknown scenario id
    if pinned_clock.pin_requested():  # #237 test-only; refused outside APP_ENV=test, before anything is served
        pinned_clock.require_test_env(app_env() or "")
        pinned_clock.pinned_today()  # also refuses a value that is not a plain date
    if replay_mode.replay_requested():  # W-064 test-only; refused outside APP_ENV=test, before anything is served
        replay_mode.require_test_env(app_env() or "")
        ctx = replay_mode.build_replay_context()
        app.dependency_overrides[outcome.get_market_context] = lambda: ctx
        feeds = replay_mode.ReplayFeeds(ctx)  # W-065: one replay feed per socket connection (reconnects get prices)
        live.set_replay_feed(feeds)
        app.dependency_overrides[outcome.get_streaming] = lambda: feeds.streaming  # REST not live after a socket drop
    if execute_replay_switch.replay_requested():  # W-101 test-only; refused outside APP_ENV=test, first
        execute_replay_switch.require_test_env(app_env() or "")
        from ofo_app import execute_replay  # noqa: PLC0415 - only here: production never reads test fixtures
        # Execute + return answer from the recorded 2026-10-16 replies, no live session
        app.dependency_overrides.update(execute_replay.overrides())
    _mount_routes(app, config)
    if scenario is not None:
        unclassified = scenario_mode.unclassified_mutating_routes(app.routes)
        if unclassified:  # fail closed: a new mutating route must be classified before scenario mode serves it
            raise scenario_mode.ScenarioRefused(f"unclassified mutating routes in scenario mode: {unclassified}")
        misguarded = scenario_mode.misguarded_order_routes(app.routes)
        if misguarded:  # fail closed: an order route whose guard is not wired never serves in scenario mode
            raise scenario_mode.ScenarioRefused(f"order routes without their scenario guard: {misguarded}")
        app.dependency_overrides.update(scenario_mode.overrides(scenario))  # every seam a scenario serves
    return app

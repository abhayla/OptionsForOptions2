"""W-125 (REQ-079 AC-2..AC-9; ADR-150 (2), ADR-157, ADR-015): load a catalogue template or a straddle / strangle
quick pick at strikes placed by a fixed rule. HELD for the Q211 legal answer (``held_switches.PLATFORM_STRIKES``).

``POST /api/strategies/load-template`` and ``POST /api/strategies/quick-pick``: the server reads the live spot and the
stored catalogue, places strikes with ``ofo.strategy.placement`` and answers legs the builder can edit. Nothing is saved
and no order is touched. With the switch off both routes refuse with the held reason BEFORE any market or database read
(a router-level dependency, like ``order_path_switch``). A refusal never echoes a request value.
"""
from __future__ import annotations

import asyncio
import datetime
import itertools
import time
from collections.abc import Mapping
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from ofo.adjustment import preferences as prefs
from ofo.engine.legs import Action
from ofo.errors import render
from ofo.errors.explanations import render_explanation
from ofo.money import PAISE
from ofo.rules.inputs import DataHealth
from ofo.scenario.levels import ExpectedMove
from ofo.settings import value_of
from ofo.settings.calc import quick_pick_distances
from ofo.strategy.condor_placement import CondorMethod, CondorPlacement, delta_reached, place_condor
from ofo.strategy.loader import load_templates
from ofo.strategy.model import Template
from ofo.strategy.placement import (
    Market,
    PlacedLeg,
    PlacementRefused,
    QuickPick,
    Refusal,
    expiry_slots,
    place_quick_pick,
    place_template,
)
from ofo.timeutil import IST
from pydantic import ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from ofo_app import held_switches, scenario_mode, user_preferences_store
from ofo_app.adjustment_readers import CondorGreeks, condor_greeks_now
from ofo_app.api_models import ApiModel, CatalogueText, Identifier, InstrumentId, Money
from ofo_app.chain_push import ChainCatalogue, ChainReader, index_id_of, live_spot
from ofo_app.db import get_db, release_connection
from ofo_app.errors import ClosedRoute, Failure
from ofo_app.live_push import LiveFeed
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.chain import get_chain_reader
from ofo_app.catalogue_picker import PickableContract
from ofo_app.routes.leg_picker import FuturesReader, WindowLease, get_feed, get_futures_reader
from ofo_app.routes.outcome import MarketContext, get_calc_settings, get_market_context
from ofo_app.routes.strategies import StrategyRefused
from ofo_app.underlying import Underlying

LOAD_PATH = "/api/strategies/load-template"
QUICK_PICK_PATH = "/api/strategies/quick-pick"
HELD_TEMPLATE = "ready_made_held"
#: placement refusal -> the catalogue message that says it (REQ-049 reason for the spot, AC-6 for the expiry)
_MESSAGE = {
    Refusal.SPOT_MISSING: "ready_made_spot_unavailable", Refusal.SPOT_STALE: "ready_made_spot_unavailable",
    Refusal.EXPIRY_MISSING: "ready_made_expiry_missing", Refusal.STRIKE_NOT_LISTED: "ready_made_strike_not_listed",
    Refusal.DISTANCE_NOT_OFFERED: "ready_made_distance_invalid",
    Refusal.FUTURE_NOT_LISTED: "ready_made_future_not_listed",
    Refusal.SOLD_NOT_OTM: "ready_made_sold_not_otm", Refusal.SD_UNAVAILABLE: "ready_made_sd_unavailable",
}
#: ``adjustments.condor_method`` (a choice stored as a number, registry.json) -> the placement method
_CONDOR_METHOD = {1: CondorMethod.DELTA, 2: CondorMethod.SD, 3: CondorMethod.POINTS}
_UNUSABLE_SPOT = (DataHealth.UNHEALTHY, DataHealth.UNAVAILABLE)
#: The routes' own hold on the index (finding live-read-without-own-subscription): a WindowLease like the picker's,
#: one per viewer and underlying, ended LEASE_SECONDS (30 s) after the last read. The same ONE shared fan-out: no second
#: vendor connection. Known bypass: with no live feed (None) nothing is held and the old context read answers.
INDEX_LEASE = WindowLease()
SPOT_WAIT_SECONDS = 3.0  # the most a request waits for the first index frame before refusing SPOT_MISSING
SPOT_POLL_SECONDS = 0.1
#: ADR-262: the most strikes either side of the index read to reach the chosen delta, when the near-the-money window
#: does not (a bound on what one request holds)
DELTA_STRIKES_EACH_SIDE = 60


def _now() -> float:
    return time.monotonic()


def require_platform_strikes() -> None:
    """The held refusal (409, catalogue message ``ready_made_held``) while off; runs before the handler."""
    if not held_switches.held_on(held_switches.PLATFORM_STRIKES):
        raise StrategyRefused(HELD_TEMPLATE, Failure.CONFLICT)


router = APIRouter(route_class=ClosedRoute, dependencies=[Depends(require_platform_strikes)])


class PlacedLegOut(ApiModel):
    action: Literal["BUY", "SELL"]
    instrument: Literal["CE", "PE", "FUT"]
    strike: Money | None  # None for a future
    expiry: datetime.date
    instrument_id: InstrumentId
    symbol: Identifier
    label: CatalogueText  # "Strikes placed by a fixed rule — change them" until the user edits the strike (AC-4)


class ReadyMadeOut(ApiModel):
    underlying: Underlying
    legs: list[PlacedLegOut]
    note: CatalogueText | None = None  # ADR-262: set when the placement used another method than the user's


class LoadTemplateIn(ApiModel):
    model_config = ConfigDict(extra="forbid")
    underlying: Underlying
    template_id: Identifier
    expiry: datetime.date


class QuickPickIn(ApiModel):
    model_config = ConfigDict(extra="forbid")
    underlying: Underlying
    kind: Literal["straddle", "strangle"]
    distance: int  # index points; a straddle sends 0 (ignored); a strangle's must be one of the offered distances
    side: Literal["BUY", "SELL"]
    expiry: datetime.date


def _spot(ctx: MarketContext | None, underlying: str) -> tuple[Decimal | None, bool]:
    """(the live index value or None, whether its feed health is usable now). No context -> (None, False)."""
    value = live_spot(ctx, underlying)
    if value is None or ctx is None:
        return None, False
    quote = ctx.provider.underlying_quote(underlying)
    return value, quote is not None and quote.health not in _UNUSABLE_SPOT


async def _hold_and_read(feed: LiveFeed | None, ctx: MarketContext | None, underlying: str,
                         viewer: str) -> tuple[Decimal | None, bool]:
    """Take the request's own short lease on the index, then read the spot, waiting at most ``SPOT_WAIT_SECONDS``
    (polling every ``SPOT_POLL_SECONDS``, never a busy loop) for the first frame. Answer states: usable -> placed; present but
    stale -> returned at once (SPOT_STALE); absent after the wait -> (None, False) (SPOT_MISSING); the provider refuses
    the index (unknown instrument / error) -> the lease holds nothing, no wait."""
    if feed is not None and ctx is not None:
        index_id = index_id_of(ctx, underlying)
        if index_id is not None:
            INDEX_LEASE.hold(feed, (viewer, underlying, "ready-made"), [index_id])
            if not INDEX_LEASE.ids_of((viewer, underlying, "ready-made")):
                return _spot(ctx, underlying)
    deadline = _now() + (SPOT_WAIT_SECONDS if feed is not None else 0.0)
    while True:
        spot, fresh = _spot(ctx, underlying)
        if spot is not None or _now() >= deadline:
            return spot, fresh
        await asyncio.sleep(SPOT_POLL_SECONDS)


def _gap(strikes: set[Decimal]) -> Decimal:
    ordered = sorted(strikes)
    gaps = [b - a for a, b in itertools.pairwise(ordered)]
    if not gaps:
        raise PlacementRefused(Refusal.STRIKE_NOT_LISTED)
    return min(gaps)


def _strikes(catalogue: ChainCatalogue) -> set[Decimal]:
    return {c.strike for c in catalogue.contracts if c.strike is not None}


def _future_for(futures: tuple[PickableContract, ...], on_or_after: datetime.date) -> PickableContract:
    """RD-090 / the reference's "B1 FUT" (preset-matrix.md rows BUY_FUTURE / SELL_FUTURE; the study does not say which
    month): ASSUMPTION, the nearest listed future expiring on or after the leg's expiry. None listed -> refused."""
    later = [c for c in futures if c.instrument_type == "FUT" and c.expiry >= on_or_after]
    if not later:
        raise PlacementRefused(Refusal.FUTURE_NOT_LISTED)
    return min(later, key=lambda c: (c.expiry, c.contract_id))


def _out(underlying: str, placed: tuple[PlacedLeg, ...], catalogues: dict[datetime.date, ChainCatalogue],
         futures: tuple[PickableContract, ...] = (), note: CatalogueText | None = None) -> ReadyMadeOut:
    label = render_explanation("ready_made_fixed_rule_label")
    legs = []
    for leg in placed:
        if leg.instrument.value == "FUT":
            fut = _future_for(futures, leg.expiry)
            legs.append(PlacedLegOut(action=leg.action.value, instrument="FUT", strike=None,  # type: ignore[arg-type]
                                     expiry=fut.expiry, instrument_id=fut.instrument_id, symbol=fut.symbol,
                                     label=label))
            continue
        match = [c for c in catalogues[leg.expiry].contracts
                 if c.instrument_type == leg.instrument.value and c.strike == leg.strike]
        if leg.strike is None or len(match) != 1:  # a contract the stored list does not hold exactly once
            raise PlacementRefused(Refusal.STRIKE_NOT_LISTED)
        legs.append(PlacedLegOut(action=leg.action.value, instrument=leg.instrument.value,  # type: ignore[arg-type]
                                 strike=leg.strike.quantize(PAISE), expiry=leg.expiry,
                                 instrument_id=match[0].instrument_id,
                                 symbol=match[0].symbol, label=label))
    return ReadyMadeOut(underlying=underlying, legs=legs, note=note)  # type: ignore[arg-type]


def _refused(underlying: str, refusal: PlacementRefused) -> StrategyRefused:
    template = _MESSAGE[refusal.reason]
    slots = {} if template == HELD_TEMPLATE else {"underlying": underlying}
    return StrategyRefused(template, message=render(template, **slots))


async def _condor(template: Template, expiry: datetime.date, market: Market, strikes: set[Decimal], underlying: str,  # noqa: PLR0913
                  mine: Mapping[str, Decimal], ctx: MarketContext | None,
                  feed: LiveFeed | None) -> tuple[CondorPlacement, bool]:
    """ADR-262: the condor at the user's method, value and wing width, and whether any greeks were read. The chain is
    read only for delta and SD."""
    method = _CONDOR_METHOD[int(value_of(mine, prefs.CONDOR_METHOD))]
    points = value_of(mine, prefs.CONDOR_POINTS)
    value = {CondorMethod.DELTA: prefs.CONDOR_DELTA_TARGET, CondorMethod.SD: prefs.CONDOR_SD_MULTIPLE,
             CondorMethod.POINTS: prefs.CONDOR_POINTS}[method]
    greeks = CondorGreeks()
    if method is not CondorMethod.POINTS:
        greeks = await condor_greeks_now(ctx, underlying, expiry, market.spot, feed, scenario_mode.current())
    if (method is CondorMethod.DELTA and ctx is not None and market.spot is not None
            and not delta_reached(value_of(mine, value), market.spot, strikes, greeks.call_deltas, greeks.put_deltas)):
        each = max(DELTA_STRIKES_EACH_SIDE, ctx.chain_strikes_each_side)
        greeks = await condor_greeks_now(ctx, underlying, expiry, market.spot, feed, scenario_mode.current(), each)
    sd_points = None
    if method is CondorMethod.SD and ctx is not None and market.spot is not None and greeks.atm_iv is not None:
        days = max((expiry - ctx.clock().astimezone(IST).date()).days, 1)  # as outcome's _expected_move counts
        try:
            sd_points = ExpectedMove(greeks.atm_iv, days).exact_points(market.spot)
        except ValueError:
            sd_points = None  # the engine refuses the IV: SD_UNAVAILABLE, never a guessed width
    wing = prefs.CONDOR_WING_NIFTY if underlying == "NIFTY" else prefs.CONDOR_WING_SENSEX
    placed = place_condor(template, expiry, market, strikes, method=method, value=value_of(mine, value),
                          wing_width=value_of(mine, wing), fallback_points=points, call_deltas=greeks.call_deltas,
                          put_deltas=greeks.put_deltas, sd_points=sd_points)
    return placed, bool(greeks.call_deltas or greeks.put_deltas)


@router.post(LOAD_PATH, response_model=ReadyMadeOut)
async def load_template(
        body: LoadTemplateIn,
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        reader: Annotated[ChainReader, Depends(get_chain_reader)],
        feed: Annotated[LiveFeed | None, Depends(get_feed)],
        viewer: Annotated[str, Depends(current_user_ref)],
        futures_reader: Annotated[FuturesReader, Depends(get_futures_reader)],
        db: Annotated[AsyncSession, Depends(get_db)],
) -> ReadyMadeOut:
    template = next((t for t in load_templates() if t.id == body.template_id), None)
    if template is None:
        raise StrategyRefused("user_input_request_invalid")
    mine: Mapping[str, Decimal] = {}
    if template.strikes_by_preference:  # ADR-262; read before any market wait, and the connection given back (D-36)
        mine = await user_preferences_store.values_for(db, viewer)
        await release_connection(db)
    try:
        spot, fresh = await _hold_and_read(feed, ctx, body.underlying, viewer)
        near = await reader(body.underlying, body.expiry)
        if near.unreadable or body.expiry not in near.expiries:
            raise PlacementRefused(Refusal.EXPIRY_MISSING)
        if template.strikes_by_preference:
            condor, priced = await _condor(template, body.expiry, Market(spot, fresh, _gap(_strikes(near))),
                                           _strikes(near), body.underlying, mine, ctx, feed)
            note = None
            if condor.fell_back:
                why = "ready_made_condor_delta_unreached" if priced else "ready_made_condor_points_fallback"
                note = render_explanation(why,
                                          points=value_of(mine, prefs.CONDOR_POINTS))
            return _out(body.underlying, condor.legs, {body.expiry: near}, note=note)
        slots = expiry_slots(body.expiry, near.expiries)
        catalogues = {body.expiry: near}
        for day in {d for d in slots.values() if d is not None and d != body.expiry}:
            catalogues[day] = await reader(body.underlying, day)
        placed = place_template(template, slots, Market(spot, fresh, _gap(_strikes(near))),
                                {d: _strikes(c) for d, c in catalogues.items()})
        futures: tuple[PickableContract, ...] = ()
        if any(leg.instrument.value == "FUT" for leg in placed):  # read only when a futures leg needs it
            listed = await futures_reader(body.underlying)
            if listed.unreadable:
                raise PlacementRefused(Refusal.FUTURE_NOT_LISTED)  # fail closed: never a guessed future
            futures = listed.futures
        return _out(body.underlying, placed, catalogues, futures)
    except PlacementRefused as refusal:
        raise _refused(body.underlying, refusal) from None


@router.post(QUICK_PICK_PATH, response_model=ReadyMadeOut)
async def quick_pick(  # noqa: PLR0913 - FastAPI dependencies, one per input
        body: QuickPickIn,
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        reader: Annotated[ChainReader, Depends(get_chain_reader)],
        feed: Annotated[LiveFeed | None, Depends(get_feed)],
        viewer: Annotated[str, Depends(current_user_ref)],
        calc_settings: Annotated[Mapping[str, Decimal], Depends(get_calc_settings)],
) -> ReadyMadeOut:
    try:
        spot, fresh = await _hold_and_read(feed, ctx, body.underlying, viewer)
        catalogue = await reader(body.underlying, body.expiry)
        if catalogue.unreadable or body.expiry not in catalogue.expiries:
            raise PlacementRefused(Refusal.EXPIRY_MISSING)
        strikes = _strikes(catalogue)
        pick = QuickPick(body.kind, body.underlying, body.distance, Action(body.side), body.expiry)
        placed = place_quick_pick(pick, Market(spot, fresh, _gap(strikes)), strikes,
                                  quick_pick_distances(calc_settings))
        return _out(body.underlying, placed, {body.expiry: catalogue})
    except PlacementRefused as refusal:
        raise _refused(body.underlying, refusal) from None

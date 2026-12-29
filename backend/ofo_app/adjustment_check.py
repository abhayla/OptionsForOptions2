"""The playbook check of one tracked strategy (GC-ADJ2 step 1C; REQ-158 AC-5, REQ-159 AC-2, REQ-160 AC-3, REQ-161 AC-4,
REQ-045 AC-1/AC-2/AC-7, F-71). Builds :class:`StrategyState` from the readers the adjustment-approaches route already
uses (never a second reader of the same source), resolves the playbook and runs ``playbook_eval.evaluate``.

Inputs and where each one's "not available" comes from (stated -> the value; absent / failed / not found / empty /
ambiguous -> None, so the evaluator answers NotChecked with its catalogue reason code):
- spot: ``resolve_spot``'s value (feed, REST quote, last close); not available -> None (``withheld_no_spot``).
- shorts' delta: ``MarketInputs.leg_greeks`` (the chain's engine Greeks); a symbol absent -> None
  (``missing_short_delta``). Shorts' LTP: the chain row's ``ltp``; unpriced -> None (``missing_short_price``).
- pnl: booked P&L plus the open legs marked at LTP (``adjust_money.closed_booked``, the engine's closing figure);
  booked unreadable or any open leg unpriced -> None (``missing_pnl``).
- max profit / max loss: the Before's gross whole-trade figures from ``routes.adjustment.price_after`` (the one
  engine, as the approaches route computes them); booked unreadable or several expiries -> None.
- expiry P&L at spot (T-02): the open legs' ``Strategy.expiry_pnl_at(spot)`` plus booked; no spot / booked -> None.
- premium_left: ``adjust_money.premium_left`` over the open option legs at LTP; any leg unpriced -> None.
- adjustment_cost (T-19, ADR-221): the cost of the CHEAPEST approach the playbook offers
  (``compare.offered_approaches``: ``approaches.applicable`` without "No change"), each built and priced by the
  approaches route's own path (``routes.adjustment.priced_approach``) and costed by ``compare.approach_cost``, the
  Compare's "This adjustment" cell (charges + half the bid-ask spread of each traded contract). Ties keep playbook
  order. Nothing offered / nothing priceable / no spot -> None with ``compare.NO_APPROACH_*`` as the reason code.
- margin: Zerodha's stated figure for the current legs through the approaches route's margin seam; only a CHECKED
  figure (``margin_block`` state ``stated``) counts; every other state -> None (``missing_margin``).
- days_left / hhmm: the answer clock (``MarketInputs.now``) in IST against the nearest SOLD leg's expiry
  (``approaches.stage_expiry``, ADR-360: a bought leg never gives the stage).
- expiry_kind: that expiry's (``kind_of_expiry``); prev_close: the last-close reading when STATED; day_open (T-13,
  GC-IC1
  5b): ``MarketInputs.day_open`` (``ofo.marketdata.day_open.index_day_open`` over the feed's own day values of the
  index, read with the index quote on both paths) when STATED (dated today IST); previous session / undated / no
  open / not held / feed not healthy / packet without day fields / not read -> None (``missing_day_open``).
  adjustments_used: ``Tracked.adjustments_used`` (not recorded -> None).
- prices_fresh (T-21): the market context's provider health: available -> True, stale -> False, anything else or no
  context -> None (``withheld_fresh_unknown``).

Playbook (ADR-330 (11)): the strategy's own plan only; no plan -> source "none" (nothing watched); type None (Custom
or an unmapped template) -> no playbook, no results, and the tracking route keeps the platform 0.5% detection.

F-71 entry state: in scenario mode the scenario's ``position.entry`` (its clock, spot and ATM IV; the shorts' strikes;
every other entry input None). Otherwise, when the strategy's rule memory is empty (tracking just started), the first
check's own state is the entry state. The returned memory is written with ``playbook_store.put_rule_state``.
"""
from __future__ import annotations

import dataclasses
import datetime
import logging
from collections.abc import Collection, Mapping
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from types import SimpleNamespace
from typing import Any, Final

from ofo.adjustment import alert_lines, leg_rules, level_watch
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import (
    BASIS_CODES,
    AlertLines,
    Config,
    EntryFacts,
    ExitInputs,
    ExpiryMode,
    Position,
    RollBasis,
    expiry_day_of,
    is_expiry_day,
    judged_expiry,
    kind_of_expiry,
    side_variants,
    split_variant,
    stage_expiry,
    strictest,
)
from ofo.adjustment.compare import Cheapest, Column, MarginRead, cheapest_approach
from ofo.adjustment.offered import offered_now
from ofo.adjustment.preferences import MISSED_TIME_EXIT, TWO_EXPIRY_DAY_BASIS
from ofo.adjustment.strategy_type import strike_gap_of, type_of
from ofo.checks.time_of_day import ON_EXPIRY, day_of, time_exit_parts
from ofo.engine import adjust_money
from ofo.engine.extremes import ContractTerms
from ofo.engine.extremes_charges import NOT_PRICED, RATES_UNAVAILABLE, book_after_charges, open_exit_charges
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.metrics import UNLIMITED
from ofo.engine.model import INTRINSIC_TICK, delta_at_intrinsic
from ofo.engine.position import round_greek
from ofo.errors.explanations import (
    DAY_RULE_GENERIC_TEXT,
    LEVEL_WATCH_LABEL_TEXT,
    PLAYBOOK_DAY_RULE_ACTION_TEXT,
    PLAYBOOK_DAY_RULE_KIND_TEXT,
    QUIET_RULE_EXCLUDED,
    QUIET_RULE_TEXT,
    STOP_LABEL_TEXT,
    render_explanation,
)
from ofo.marketdata.day_open import STATED
from ofo.marketdata.forward import mid_price
from ofo.marketdata.spot_source import SourceState, SpotAnswer
from ofo.settings import layers
from ofo.timeutil import IST

from ofo_app import playbook_store
from ofo_app.routes.adjustment import (
    MarketInputs,
    Tracked,
    as_of_market,
    liquidity_inputs,
    price_after,
    priced_approach,
)

log = logging.getLogger(__name__)

#: a clock trigger's unit in the playbook body (T-10b): its value and threshold are HH:MM
CLOCK_UNIT: Final = "time"
#: a day rule's unit (GC-IC1 1a): its value is the nearest short's distance from spot in %
DAY_RULE_UNIT: Final = "%"
_HEALTH_FRESH: Final = "available"
_HEALTH_STALE: Final = "stale"
#: the value of ``adjustments.two_expiry_day_basis`` that judges the whole trade from its first expiry
_FROM_FIRST_EXPIRY: Final = 2


@dataclasses.dataclass(frozen=True)
class Resolved:
    source: str  # plan / active / system / none
    body: Mapping | None
    playbook_id: int | None
    status: str | None  # a system playbook's status only; None for the user's own (REQ-158 AC-2)
    is_system: bool
    #: ADR-250: a strategy PLAN accepted before the iron condor system version 2 (migration 0040) was saved; it keeps
    #: its own stops (per-stage T-06 / T-16) and gains no 2x-credit line. Read in ``resolve`` from the plan's
    #: ``accepted_at`` (kept on every re-save) against ``playbook_store.adr247_saved_at``; False for every other source
    saved_before_adr247: bool = dataclasses.field(kw_only=True)  # REQUIRED, no default (contract step 3 r3)

    @property
    def draft(self) -> bool:
        """Draft is a property of SYSTEM playbooks only: an own copy's status column defaults to 'draft'."""
        return self.is_system and self.status == "draft"

    @property
    def strategy_layer(self) -> layers.Layer:
        """ADR-245: the strategy layer of the three-layer settings is the strategy's PLAN copy only (REQ-161); a
        strategy following the user's active or the system playbook has none (``layers.strategy_layer``)."""
        return layers.strategy_layer(self.body) if self.source == "plan" else None


@dataclasses.dataclass(frozen=True)
class CheckAnswer:
    strategy_type: str | None
    playbook: Resolved
    evaluation: pe.Evaluation | None


def _engine_legs(position: Position) -> tuple[Leg, ...]:
    return tuple(Leg(Action(x.side), Instrument(x.type), x.strike, x.expiry, x.units, x.entry,
                     exact_entry=True) for x in position.legs)


def reference_spot(position: Position, spot: Decimal | None, gap: Decimal | None) -> Decimal | None:
    """The level the shape is read against: the spot answer, else the middle of the strikes on the strike grid (the
    leg editor's rule, ``routes.leg_edit._reference_spot``); None without a gap."""
    if spot is not None:
        return spot
    if gap is None:
        return None
    strikes = [x.strike for x in position.legs]
    return (((min(strikes) + max(strikes)) / 2) / gap).quantize(Decimal(1)) * gap


def listed_of(ctx: Any) -> list | None:
    """The instrument listing the strike gap (and so the strategy type) is read from: the market context's, None
    without one. Every route that resolves a playbook through ``strategy_type`` takes it from here (#633)."""
    return None if ctx is None else ctx.provider.instrument_master()


def strategy_type(position: Position, spot: Decimal | None, listed: list | None) -> str | None:
    gap = None if listed is None else strike_gap_of(listed, position.underlying, {x.expiry for x in position.legs})
    ref = reference_spot(position, spot, gap)
    legs, lots = _engine_legs(position), [x.lots for x in position.legs]  # lots: read across two expiries only
    found = type_of(legs, ref, gap, counts=lots)
    if found is None and spot is None and ref is not None and gap is not None:
        for nearby in (ref - gap, ref + gap):  # no spot: the middle of the strikes is only a guess (as the leg editor)
            if (found := type_of(legs, nearby, gap, counts=lots)) is not None:
                break
    return found


def entry_type(tracked: Tracked, listed: list | None) -> str | None:
    """D-04 (ADR-318 (4)): the playbook type of a strategy with no plan = the shape it had AT ENTRY (the first batch of
    paper orders, ``Tracked.entry_position``), so an adjustment that changes the shape keeps its rules and maximum.
    No entry shape readable (a real book, no order time), or one that cannot be classified (its contracts are no longer
    listed, so no strike gap) -> the current shape. The one door every playbook lookup by shape goes through. It takes
    NO spot (the server limit reads the shape against the middle of its strikes): a caller cannot classify against
    another reference than the limit."""
    # the entry is the first basket of orders (ADR-255): a trade built in two separate confirms is typed by its
    # first only
    entry = tracked.entry_position
    return (entry and strategy_type(entry, None, listed)) or strategy_type(tracked.position, None, listed)


async def plan_saved_before_adr247(conn: Any, plan: Any) -> bool:
    """ADR-250: a plan accepted before the iron condor system version 2 (migration 0040) was saved (the plan's
    ``accepted_at`` survives every re-save). Version 2 absent -> True: keep its own stops."""
    cutoff = await playbook_store.adr247_saved_at(conn)
    return cutoff is None or plan.accepted_at < cutoff


def with_plan_target(body: Mapping) -> Mapping:
    """ADR-252 for T-07: the plan sheet's Target (guard ``profit_target_pct_of_max_profit``) is the T-07 value the check
    reads. Per expiry kind, a usable Target (an equal one included) sets the early and middle stages to
    it and the last stage to min(Target, its value) (never looser); an absent or unusable (not a number,
    <= 0, > 100) Target changes no value. Read at check time, so earlier plans count too. A copy. ANY usable Target
    (an equal one included) also switches T-07 ON for this trade (as the plan's Stop does T-06); an unusable one keeps
    on/off. An EMPTY Target (guard "", ADR-305: the box saved empty) switches T-07 OFF for this trade."""
    guards, trig = body.get("guards"), (body.get("triggers") or {}).get("T-07")
    raw = guards.get("profit_target_pct_of_max_profit") if isinstance(guards, Mapping) else None
    if raw == "" and isinstance(trig, Mapping):
        return {**body, "triggers": {**body["triggers"], "T-07": {**trig, "on": False}}}
    try:
        target = Decimal(raw)
        if not isinstance(raw, str) or not 0 < target <= 100 or not isinstance(trig, Mapping):  # noqa: PLR2004
            return body
        out = {**body, "triggers": {**body["triggers"], "T-07": {**trig, "on": True}}}
        for kind in ("weekly", "monthly"):
            values = list(trig.get(kind) or ())
            filled = [n for n, x in enumerate(values) if x not in (None, "")]
            if not filled:
                continue
            for n in filled:
                values[n] = format(min(target, Decimal(values[n])) if n == filled[-1] else target, "f")
            out["triggers"]["T-07"][kind] = values
    except (ArithmeticError, TypeError, ValueError):  # not a number: the playbook's own value stands
        return body
    return out


async def resolve(conn: Any, user_ref: str, strategy_id: int, stype: str | None) -> Resolved:
    plan = await playbook_store.plan_for(conn, user_ref, strategy_id)
    if plan is not None:
        return Resolved("plan", with_plan_target(plan.body), plan.playbook_id, None, False,
                        saved_before_adr247=await plan_saved_before_adr247(conn, plan))
    # ADR-330 (11): a playbook is only a source to copy from when a plan is made; no plan -> nothing is watched.
    # (A plan row with an unreadable body raised in ``plan_for`` above: refused, never "none".)
    return Resolved("none", None, None, None, False, saved_before_adr247=False)


def max_profit_of(tracked: Any, market: Any, rates: Any) -> Decimal | None:
    """ADR-330 (5): the whole-trade max profit before charges (the Before's gross figure, as the live check reads it),
    the base a rupee target is shown against. Unlimited, not priced or unreadable -> None, never a guess."""
    return max_profit_base(tracked, market, rates)[0]


def max_profit_base(tracked: Any, market: Any, rates: Any) -> tuple[Decimal | None, bool]:
    """``max_profit_of`` and whether that figure is only the value with the index at 0 (#692)."""
    before = price_after(tracked.position.legs, tracked.position, tracked.booked, tracked.paid_charges, (), rates,
                         market, tracked.paid_exact)
    gross = None if before.after is None else before.after.gross
    value = None if gross is None else gross.max_profit
    if not (isinstance(value, Decimal) and value.is_finite()):
        return None, False
    return value, gross.max_profit_at_zero


def _limit_value(v: Any) -> Decimal | str:
    return pe.UNLIMITED if v is UNLIMITED else v


def _tighten(body: Mapping, today: datetime.date, expiry: datetime.date, hhmm: str) -> Decimal | None:
    """The due "Tighten every trigger by X%" day rule (``when: expiry``) on expiry day from its time on."""
    for rule in body.get("day_rules", []):
        if rule.get("on") and pe.day_rule_acts(rule) and rule.get("action") == pe.DAY_ACTION_TIGHTEN \
                and rule.get("when") == "expiry" and rule.get("percent") and is_expiry_day(today, expiry) \
                and hhmm >= rule.get("at", "99:99"):
            return Decimal(rule["percent"])
    return None


def _trade_tighten(body: Mapping | None, position: Position, today: datetime.date, hhmm: str,
                   mode: ExpiryMode = ExpiryMode.EACH_LEG) -> Decimal | None:
    """ADR-360: the tighten rule is due when a sold leg expires today (no sold leg: the nearest leg)."""
    if body is None:
        return None
    day = expiry_day_of(today, min(x.expiry for x in position.legs),
                        [x.expiry for x in position.legs if x.side == Action.SELL.value], mode)
    return _tighten(body, today, day, hhmm)


def expiry_mode_of(user_values: Mapping[str, Decimal] | None) -> ExpiryMode:
    """ADR-358 C5 (ADR-360): the user's "Expiry-day limits on a trade with two expiries", the ONE reading of it for the
    watcher, the screens and the suggestions: 2 = the whole trade from the first expiry; 1, or no user read path, =
    each sold leg by its own expiry day."""
    chosen = None if user_values is None else user_values.get(TWO_EXPIRY_DAY_BASIS)
    return ExpiryMode.FIRST_EXPIRY if chosen == _FROM_FIRST_EXPIRY else ExpiryMode.EACH_LEG


def prices_fresh(ctx: Any) -> bool | None:
    if ctx is None:
        return None
    health = getattr(ctx.provider.status().health, "value", None)
    return True if health == _HEALTH_FRESH else False if health == _HEALTH_STALE else None


#: ADR-268 (1): an option price within one tick of its intrinsic value has no time value left (NSE/BSE option tick)


def _abs_delta(market: MarketInputs, leg: Any, ltp: Decimal | None, spot: Decimal | None) -> Decimal | None:
    """The leg's absolute delta for the rule checks. Answer states: engine delta stated -> |delta|; no delta but the
    price is within one tick of intrinsic (ADR-268 (1)) -> 1 in the money, 0 out of the money; no delta and no
    price or no spot, or a price with time value left -> None ("delta not available")."""
    g = market.leg_greeks.get(leg.tradingsymbol)
    if g is not None and g.delta is not None:
        return round_greek(abs(g.delta))  # one option, not a sum: the 4 dp delta the chain shows (T-03's boundary)
    if ltp is None or spot is None or leg.type not in ("CE", "PE"):
        return None
    return delta_at_intrinsic(Instrument(leg.type), leg.strike, spot, ltp, INTRINSIC_TICK)


def _short_leg(market: MarketInputs, leg: Any, ltp: Decimal | None, spot: Decimal | None,
               expiry_kind: str | None = None) -> pe.ShortLeg:
    """The check's view of one sold leg; ``delta_taken`` marks a delta that came from the intrinsic price."""
    delta = _abs_delta(market, leg, ltp, spot)
    g = market.leg_greeks.get(leg.tradingsymbol)
    return pe.ShortLeg(leg.strike, delta, ltp, leg.type, leg.expiry,
                       delta_taken=delta is not None and (g is None or g.delta is None), expiry_kind=expiry_kind)


class PlaybookGuards(dict):
    """A playbook's guards (a plain mapping for every existing reader) that also carry the body they came from, so the
    approaches route reads T-09 for A-27 (ADR-238 (4)) from the SAME playbook read, never a second one."""

    def __init__(self, guards: Mapping, body: Mapping) -> None:
        super().__init__(guards)
        self.body = body


def guards_of_body(body: Mapping | None) -> dict[str, Any] | None:
    """The ``guards`` of a resolved playbook body (ADR-230 (1)); None when there is no body. The route's reader
    (``adjustment_readers.read_guards``) and T-19 both read guards through this."""
    return None if body is None else PlaybookGuards(body.get("guards", {}), body)


def exit_inputs_of(guards: Mapping | None, position: Position, now: datetime.datetime,  # noqa: PLR0913
                   mode: ExpiryMode = ExpiryMode.EACH_LEG,
                   kinds: Mapping[datetime.date, str] | None = None, *, missed_quiet: bool = False) -> ExitInputs:
    """A-27's and A-35's playbook inputs at this check (ADR-238 (4), (5)): the clock in IST against each
    sold leg's own expiry (ADR-360), the due tighten rule as the playbook check applies it, then
    ``playbook_eval.exit_inputs`` (the expiry-day rule's own T-09 reader). Guards with no body (no playbook,
    a test seam) -> no T-09."""
    body = getattr(guards, "body", None)
    ist = now.astimezone(IST)
    hhmm = ist.strftime("%H:%M")
    if not position.legs:
        return ExitInputs(None, None, hhmm, expiry_mode=mode)
    expiry = stage_expiry(position.legs, mode)
    kind = kind_of_expiry(kinds, position, expiry, position.expiry_kind)
    tighten = _trade_tighten(body if isinstance(body, Mapping) else None, position, ist.date(), hhmm, mode)
    # R3: no kind known = no day count, so no stage and no T-09 (not checked); never the weekly row by default
    state = pe.StrategyState(stops=None, expiry_kind=kind or "weekly",  # type: ignore[arg-type]
                             days_left=(expiry - ist.date()).days if kind else None, hhmm=hhmm,
                             tighten_percent=tighten, today=ist.date(), expiry=expiry, expiry_mode=mode,
                             missed_exit_quiet=missed_quiet,
                             shorts=tuple(pe.ShortLeg(
                                 x.strike, None, None, x.type, x.expiry,
                                 expiry_kind=kind_of_expiry(kinds, position, x.expiry, position.expiry_kind))
                                 for x in position.legs if x.side == Action.SELL.value))
    return pe.exit_inputs(body, guards, state)


def alert_lines_of(body: Mapping | None, position: Position, market: MarketInputs, config: Config,
                   mode: ExpiryMode = ExpiryMode.EACH_LEG) -> dict[datetime.date, AlertLines]:
    """ADR-331 (5): the alert lines a roll must clear, for the position's expiry and each later one the chain carries
    (A-04 opens the next): the playbook's at that expiry's own stage, tightened as the check's; with no playbook the
    user's "alert distance with no playbook"."""
    ist = market.now.astimezone(IST)
    hhmm = ist.strftime("%H:%M")
    expiries = {x.expiry for x in position.legs} | {r.expiry for r in market.chain}
    stated = getattr(market, "expiry_kinds", None)
    out: dict[datetime.date, AlertLines] = {}
    for expiry in expiries:
        kind = kind_of_expiry(stated, position, expiry, market.expiry_kind or position.expiry_kind)
        if not isinstance(body, Mapping):
            out[expiry] = AlertLines(percent=config.near_level_percent)
            continue
        state = pe.StrategyState(stops=None, expiry_kind=kind or "weekly",  # type: ignore[arg-type]
                                 days_left=(expiry - ist.date()).days if kind else None, hhmm=hhmm,
                                 tighten_percent=_tighten(body, ist.date(), expiry, hhmm))
        out[expiry] = alert_lines.from_playbook(body, state)
    # ADR-360: after the roll the check judges the new short by ``judged_expiry``, so a strike must clear the lines of
    # its own expiry and, when judged by another, those too
    first = min((x.expiry for x in position.legs), default=None)
    judged = {expiry: judged_expiry(expiry, first, mode) for expiry in out}
    return {expiry: lines if judged[expiry] not in out or judged[expiry] == expiry
            else strictest(lines, out[judged[expiry]]) for expiry, lines in out.items()}


def cheapest_offered(body: Mapping | None, tracked: Tracked, market: MarketInputs, spot: Decimal | None,  # noqa: PLR0913 - the preferences value is a required parameter (GC-SET)
                     rates: Any, config: Config, *, roll_basis: RollBasis, before: Any = None,
                     mode: ExpiryMode = ExpiryMode.EACH_LEG) -> Cheapest:
    """ADR-221: the cheapest approach ``body`` offers, every one built and priced by the Compare's own path.
    ``before``: the Before already priced by the caller (``price_after`` of the current legs: it reads only the
    legs, their own lot sizes and the underlying, which ``as_of_market`` leaves unchanged), so the own legs are
    priced once per check; None prices it here. ``roll_basis`` (ADR-243, REQUIRED): the strategy's basis in force
    (``basis_in_force``), the same the Compare builds on."""
    offered = offered_now(body, tracked.adjustments_used)  # S-11: only exit and reduce at the limit
    if spot is None or not (market.expiry_kind or tracked.position.expiry_kind):
        # nothing can be built without spot, or without the expiry kind (the target delta is read by kind): none
        # priceable (T-19 is withheld for no spot anyway)
        return cheapest_approach(offered, {}, market.chain)
    columns: dict[str, Column] = {}
    tracked = as_of_market(tracked, market)  # as the approaches route builds (market day, listed expiry kind)
    position = tracked.position  # the route's Before and guards, through the same helpers (#633, ADR-230 (1))
    if before is None:
        before = price_after(position.legs, position, tracked.booked, tracked.paid_charges, (), rates, market,
                             tracked.paid_exact)
    guards = guards_of_body(body)
    limits, max_profit = liquidity_inputs(guards, before)
    # ADR-238: A-27 / A-35 read the same playbook. This figure feeds T-19, an alert that is not the time exit: A-35
    # for a day that has passed (ADR-351) never enters it
    exits = exit_inputs_of(guards, position, market.now, mode, kinds=market.expiry_kinds, missed_quiet=True)
    alerts = alert_lines_of(body, position, market, config, mode)
    exact = [v for a in offered for v in ((a,) if spot is None else side_variants(position, spot, a, exits))]
    for a in exact:
        built, priced = priced_approach(a, tracked, market, spot, rates, config, roll_basis=roll_basis, limits=limits,
                                        max_profit=max_profit, exits=exits, alerts=alerts)
        if built is not None and priced is not None:
            columns[a] = Column(built, priced.after, priced.reason, priced.charges_known, MarginRead(None),
                                priced.adjustment_charges)
    found = cheapest_approach(exact, columns, market.chain)  # a tie: the cheaper side's cost; the id names no side
    return found if found.approach is None else dataclasses.replace(found, approach=split_variant(found.approach)[0])


def mark_of(row: Any) -> Decimal | None:
    """ADR-266: a leg's mark. LTP inside a sound two-sided book (0 < bid <= ask) -> LTP; outside it -> the bid-ask mid
    (no per-option quote time exists, so "stale" = outside the book); no ltp -> None (unpriced, never a stand-in);
    bid or ask missing, zero or crossed -> the LTP (last trade, no live quote)."""
    if row is None or row.ltp is None:
        return None
    ltp, bid, ask = row.ltp, row.bid, row.ask
    if bid is None or ask is None or bid <= 0 or ask < bid or bid <= ltp <= ask:
        return ltp
    return mid_price(bid, ask)


def state_of(tracked: Tracked, market: MarketInputs, spot: SpotAnswer, margin: Mapping | None,  # noqa: PLR0913
             rates: Any, fresh: bool | None, body: Mapping | None = None, *,
             config: Config, user_values: Mapping[str, Decimal] | None,
             strategy_layer: layers.Layer, entry_facts: EntryFacts | layers.Unreadable | None,
             resolved: Resolved | None) -> pe.StrategyState:
    """The check's state for one strategy: the ONE function the screen check, the worker and the playbook test route
    pass through. ADR-245: the carry gap in force is resolved HERE (``carry_gap_of``: the plan's, else the user's own,
    else the admin value ``market.carry_gap_pct``), from two REQUIRED keyword arguments with no default, so a caller
    cannot skip the resolution or silently use the admin value. ``user_values``: the user's values as the store reads
    them (``user_preferences_store.UserValues``, own values on ``.own``), or None when the caller has no user read
    path; ``strategy_layer``: ``Resolved.strategy_layer`` (None = the strategy has no plan). ADR-243: the roll basis
    in force is resolved HERE too (``basis_in_force``) from the same two layers and ``entry_facts`` (REQUIRED, no
    default: the strategy's stored entry facts, ``adjustment_readers.entry_facts_in``; None = none stored), so the
    check's cheapest approach builds every roll exactly as the Compare does. Contract step 3: the stop lines are
    read HERE, once, from ``settings_in_force.stops_of`` (REQUIRED ``resolved``, no default; None = the stops are not
    supplied, so every stop answers "not checked"), and the evaluator compares the loss to them and nothing else.
    #126 (ADR-058): with ``tracked.contract_gone`` the prices are never fresh, whatever the feed's health says."""
    if tracked.contract_gone:
        fresh = False
    gap = carry_gap_of(market.carry_gap_pct, user_values, strategy_layer)
    basis = basis_in_force(user_values, strategy_layer, entry_facts)
    mode = expiry_mode_of(user_values)  # ADR-358 C5
    position = tracked.position
    rows = {r.tradingsymbol: r for r in market.chain}
    ltp = {x.tradingsymbol: mark_of(rows.get(x.tradingsymbol)) for x in position.legs}
    priced = all(v is not None for v in ltp.values())
    value = spot.value if spot.available else None
    shorts = tuple(_short_leg(market, x, ltp[x.tradingsymbol], value,
                              kind_of_expiry(market.expiry_kinds, position, x.expiry,
                                             market.expiry_kind or position.expiry_kind))
                   for x in position.legs if x.side == Action.SELL.value)
    qty = {x.tradingsymbol: x.units for x in position.legs}
    booked = tracked.booked
    pnl = None if booked is None or not priced else adjust_money.pnl_now(
        booked, ((x.side, x.entry, ltp[x.tradingsymbol], qty[x.tradingsymbol]) for x in position.legs))
    try:
        pnl_after, pnl_after_reason = after_charges_of(pnl, position, ltp, tracked.paid_charges, rates,
                                                       real_book=getattr(tracked, "real_book", False))
    except Exception:  # noqa: BLE001 - an optional display figure must never stop the rule check (stops are read below)
        log.warning("adjustment check: the after-charges figure could not be worked out (%s)", position.underlying,
                    exc_info=True)
        pnl_after, pnl_after_reason = None, NOT_PRICED
    left = adjust_money.premium_left((x.side, ltp[x.tradingsymbol], qty[x.tradingsymbol])
                                     for x in position.legs) if priced else None
    before = price_after(position.legs, position, booked, tracked.paid_charges, (), rates, market,
                         tracked.paid_exact)  # once per check
    quiet = missed_exit_quiet(user_values, strategy_layer)
    cheap = cheapest_offered(body, tracked, market, value, rates, config, roll_basis=basis, before=before, mode=mode)
    gross = None if before.after is None else before.after.gross
    expiry_pnl = None
    if value is not None and booked is not None:
        from ofo.engine.strategy import Strategy  # noqa: PLC0415 - engine type only here
        expiry_pnl = adjust_money.with_booked(booked, Strategy(_engine_legs(position)).expiry_pnl_at(value))
    now = market.now.astimezone(IST)
    expiry = stage_expiry(position.legs, mode)  # ADR-360: the nearest SOLD leg gives the trade its stage
    hhmm = now.strftime("%H:%M")
    stated_margin, margin_unreadable = margin_in(margin)
    last = market.last_close
    day = market.day_open
    kind = kind_of_expiry(market.expiry_kinds, position, expiry,  # "" = not known: no stage, no stop lines (R3)
                          market.expiry_kind or position.expiry_kind)
    stops = None
    stop_base = getattr(tracked, "stop_base", None)  # ADR-330 (1): fixed at entry, None = not checked
    if resolved is not None:  # FR 3.6: also for an unknown kind (""): a kind-free stop (2x credit) is still checked
        from ofo_app import settings_in_force as sif  # noqa: PLC0415 - it imports this module
        stops = sif.stops_of(resolved, sif.MoneyInputs(None if stop_base is None else stop_base.max_loss,
                                                       None if stop_base is None else stop_base.credit, stated_margin),
                             sif.StageAt(kind, (expiry - now.date()).days))  # kind "": no stage row
    return with_gamma(with_carry(pe.StrategyState(stops=stops, missed_exit_quiet=quiet,
        expiry_kind=kind or "weekly",  # type: ignore[arg-type]  # a placeholder: with no kind days_left is None
        days_left=(expiry - now.date()).days if kind else None, hhmm=hhmm, spot=value, shorts=shorts, pnl=pnl,
        pnl_after=pnl_after, pnl_after_reason=pnl_after_reason,
        waiting_settlement=bool(getattr(tracked, "expired_waiting", ())),  # ADR-362: why ``booked`` is None
        max_loss=None if gross is None else _limit_value(gross.max_loss),
        stop_max_loss=None if stop_base is None else _limit_value(stop_base.max_loss),
        max_profit=None if gross is None else _limit_value(gross.max_profit),
        max_profit_at_zero=gross is not None and gross.max_profit_at_zero,
        margin=stated_margin, margin_unreadable=margin_unreadable, premium_left=left, adjustment_cost=cheap.cost,
        adjustment_approach=cheap.approach,
        adjustment_cost_reason=cheap.reason, adjustment_unpriced=cheap.unpriced, atm_iv=market.vol,
        prev_close=(last.value if last is not None and last.value is not None and last.state is SourceState.STATED
                    else None),
        day_open=day.value if day is not None and day.reason == STATED else None,
        adjustments_used=tracked.adjustments_used, expiry_pnl_at_spot=expiry_pnl,
        basket_count=tracked.basket_count, warn_again=tracked.warn_again,
        tighten_percent=_trade_tighten(body, position, now.date(), hhmm, mode), prices_fresh=fresh, expiry_mode=mode,
        held=held_legs(position, market), today=now.date(), entry_day=entry_day(tracked),
        s02_delta_per_lot=market.s02_delta_per_lot, s12_percent=market.s12_percent,
        open_legs=tuple(pe.OpenLeg(x.type, x.side, x.strike, x.lots, x.entry, ltp[x.tradingsymbol], x.expiry, lot=x.lot)
                        for x in position.legs),
        underlying=position.underlying, expiry=expiry,
        first_expiry=min(x.expiry for x in position.legs),
        entry_spot=entry_facts.entry_spot if isinstance(entry_facts, EntryFacts) else None,
        # ADR-270 (1): T-11's entry IV from the stored entry facts in every mode; a scenario's own entry IV still
        # replaces it after this build (its seed stores no IV)
        entry_atm_iv=entry_facts.entry_atm_iv if isinstance(entry_facts, EntryFacts) else None,
        **regime_fields(market)),
        body, tracked, market, gap), body, tracked, market)


def regime_fields(market: MarketInputs) -> dict[str, Decimal | None]:
    """ADR-280: the five market-wide inputs from ``MarketInputs.regime`` (``regime_inputs.RegimeInputs``); no read
    (None) -> every one None, so the triggers that read them answer not checked."""
    r = market.regime
    if r is None:
        return dict.fromkeys(("available_margin", "vix", "vix_prev_close", "vix_percentile", "adx"))
    return {"available_margin": r.available_margin, "vix": r.vix, "vix_prev_close": r.vix_prev_close,
            "vix_percentile": r.vix_percentile, "adx": r.adx}


def margin_in(margin: Mapping | None) -> tuple[Decimal | None, bool]:
    """(the stated margin, unreadable?) from ``routes.adjustment.margin_block``'s answer: "stated" with a finite
    number -> that figure; "failed", or "stated" with a figure that is not a finite number -> (None, True); anything
    else (empty, not available, no read) -> (None, False). Never a stand-in figure."""
    if margin is None:
        return None, False
    if margin.get("state") == "failed":
        return None, True
    if margin.get("state") != "stated":
        # "empty" (Zerodha stated no figure) and other non-stated blocks read "Margin not available" on T-14: still
        # not checked, never passed (accepted by the coordinator, B2 round 1). The worker's failed read is None here.
        return None, False
    try:
        value = Decimal(str(margin["value"]))
    except (KeyError, ArithmeticError, ValueError, TypeError):
        return None, True
    return (value, False) if value.is_finite() else (None, True)


def with_gamma(state: pe.StrategyState, body: Mapping | None, tracked: Tracked,
               market: MarketInputs) -> pe.StrategyState:
    """``state`` with T-14's 1% repricing figures (design decision 8, ``ofo.adjustment.gamma``) when the body has
    T-14 switched on, in live and test-data mode alike (ADR-278 supersedes ADR-253's scenario-only gate). The model is
    the check's own (``carry_model``), so the screen and the worker value it alike."""
    t14 = ((body or {}).get("triggers") or {}).get("T-14") or {}
    if not t14.get("on"):
        return state
    from ofo.adjustment import gamma  # noqa: PLC0415 - engine valuation only here
    return dataclasses.replace(state, gamma=gamma.gamma_figures(carry_model(tracked, market)))


def held_legs(position: Position, market: MarketInputs) -> tuple[pe.HeldLeg, ...]:
    """S-02 (ADR-240 (3)): every open leg with its per-unit unrounded engine Greeks from ``MarketInputs.leg_greeks``
    (the chain model's; a symbol absent -> None, so S-02 is not checked, never a delta of 0)."""
    return tuple(pe.HeldLeg(market.leg_greeks.get(x.tradingsymbol), x.side, x.lots, lot=x.lot) for x in position.legs)


def entry_day(tracked: Tracked) -> datetime.date | None:
    """S-12: the IST date of the strategy's first order (``Tracked.entered_at``); None when not known."""
    at = getattr(tracked, "entered_at", None)
    return None if at is None or at.tzinfo is None else at.astimezone(IST).date()


def carry_model(tracked: Tracked, market: MarketInputs) -> Any:
    """GC-IC1 1b: the gated engine model of the open legs for the carry check's gap figures (``ofo.adjustment.carry``),
    built from the check's own market read: the expiry's forward object and each leg's engine IV (absent -> the leg
    has no IV, so the figures say not known). None when the forward was refused or the model refuses (a second
    expiry has no forward here, so no figure is claimed). One function: the screen and the worker both call it."""
    from ofo.engine.inputs import LegInput, SpotReading, StrategyInput  # noqa: PLC0415 - engine types only here
    from ofo.engine.model import model_inputs  # noqa: PLC0415
    fwd, position = market.forward_model, tracked.position
    if fwd is None:
        return None
    rows = {r.tradingsymbol: r for r in market.chain}
    legs = tuple(LegInput(position.underlying, x.tradingsymbol, Action(x.side), Instrument(x.type), x.strike, x.expiry,
                          x.units, x.entry, getattr(rows.get(x.tradingsymbol), "ltp", None),
                          market.leg_ivs.get(x.tradingsymbol)) for x in position.legs)
    try:
        reading = SpotReading(fwd.spot, fwd.spot_timestamp, fwd.spot_health)  # the reading the forward was read on
        return model_inputs(StrategyInput(position.underlying, reading, fwd.valuation_time, fwd.rate, legs,
                                          days_in_year=fwd.days_in_year),
                            {fwd.expiry: fwd})
    except (ValueError, ArithmeticError):  # SpotRefused / ForwardUnavailable / a leg the input refuses
        return None


def with_carry(state: pe.StrategyState, body: Mapping | None, tracked: Tracked,
               market: MarketInputs, gap: GapInForce) -> pe.StrategyState:
    """``state`` with today's carry day kinds and, only when a carry rule is due, its figures (GC-IC1 1b), valued at
    ``gap``: the carry gap in force for this strategy (``carry_gap_of``, ADR-245), never ``market``'s admin value."""
    from ofo.adjustment import carry  # noqa: PLC0415
    now = market.now.astimezone(IST)
    state = dataclasses.replace(state, carry_days=pe.carry_day_kinds(now.date()))
    if not pe.carry_due(body, state):
        return state
    figs = carry.carry_figures(carry_model(tracked, market), tracked.booked, state.margin, now,
                               gap_pct=gap.value, gap_source=gap.source, gap_setting_reason=gap.reason)
    return dataclasses.replace(state, carry=figs)


def carry_record(figs: pe.CarryFigures) -> dict[str, str | None]:
    """The carry check's record content: money as strings (``Decimal`` text), None + reason when not known."""
    def text(v: Decimal | None) -> str | None:
        return None if v is None else format(v, "f")
    return {"gap_pct": text(figs.gap_pct), "gap_up": text(figs.up), "gap_down": text(figs.down),
            "gap_reason": figs.gap_reason, "margin": text(figs.margin), "margin_reason": figs.margin_reason,
            "next_open": None if figs.next_open is None else figs.next_open.isoformat(),
            "gap_source": figs.gap_source, "gap_setting_reason": figs.gap_setting_reason}


@dataclasses.dataclass(frozen=True)
class GapInForce:
    """The carry gap for one strategy (ADR-245): the value, where it came from, or the reason no value is read."""

    value: Decimal | None
    source: str | None
    reason: str | None


#: the user layer's reason detail when the values handed in are not the store's own-values record (logs only)
USER_VALUES_WITHOUT_OWN: Final = "user_values_without_own"


def user_layer(user_values: Mapping[str, Decimal] | None) -> layers.Layer:
    """The user layer: the user's OWN values (``user_preferences_store.UserValues.own``), never the merged mapping
    (a merged value equal to the default cannot say whose it is). Answer states:
    - None: the caller has no user read path -> no user layer (the next layer);
    - a record whose ``.own`` is a mapping -> that mapping (a key absent -> the next layer);
    - anything else (a plain merged mapping, an ``.own`` that is not a mapping, a wrong type) -> ``Unreadable``: the
      resolver refuses with ``layers.USER_UNREADABLE`` (fail closed), never the admin default."""
    if user_values is None:
        return None
    own = getattr(user_values, "own", None)
    if isinstance(own, Mapping):
        return own
    return layers.Unreadable(USER_VALUES_WITHOUT_OWN)


def carry_gap_of(admin: Decimal | None, user_values: Mapping[str, Decimal] | None,
                 strategy: layers.Layer) -> GapInForce:
    """``other.carry_gap_percent`` in force for one strategy through the ONE resolver (``ofo.settings.layers``):
    the plan's, else the user's, else the admin default. A layer that exists but cannot be read -> no value and its
    reason code (fail closed, never the next layer); an admin value not read -> ``DEFAULT_UNREADABLE``."""
    admin_layer: layers.Layer = layers.Unreadable("not read") if admin is None else {layers.CARRY_GAP_PERCENT: admin}
    try:
        got = layers.resolve(layers.CARRY_GAP_PERCENT, admin_layer, user_layer(user_values), strategy)
    except layers.LayerUnreadable as exc:
        return GapInForce(None, None, exc.code)
    return GapInForce(got.value, got.source, None)


def admin_of(user_values: Mapping[str, Decimal] | None, key: str) -> Decimal | None:
    """The ADMIN layer of ``key`` from the request's one values read (``user_preferences_store.UserValues.admin``).
    No admin value for the key (the caller has no user read path, or the record carries no admin row for it) -> the
    REGISTRY default: with no admin row the admin layer IS the registry's default (``settings_in_force``), so a user
    who changed nothing gets today's rule, never every roll refused. An admin value that is present but not a Decimal
    -> None: the resolver refuses with ``layers.DEFAULT_UNREADABLE`` (fail closed)."""
    from ofo import settings  # noqa: PLC0415 - the checked-in registry, loaded once

    admin = getattr(user_values, "admin", None)
    if not isinstance(admin, Mapping) or key not in admin:
        return settings.defaults().get(key)
    found = admin[key]
    return found if isinstance(found, Decimal) else None


#: the stored choice "Stay quiet" (registry.json ``adjustments.missed_time_exit``; 1 = "Alert me once")
MISSED_EXIT_STAY_QUIET: Final = 2


def missed_exit_quiet(user_values: Mapping[str, Decimal] | None, strategy: layers.Layer) -> bool:
    """ADR-358 ``adjustments.missed_time_exit`` in force for one strategy through the ONE resolver (ADR-245): True =
    "Stay quiet". A layer that cannot be read -> False, the alert: telling once is the safe side, a silent miss leaves
    the user in a trade without knowing."""
    admin = admin_of(user_values, MISSED_TIME_EXIT)
    admin_layer: layers.Layer = layers.Unreadable("not read") if admin is None else {MISSED_TIME_EXIT: admin}
    try:
        got = layers.resolve(MISSED_TIME_EXIT, admin_layer, user_layer(user_values), strategy)
    except layers.LayerUnreadable as exc:
        log.warning("adjustment check: the missed time exit choice could not be read (%s): alerting", exc.code)
        return False
    return got.value == MISSED_EXIT_STAY_QUIET


def basis_in_force(user_values: Mapping[str, Decimal] | None, strategy: layers.Layer,
                   entry: EntryFacts | layers.Unreadable | None) -> RollBasis:
    """ADR-243: the ONE resolution of a strategy's roll basis, used by the Compare route and by ``state_of`` (the
    screen check, the worker, the playbook test): the admin layer (``admin_of``), the user's own, the plan's, with
    the stored entry facts."""
    return roll_basis_of(admin_of(user_values, layers.ROLL_BASIS), user_values, strategy, entry)


def roll_basis_of(admin: Decimal | None, user_values: Mapping[str, Decimal] | None, strategy: layers.Layer,
                  entry: EntryFacts | layers.Unreadable | None) -> RollBasis:
    """``adjustments.roll_basis`` in force for one strategy (ADR-243) through the ONE resolver (``layers``):
    the plan's, else the user's own, else the admin default; with the strategy's entry facts stored at its first fill
    (``entry_facts_store``). Answer states:
    - basis read: 1 -> target delta, 2 -> entry distance (with its source);
    - a layer that exists but cannot be read, or a value with no basis code -> ``reason`` set: every roll refused;
    - entry facts present -> the entry spot and each side's STORED distance carried; absent (None: not stored, e.g. a
      strategy first filled before migration 0039) or unreadable -> no distance: under "Entry distance" every roll is
      refused naming the leg (never the target delta silently); under "Target delta" they are not used."""
    admin_layer: layers.Layer = layers.Unreadable("not read") if admin is None else {layers.ROLL_BASIS: admin}
    facts = entry if isinstance(entry, EntryFacts) else None
    if isinstance(entry, layers.Unreadable):
        log.warning("roll basis: entry facts unreadable: %s", entry.detail)
    spot, call, put = (None, None, None) if facts is None else (facts.entry_spot, facts.call_distance,
                                                                facts.put_distance)
    try:
        got = layers.resolve(layers.ROLL_BASIS, admin_layer, user_layer(user_values), strategy)
    except layers.LayerUnreadable as exc:
        return RollBasis(None, None, spot, exc.code, call, put)
    code = BASIS_CODES.get(got.value)
    if code is None:
        return RollBasis(None, got.source, spot, layers.DEFAULT_UNREADABLE, call, put)
    return RollBasis(code, got.source, spot, None, call, put)


def _entry_greeks(leg: Any, clock: datetime.datetime, spot: Decimal, atm_iv: Decimal | None,
                  price: Decimal | None) -> Any:
    """An open leg's per-unit unrounded engine Greeks AT THE STARTING POINT (ADR-008): its spot and clock, its ATM IV,
    else the vol the engine solves from the leg's price then. Not an option, no price, past expiry, no vol -> None."""
    from ofo import settings  # noqa: PLC0415 - the checked-in registry
    from ofo.engine.model import greeks_at_price  # noqa: PLC0415 - the engine's one pricing door

    if leg.type not in ("CE", "PE") or price is None:
        return None
    # shortcut: the registry's default interest rate, not a per-user override; delta moves ~0.001 per 1 % of rate
    rate = settings.defaults()[settings.RISK_FREE_RATE]
    try:
        return greeks_at_price(Instrument(leg.type), spot, leg.strike, leg.expiry, clock, rate, price, atm_iv)
    except ValueError:  # the engine's refusals (no IV for this price, expiry passed): the rule is not checked at entry
        return None


def _entry_state(clock: datetime.datetime, spot: Decimal, atm_iv: Decimal | None, state: pe.StrategyState,  # noqa: PLR0913
                 position: Position, prices: Mapping | None = None, *, known: Collection[str] = ()) -> pe.StrategyState:
    """An F-71 starting-point state (round 3, finding rule-entry-baseline-taken-at-first-check): the clock and spot
    then, each short with its engine delta then and its price then, every open leg with its engine Greeks (S-02), the
    ATM IV then as both IVs. ``prices`` (ADR-283: a basket's stored leg prices, keyed (type, strike, expiry, side))
    -> each leg's price at that fill (a kept leg's entry price is NOT its price at basket N; a leg not stored -> None,
    its rules not held); None -> each leg's own entry (fill) price. A rule still not computable here (no P&L, no
    margin at the fill) counts as not held, never as the first check. ``known`` = the rule ids this trade ever
    remembered: once its sold legs were judged apart they are here too, with one expiry left as well (ADR-360 (8))."""
    clock = clock.astimezone(IST)
    expiry = stage_expiry(position.legs, state.expiry_mode)
    price = {id(x): x.entry if prices is None else prices.get((x.type, x.strike, x.expiry, x.side))
             for x in position.legs}
    greeks = {id(x): _entry_greeks(x, clock, spot, atm_iv, price[id(x)]) for x in position.legs}
    # ADR-360: each sold leg by the same expiry policy then too
    several = len({judged_expiry(x.expiry, expiry, state.expiry_mode) for x in position.legs}) > 1 or (
        bool(known) and pe.judged_apart(state, known))
    kinds = {x.expiry: x.expiry_kind for x in getattr(state, "shorts", ())}
    shorts = tuple(pe.ShortLeg(x.strike, None if greeks[id(x)] is None else round_greek(abs(greeks[id(x)].delta)),
                               price[id(x)], x.type, x.expiry if several else None,
                               expiry_kind=kinds.get(x.expiry) if several else None)
                   for x in position.legs if x.side == Action.SELL.value)
    held = tuple(pe.HeldLeg(greeks[id(x)], x.side, x.lots, lot=x.lot)
                 for x in position.legs)  # F-71: every leg, S-02 reads them
    return pe.StrategyState(stops=None, expiry_kind=state.expiry_kind,
                            today=clock.date() if several else None, expiry=expiry if several else None,
                            days_left=None if state.days_left is None else (expiry - clock.date()).days,
                            hhmm=clock.strftime("%H:%M"), spot=spot, shorts=shorts, held=held,
                            atm_iv=atm_iv, entry_atm_iv=atm_iv, prices_fresh=True,
                            adjustments_used=state.adjustments_used, s02_delta_per_lot=state.s02_delta_per_lot,
                            expiry_mode=state.expiry_mode)


def scenario_entry(scn: Any, state: pe.StrategyState, position: Position,
                   known: Collection[str] = ()) -> pe.StrategyState | None:
    """The scenario's ``position.entry`` as the F-71 entry state (None: the scenario states none)."""
    entry = (scn.data.get("position") or {}).get("entry") if scn is not None and position.legs else None
    if not entry:
        return None
    return _entry_state(datetime.datetime.fromisoformat(entry["clock"]), Decimal(str(entry["spot"])),
                        None if entry.get("atm_iv") is None else Decimal(str(entry["atm_iv"])), state, position,
                        known=known)


def starting_point(state: Any) -> int | None:
    """The number ``rule_marker`` takes: the basket count (ADR-358: a part exit changes the position whether or not it
    counts against the maximum), else the adjustments used."""
    baskets = getattr(state, "basket_count", None)
    return getattr(state, "adjustments_used", None) if baskets is None else baskets


def rule_marker(adjustments_used: int | None, stored: Mapping[int, Any]) -> int:
    """ADR-258: the rule-memory starting point a check reads and writes = the adjustments made so far (ADR-255 count).
    A count that could not be read (None) keeps the newest stored starting point (0 when none): never a re-baseline
    on an unread count, so a crossing is never hidden as "already true" by a read failure."""
    if isinstance(adjustments_used, int) and not isinstance(adjustments_used, bool) and adjustments_used >= 0:
        return adjustments_used
    return max(stored, default=0)


def legs_apart(stored: Mapping[int, Mapping[str, Any]]) -> bool:
    """ADR-360 (8): this trade's rule memory, at ANY starting point, was once kept per sold leg (``pe.judged_apart``):
    the leg left after the other is gone never takes up a record of the time before, under the rule's plain id."""
    return any(leg_rules.expiry_of(rid) is not None for memory in stored.values() for rid in memory)


def known_rules(memory: Mapping[str, Any], stored: Mapping[int, Mapping[str, Any]]) -> frozenset[str]:
    """Every rule id this trade remembers, at any starting point: what ``entry_baseline`` reads "judged apart" from, so
    the starting point and ``pe.evaluate`` (``memory`` + ``legs_apart``) never disagree on it."""
    return frozenset(memory).union(*stored.values())


def _own_facts(facts: Any, position: Position) -> bool:
    """The strategy has its OWN readable entry facts with a time (stated); anything else is not a baseline."""
    return isinstance(facts, EntryFacts) and isinstance(facts.at, datetime.datetime) and bool(position.legs)


def entry_baseline(scn: Any, state: pe.StrategyState, position: Position, facts: Any,  # noqa: PLR0913
                   marker: int, basket: Any = None, known: Collection[str] = ()) -> pe.StrategyState | None:
    """The ONE starting point of a rule with no stored memory (ADR-283 (1); finding rule-entry-baseline-taken-at-
    first-check; the worker, the screen and the playbook test all call it). Never the state of the first check.
    The source follows what the strategy HAS, never the process mode (GC-ICGUIDE g04b). Order:
    - ``basket`` = the stored facts of basket ``marker`` (``entry_facts_store.BasketFacts``) -> the market at that
      fill: its order clock, spot, ATM IV and each open leg's price then;
    - after an adjustment basket (``marker`` > 0) with no stored facts -> None: nothing held, a true rule warns;
    - stored entry facts with their time (``EntryFacts.at``) -> the spot and clock of the first fill, in any mode;
    - scenario mode with a stated file entry -> the file's entry (a seeded strategy has no facts of its own);
    - else (absent, unreadable, no time, no legs, no stated entry) -> None: nothing held.
    ``known`` = ``known_rules`` of the trade (empty: no rule memory is read, the playbook test).
    The caller passes the answer to ``pe.evaluate`` as it is (None holds nothing), never ``base or state``."""
    from ofo_app.entry_facts_store import BasketFacts  # noqa: PLC0415 - the store imports the DB layer

    if isinstance(basket, BasketFacts) and position.legs:
        return _entry_state(basket.clock, basket.spot, basket.atm_iv, state, position, basket.prices, known=known)
    if marker > 0:
        return None
    if _own_facts(facts, position):
        return _entry_state(facts.at, facts.entry_spot, None, state, position, known=known)
    return scenario_entry(scn, state, position, known)


def with_entry_iv(scn: Any, state: pe.StrategyState, position: Position, facts: Any) -> pe.StrategyState:
    """T-11's entry ATM IV follows the same choice as ``entry_baseline``: a strategy with its own facts keeps the
    facts' IV (``state_of`` set it; None when the facts carry none); only one without them takes the file's IV."""
    if _own_facts(facts, position):
        return state
    entry = scenario_entry(scn, state, position)
    return state if entry is None else dataclasses.replace(state, entry_atm_iv=entry.atm_iv)


async def _evaluate_stored(conn: Any, user_ref: str, strategy_id: int, body: Mapping,  # noqa: PLR0913
                           state: pe.StrategyState, scn: Any, position: Position, *,
                           gap_until: str) -> tuple[pe.Evaluation, dict, int]:
    stored = await playbook_store.rule_states(conn, user_ref, strategy_id)
    marker = rule_marker(starting_point(state), stored)
    memory = {k: {"held_at_entry": h, "seen_clear": s} for k, (h, s) in stored.get(marker, {}).items()}
    from ofo_app import entry_facts_store  # noqa: PLC0415 - read path only
    from ofo_app.adjustment_readers import entry_facts_in  # noqa: PLC0415 - read path only
    facts = await entry_facts_in(conn, strategy_id)
    basket = await entry_facts_store.read_basket(conn, strategy_id, marker)
    state = with_entry_iv(scn, state, position, facts)
    base = entry_baseline(scn, state, position, facts, marker, basket, known_rules(memory, stored))
    ev = pe.evaluate(body, state, memory, base, gap_until=gap_until, legs_apart=legs_apart(stored))
    return ev, memory, marker


async def evaluate_stored(conn: Any, user_ref: str, strategy_id: int, body: Mapping,  # noqa: PLR0913
                          state: pe.StrategyState, scn: Any, position: Position, *,
                          gap_until: str) -> tuple[pe.Evaluation, dict]:
    """The playbook evaluated against the STORED rule memory of the current starting point (ADR-258), writing nothing
    (the screen check's path; review round 2, finding 3: the background worker is the one writer of adjustment state,
    ADR-237 (6)). A rule with no memory takes its entry from ``entry_baseline``. Returns (evaluation, memory read)."""
    ev, memory, _marker = await _evaluate_stored(conn, user_ref, strategy_id, body, state, scn, position,
                                                 gap_until=gap_until)
    return ev, memory


async def evaluate_and_remember(conn: Any, user_ref: str, strategy_id: int, body: Mapping,  # noqa: PLR0913
                                state: pe.StrategyState, scn: Any, position: Position, *,
                                gap_until: str) -> pe.Evaluation:
    """``evaluate_stored``, then the changed rule memory written at its starting point (the background worker only,
    ADR-237 (6))."""
    ev, memory, marker = await _evaluate_stored(conn, user_ref, strategy_id, body, state, scn, position,
                                                gap_until=gap_until)
    for rid, mem in ev.memory.items():
        if memory.get(rid) != mem:
            await playbook_store.put_rule_state(conn, user_ref, strategy_id, rid, held_at_entry=mem["held_at_entry"],
                                                seen_clear=mem["seen_clear"], adjustment_no=marker)
    return ev


def stage_name_text(name: str | None) -> Any:
    """A playbook stage's name as catalogue text ("Last day" has a space, so it can never be an Identifier); None
    for no stage. A name the slot refuses reads "current" (``stage_words``), never a 500."""
    return None if name is None else render_explanation("adjust_check_stage_name", name=pe.stage_words(name))


def stage_out(name: str | None, index: int | None) -> dict[str, Any]:
    """The reply's stage object, shared by every route that echoes the evaluated stage."""
    return {"name": stage_name_text(name), "index": index}


SIT_S12 = pe.situation_rule_id(pe.BIG_WIN_EARLY)  # its value is a % of max profit


def record_words(body: Mapping | None, rule_id: str, rv: Any) -> tuple[str | None, str | None, str | None, str | None]:
    """(trigger_id, cmp, label, unit) a stored record carries. ``rv`` is the rule's value in the LATEST check; a
    situation rule or level watch that check did not value (a later check could not read it) is its own trigger
    (``RuleValue(rid, rid, ...)``), so the record still names the rule and shows its figures (GC-ICFIX, sit.S-02)."""
    if rv is not None:
        return (rv.trigger_id, rv.cmp, *trigger_words(body, rv.trigger_id))
    watched = level_watch.direction_of(rule_id)
    if watched is not None:
        return rule_id, level_watch.CMP[watched], *trigger_words(body, rule_id)
    if pe.situation_of(body, rule_id) is not None:
        return rule_id, "ge", *trigger_words(body, rule_id)  # every situation rule reads "at or above"
    return None, None, None, None


#: the label of a T-10b hit whose time is the PLAN's time exit (ADR-330 (7)); a playbook stage clock rule keeps its own
PLAN_TIME_EXIT_LABEL: Final = "Time exit reached"
#: ADR-362: the same, stored while an expired leg of the trade waits for its settlement price
PLAN_TIME_EXIT_LIVE_LABEL: Final = "Time exit reached for the legs still trading"
TIME_EXIT_TRIGGER: Final = pe.sl.TRIGGER_TIME_EXIT
_TIME_EXIT_LINES: Final = {PLAN_TIME_EXIT_LABEL: "adjust_condition_line_plan_time_exit",
                           PLAN_TIME_EXIT_LIVE_LABEL: "adjust_condition_line_plan_time_exit_live"}


def _plan_time_exit(body: Mapping | None) -> tuple[str, str] | None:
    return None if body is None else time_exit_parts((body.get("guards") or {}).get("time_exit"))


def passed_time_exit_line(body: Mapping | None, result: Any) -> Any:
    """ADR-351: the words of a plan time exit whose date has passed, from the flag's own hit; None for any
    other result."""
    parts = _plan_time_exit(body)
    day = next((h.passed_on for h in getattr(result, "members", ()) if h.passed_on is not None), None)
    if parts is None or day is None:
        return None
    return render_explanation("adjust_condition_line_time_exit_passed", threshold=parts[0], day=day)


def planned_time_exit_line(body: Mapping | None) -> Any:
    """The plan's time exit in words before it is reached (never "reached"); None when the plan has none."""
    parts = _plan_time_exit(body)
    if parts is None:
        return None
    if parts[1] == ON_EXPIRY:
        return render_explanation("adjust_condition_line_time_exit_expiry", threshold=parts[0])
    return render_explanation("adjust_condition_line_time_exit_on", threshold=parts[0], day=day_of(parts[1]))


def time_exit_since(body: Mapping | None) -> datetime.datetime | None:
    """The instant a DATED plan time exit is reached (IST); None for none or for "on expiry day"."""
    parts = _plan_time_exit(body)
    if parts is None or parts[1] == ON_EXPIRY:
        return None
    return datetime.datetime.combine(day_of(parts[1]), datetime.time.fromisoformat(parts[0]), IST)


def trigger_words(body: Mapping | None, trigger_id: str | None) -> tuple[str | None, str | None]:
    """(label, unit) of a trigger as the evaluated body holds them; (None, None) for a body or trigger without them.
    A day rule (GC-IC1 1a, ``day.<when>.<HHMM>.<n>``): its action's catalogue words and "%" (its value is a distance
    from spot in %)."""
    if trigger_id == pe.sl.CREDIT_RULE:  # contract step 3: the 2x-credit stop line, catalogue words, rupees
        return STOP_LABEL_TEXT["credit_x"], "Rs"
    watched = level_watch.direction_of(trigger_id)  # GC-IC1 4c (A-37): its words by direction; no unit
    if watched is not None:
        return LEVEL_WATCH_LABEL_TEXT[watched], None
    situation = pe.situation_of(body, trigger_id)  # GC-IC1 6a: S-02 / S-12 read as the playbook names them
    if situation is not None:
        name = situation.get("name")
        return (name if isinstance(name, str) else None), (DAY_RULE_UNIT if trigger_id == SIT_S12 else None)
    action = pe.day_rule_action(body, trigger_id)
    if action is not None:
        words = PLAYBOOK_DAY_RULE_ACTION_TEXT.get(str(action))
        return (words, DAY_RULE_UNIT) if words is not None else (None, None)
    trig =(body or {}).get("triggers", {}).get(trigger_id) if isinstance(body, Mapping) else None
    if not isinstance(trig, Mapping):
        return None, None
    label, unit = trig.get("label"), trig.get("unit")
    if trigger_id == TIME_EXIT_TRIGGER and time_exit_parts((body.get("guards") or {}).get("time_exit")) is not None:
        label = PLAN_TIME_EXIT_LABEL  # ADR-330 (7): the time is the plan's own time exit, so the line says so
    return (label if isinstance(label, str) else None), (unit if isinstance(unit, str) else None)


#: the day rule kinds whose id says the whole day (the other kinds also need a weekday, day of the month or date,
#: which the id does not carry, or are admin-only: they get the generic sentence, never a half-named day)
_DAY_KINDS_NAMED_BY_ID: Final = frozenset({"beforeWeekend", "beforeHoliday", "afterBreak", "expiry", "beforeExpiry",
                                           "monthlyWeek"})


def day_rule_words(rule_id: str) -> str:
    """ADR-267 amendment: a day rule id (``day.<when>.<HHMM>.<action>``; the old ``day:`` form too) as one plain
    sentence, "The last session before a weekend, 15:00: Run the carry check (...)". Never the raw id: an id the code
    cannot read, or an action without catalogue words, is the one generic sentence."""
    parts = leg_rules.base_of(rule_id).replace(":", ".").split(".")
    if len(parts) != 4 or parts[0] != "day" or len(parts[2]) != 4 or not parts[2].isdigit():  # noqa: PLR2004 - HHMM
        return DAY_RULE_GENERIC_TEXT
    action = PLAYBOOK_DAY_RULE_ACTION_TEXT.get(parts[3])
    if action is None:
        return DAY_RULE_GENERIC_TEXT
    kind = PLAYBOOK_DAY_RULE_KIND_TEXT[parts[1]] if parts[1] in _DAY_KINDS_NAMED_BY_ID else DAY_RULE_GENERIC_TEXT
    return f"{kind}, {parts[2][:2]}:{parts[2][2:]}: {action}"


_PLAN_ID_WORDS: Final = {pe.sl.RUPEE_LOSS_RULE: "Plan loss stop", pe.sl.RUPEE_PROFIT_RULE: "Plan rupee target"}
UNNAMED_RULE_WORDS: Final = "Adjustment rule"


def rule_id_words(rule_id: str) -> str:
    """Item 90 (ADR-267 amendment): what stands in for a rule or trigger with no label. A day rule, level watch, plan
    line, the credit stop and a catalogue number (T-04, S-02) are named in words and an id the code does not know is
    "Adjustment rule"; never the raw id."""
    if pe.is_day_rule_id(rule_id):
        return day_rule_words(rule_id)
    watched = level_watch.direction_of(rule_id)
    if watched is not None:
        return LEVEL_WATCH_LABEL_TEXT[watched]
    rule_id = leg_rules.base_of(rule_id)
    if rule_id == pe.sl.CREDIT_RULE:
        return STOP_LABEL_TEXT["credit_x"]
    if rule_id in _PLAN_ID_WORDS:
        return _PLAN_ID_WORDS[rule_id]
    return _neutral_name(rule_id) or UNNAMED_RULE_WORDS


def _neutral_name(key: str) -> str | None:
    """The neutral words of a trigger type (ADR-350 (2)); a situation number reads as its rule; None = unknown."""
    if pe.situation_rule_id(key) in QUIET_RULE_TEXT:
        key = pe.situation_rule_id(key)
    words = QUIET_RULE_TEXT.get(key) or QUIET_RULE_EXCLUDED.get(key)
    return None if words is None else words[0]


def quiet_key(trigger_id: str) -> str:
    """The trigger type of a hit: a day rule by its action (``day.5``), anything else its own id."""
    if pe.is_day_rule_id(trigger_id):
        trigger_id = leg_rules.base_of(trigger_id)
        return f"day.{trigger_id.replace(':', '.').rsplit('.', 1)[-1]}"
    return trigger_id


def neutral_rule_words(body: Mapping | None, rule_id: str, trigger_id: str) -> str:
    """A not-checked rule's name: the same neutral words as a watched one, never a fired or instruction sentence. A day
    rule keeps its day and time. An unknown trigger type: ``rule_words``."""
    name = _neutral_name(quiet_key(trigger_id))
    if not pe.is_day_rule_id(rule_id):
        return name or rule_words(body, rule_id, trigger_id)
    parts = leg_rules.base_of(rule_id).replace(":", ".").split(".")
    day_name = _neutral_name(quiet_key(rule_id)) or DAY_RULE_GENERIC_TEXT
    if len(parts) != 4 or len(parts[2]) != 4 or parts[1] not in _DAY_KINDS_NAMED_BY_ID:  # noqa: PLR2004 - HHMM
        return day_name
    return f"{PLAYBOOK_DAY_RULE_KIND_TEXT[parts[1]]}, {parts[2][:2]}:{parts[2][2:]}: {day_name}"


def with_leg(line: Any, rule_id: str) -> Any:
    """ADR-360 (8): ``line`` saying which sold leg it is about, when ``rule_id`` is one leg's own; else ``line`` itself.
    The ONE place every screen's line gets it (the check, the plan's rows, the alerts and the history)."""
    day = leg_rules.expiry_of(rule_id)
    if line is None or day is None:
        return line
    return render_explanation("adjust_condition_leg_expiry", line=line, day=day)


def rule_words(body: Mapping | None, rule_id: str, trigger_id: str) -> str:
    """A rule's name where no condition line can be built (a not-checked rule, item 90): a day rule's own sentence,
    else the trigger's label in ``body``, else ``rule_id_words``."""
    if pe.is_day_rule_id(rule_id):
        return day_rule_words(rule_id)
    return trigger_words(body, trigger_id)[0] or rule_id_words(trigger_id)


#: #650: triggers whose playbook row has no unit but whose value is not a plain number: rupees / a count
RUPEE_TRIGGERS = frozenset({"T-02"})
COUNT_TRIGGERS = frozenset({"T-18"})


def _own_unit_line(trigger_id: str, unit: str | None, label: str, value: str, threshold: str) -> Any:
    """The line with the value in its own unit (rupees with a real minus, or a whole count); None when this trigger has
    no such unit. A value the slot refuses raises like any render (the caller falls back to the plain line)."""
    if trigger_id == "T-02":  # GC-ICFIX H: says what the figure is (expiry profit or loss against zero)
        return render_explanation("adjust_condition_line_t02", label=label, value=Decimal(value),
                                  threshold=Decimal(threshold))
    if trigger_id in RUPEE_TRIGGERS or trigger_id in pe.sl.RUPEE_RULES or unit == "Rs":
        return render_explanation("adjust_condition_line_rupees", label=label, value=Decimal(value),
                                  threshold=Decimal(threshold))
    if trigger_id in COUNT_TRIGGERS:
        return render_explanation("adjust_condition_line_count", label=label, value=int(Decimal(value)),
                                  threshold=int(Decimal(threshold)))
    return None


def _is_number(shown: str) -> bool:
    try:
        return Decimal(shown).is_finite()
    except (ArithmeticError, TypeError, ValueError):
        return False


@dataclasses.dataclass(frozen=True)
class TargetFigures:
    """ADR-294 (2): the two figures beside the target alert. ``before`` = the profit the rule compared (``state.pnl``);
    ``after`` = the same position after charges, None with ``reason`` (a paper reason code) when it cannot be given."""

    before: Decimal
    after: Decimal | None
    reason: str | None


def target_of(state: pe.StrategyState | None) -> TargetFigures | None:
    """The figures of ``state`` for the target alert; None when the rule's own profit is not known (the old line)."""
    before = getattr(state, "pnl", None)  # a test seam's state may carry no figures at all
    if not isinstance(before, Decimal):
        return None
    after = getattr(state, "pnl_after", None)
    return TargetFigures(before, after, None if after is not None else getattr(state, "pnl_after_reason", None))


#: ADR-294 (2) / ADR-276 (4): the reason code of a real-book strategy (a paper reason code, ``paper_reasons``)
CHARGES_NOT_READ: Final = "charges_not_read"


def after_charges_of(pnl: Decimal | None, position: Position, ltp: Mapping[str, Decimal | None],  # noqa: PLR0913
                     paid: Decimal | None, rates: Any, *, real_book: bool = False) -> tuple[Decimal | None, str | None]:
    """ADR-294 (2) / ADR-008: ``pnl`` (the number the rule compared) after charges, formed ONLY by the engine's
    ``book_after_charges`` and ``open_exit_charges`` (the paper book's own functions): the charges already ``paid``, and
    the estimate to close every open leg at its mark ``ltp`` (by trading symbol). Returns (after, None) or (None, reason
    code); no pnl -> (None, None). ``real_book`` (``Tracked.real_book``): the app reads no charges paid on broker
    orders (ADR-276 (4)), so ``paid`` is None for that reason and no other."""
    if pnl is None:
        return None, None
    sign = {Action.BUY.value: 1, Action.SELL.value: -1}
    legs = [SimpleNamespace(instrument_id=x.tradingsymbol, net_quantity=sign[x.side] * x.units)
            for x in position.legs]
    view = SimpleNamespace(positions=legs, total=pnl)  # the two attributes the engine reads; total = the rule's number
    terms = {x.tradingsymbol: ContractTerms(Instrument(x.type), x.strike, x.expiry) for x in position.legs}
    live = {k: v for k, v in ltp.items() if v is not None}
    open_exit, why = open_exit_charges(view, terms, live, position.underlying, rates)  # type: ignore[arg-type]
    if paid is None:
        why = CHARGES_NOT_READ if real_book else RATES_UNAVAILABLE if rates is None else NOT_PRICED
    got = book_after_charges(view, paid, open_exit, why)  # type: ignore[arg-type]
    return got.total_after, got.reason


def _target_line(trigger_id: str, threshold: str, target: TargetFigures | None) -> Any:
    """The ADR-294 (2) sentence for T-07, or None (the percent line stands): another trigger, no figures, no number."""
    if trigger_id != "T-07" or target is None or not _is_number(threshold):
        return None
    pct = Decimal(threshold).normalize()
    if target.after is not None:
        return render_explanation("adjust_target_reached", before=target.before, pct=pct, after=target.after)
    from ofo_app.paper_reasons import reason_text  # noqa: PLC0415 - the paper reasons' one sentence per code
    return render_explanation("adjust_target_reached_no_after", before=target.before, pct=pct,
                              reason=reason_text(target.reason))


def condition_line(trigger_id: str, label: str | None, unit: str | None, value: str, threshold: str,  # noqa: PLR0913
                   beyond: tuple[str, Decimal, Decimal] | None = None, target: TargetFigures | None = None,
                   side: str | None = None) -> Any:
    """The condition in words. ADR-294 (2): T-07 with ``target`` figures -> the target sentence (profit before charges,
    the target, the after-charges result); anything else, or a figure the slots refuse -> the percent line."""
    try:
        sentence = _target_line(trigger_id, threshold, target)
    except (TypeError, ValueError, ArithmeticError):  # a refused figure: the percent line (fail visible)
        sentence = None
    line = sentence if sentence is not None else _percent_line(trigger_id, label, unit, value, threshold, beyond)
    if beyond is not None and beyond[0] == pe.DELTA_TAKEN:  # ADR-268 (1): the line says the delta was taken as 1
        return render_explanation("adjust_condition_line_delta_taken", line=line)
    # D-58: the suffix goes on a plain T-01 line with a known side (or a tie of the two)
    if beyond is not None and beyond[0] == pe.BOTH_SIDES:  # ADR-361 (6): a breached tie; a record holds no side
        side, beyond = pe.BOTH_SIDES, None
    if trigger_id != "T-01" or beyond is not None or side not in ("CE", "PE", pe.BOTH_SIDES):
        return line
    try:
        words = {"PE": "adjust_condition_side_put", "CE": "adjust_condition_side_call"}
        said = words.get(side, "adjust_condition_side_both")
        return render_explanation(said, line=line)
    except (TypeError, ValueError):  # a line the slot refuses: the plain line (fail visible)
        return line


def _percent_line(trigger_id: str, label: str | None, unit: str | None, value: str, threshold: str,  # noqa: PLR0913
                  beyond: tuple[str, Decimal, Decimal] | None) -> Any:
    """GC-ADJ2 item 1: "Spot within this % of a short strike: 0.3416 % (rule 0.5000 %)" from the trigger's own label
    and unit. A label the slot refuses or a body without one -> ``rule_id_words`` (fail visible); a unit that is empty
    or not a plain unit -> the line without it."""
    name = rule_id_words(trigger_id)  # item 90: never a raw rule id as the words

    def line(lab: str, un: str | None) -> Any:
        if trigger_id == TIME_EXIT_TRIGGER and lab in _TIME_EXIT_LINES:  # the plan's time exit says so
            return render_explanation(_TIME_EXIT_LINES[lab], threshold=threshold)
        if un == CLOCK_UNIT:  # a clock trigger: HH:MM value and threshold, no unit word
            return render_explanation("adjust_condition_line_time", label=lab, value=value, threshold=threshold)
        if un:
            # ADR-294: says which figure it used; no number, no claim
            if trigger_id == "T-07" and _is_number(threshold):
                return render_explanation("adjust_condition_line_before_charges", label=lab, value=value, unit=un,
                                          threshold=threshold)
            return render_explanation("adjust_condition_line", label=lab, value=value, unit=un, threshold=threshold)
        return render_explanation("adjust_condition_line_plain", label=lab, value=value, threshold=threshold)

    if beyond is not None and beyond[0] in ("CE", "PE"):  # ADR-268 (2): never "0 %" for a breached short
        try:
            return render_explanation(f"adjust_condition_line_t01_beyond_{beyond[0].lower()}",
                                      label=label if label is not None else name, strike=beyond[1],
                                      points=beyond[2])
        except (TypeError, ValueError):  # a refused slot: the plain line below (fail visible)
            pass
    try:
        own = _own_unit_line(trigger_id, unit, label if label is not None else name, value, threshold)
        return own if own is not None else line(label if label is not None else name, unit)
    except (TypeError, ValueError, ArithmeticError):  # a slot refused label, unit or value: the name, no unit
        pass
    try:
        return line(name, None)
    except (TypeError, ValueError):  # the value itself is refused: the name alone, never a 500
        return render_explanation("adjust_condition_line_id", label=name)


def condition_line_t19(label: str | None, value: str, threshold: str, approach: str, cost: Decimal,  # noqa: PLR0913
                       unpriced: int = 0) -> Any:
    """ADR-221: the T-19 line with the cheapest approach that could be priced and its Compare cost, saying how many
    offered approaches could not be priced (left out); an approach or label the slot refuses -> the plain condition
    line (fail visible, never a guessed name). The check reply and the opportunities list both draw it here."""
    slots = {"label": label if label is not None else rule_id_words("T-19"), "value": value, "threshold": threshold,
             "approach": approach, "cost": cost}
    try:
        if unpriced > 0:
            return render_explanation("adjust_condition_line_t19_unpriced", **slots, count=unpriced)
        return render_explanation("adjust_condition_line_t19", **slots)
    except (TypeError, ValueError):
        return condition_line("T-19", label, None, value, threshold)


#: how many places past the shown scale a watched figure may take before its rule is left out
_EXTRA_PLACES: Final = 4


def shown_quiet(value: Decimal, places: Decimal,
                uses: list[tuple[str, Decimal, bool]]) -> tuple[Decimal, list] | None:
    """One figure as every watched line that compares it shows it: half-up at the shown scale (as the rest of the reply
    shows it); only where that would read on the other side of any of ``uses`` (cmp, limit, met: a member not met must
    not read as met, nor a met one as not), rounded down or up, and then with more places. Returns (figure, the limits
    as shown); None when no form reads right."""
    for extra in range(_EXTRA_PLACES + 1):
        step = places.scaleb(-extra)
        limits = [limit.quantize(step, rounding=ROUND_HALF_UP) for _, limit, _ in uses]
        for rounding in (ROUND_HALF_UP, ROUND_FLOOR, ROUND_CEILING):
            shown = value.quantize(step, rounding=rounding)
            if all(_reads_met(shown, cmp, lim) == met for (cmp, _, met), lim in zip(uses, limits, strict=True)):
                return shown, limits
    return None


def _reads_met(value: Decimal, cmp: str, limit: Decimal) -> bool:
    return value <= limit if cmp == "le" else value >= limit if cmp == "ge" else value < limit

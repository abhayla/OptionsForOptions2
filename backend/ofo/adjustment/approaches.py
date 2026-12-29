"""Adjustment approach builder (REQ-155 AC-1, AC-8; ADR-214; goal contract GC-ADJ1 "Design decisions").

For a tracked iron condor and one picked approach this module builds the EXACT trades, the After legs and the legs the
approach closes (with entry and planned exit, so the caller can book their P&L, F-74). It computes no money figure of
the trade (ADR-008): pricing the After is the one engine's job. Suggest-only (ADR-003): nothing here places an order.
Every text a user can see comes from the reviewed catalogue (``render`` templates ``adjust_*`` and the
``adjustment_approach`` label table); this module holds no sentence of its own.

Rules (each one decided here and stated, catalogue Part 2 followed where the contract is silent):

- Shape: an iron condor = one short CE, one long CE above it, one short PE, one long PE below it, one expiry. Any other
  shape: A-36 and A-31 still build (they work for every legs list); the side approaches are refused with a reason.
- Tested side (contract): the side whose short is nearer spot in percent. Both distances are divided by the same spot,
  so this is the nearer one in points. Equal distances: the CALL side is tested (the same tie rule as
  ``leg_edit.width``).
- Roll distance (contract): the move that brings the moved short to the playbook's Early delta (config
  ``target_short_delta`` by expiry kind). A-05 rolls the tested short OUT to the first strike beyond it whose |delta| is
  at most the target; A-01 rolls the untested short IN to the strike nearest spot whose |delta| is at most the target.
  Every delta pick is out of the money (a call strike above spot, a put strike below it; |delta| compared, put deltas
  are negative), and rolling IN walks only the strikes between the short and spot: with none of them at the target
  the roll is refused (``adjust_no_strike_at_delta``), never walked past spot (live test 2026-11-06: an untested put
  short at 24,500 with spot 24,738 was walked up to an unquoted 25,600 PE, about 860 points in the money).
  The wing moves the same distance (width kept). When no chain row of that type and expiry carries a delta, the move
  is ``roll_points_without_delta`` of the underlying (200 NIFTY / 500 SENSEX). ``step_basis`` says which ("delta" or
  "points") and ``step_value`` the number used. A strike of the search with no delta (unquoted: nobody held it) that
  lies between the short and the strike picked, or (rolling in) the next strike past it, is a GAP: the roll is refused
  naming that strike (``adjust_no_price``), never a strike picked past it (GC-IC1 round 3); with no fitting strike and
  a gap, the gap is named too. Every contract the builder could not price is listed in ``unpriced`` so the caller can
  hold it once and build again.
- Roll basis (ADR-243): ``Config.roll_basis`` (the basis in force, resolved strategy -> user -> default by the
  caller). Target delta = the roll distance above, unchanged; None (not resolved) = every roll refused.
  Entry distance from spot (REQ-046 Q255) = the
  moved short goes to spot + the side's distance stored at the first fill (``EntryFacts``), snapped to the nearest
  listed strike of its type and expiry (tie: farther from spot); the wing moves the same distance (width kept);
  ``step_basis`` "entry_distance"
  and ``step_value`` the entry distance in points. No entry spot, or a basis that could not be read: every roll is
  refused naming the leg (fail closed, never the delta rule). Counted from the market (ADR-331).
- Landing: through the REQ-078 landing rule ``leg_edit.land`` (a strike not listed is refused naming the leg).
- A-01 that would put the put short above the call short (or the call short below the put short) is refused: the
  condor would be inverted. Equal shorts are allowed.
- A-28 on two expiries (ADR-361): only on the expiry day of the nearer one, only the side expiring then, and only when
  the index is nearer that side's short and each side's short and wing share an expiry; else refused with the reason.
  Not offered when the trade is judged from its first expiry (ADR-358 C5 value 2, ``ExpiryMode.FIRST_EXPIRY``).
- A-29: closes ``lots // reduce_divisor`` lots of the tested short and its wing; under 2 lots it is refused (half of
  one lot is not a whole lot).
- A-11: both shorts to the ATM strike (the listed strike nearest spot, a tie goes to the higher strike), each wing
  keeps its distance from its short; refused with fewer than ``iron_fly_min_days_left`` days left.
- Planned price of every trade (ADR-241, SPEC CHANGE to ADR-068 (1) for approach trades only): the bid-ask mid when
  the row's book is live (the engine's one ADR-172 rule ``ofo.engine.model.live_book``: both sides above 0, ask at or
  above bid, health AVAILABLE), half-up to 0.01; else the row's LTP if positive, half-up to 0.01; otherwise there is
  no price and the approach is refused naming the leg (``adjust_no_price``). A stale book (after hours) keeps its
  closing LTP. A draft leg's planned entry in the builder (``ofo.outcome.planned_entry``) is NOT this rule.
- Answer states of the chain row a NEW leg lands on: listed + tradable + low-OI stated not blocked -> build; not listed
  -> refused (landing rule); not tradable -> refused; low-OI stated blocked -> refused; low-OI unknown -> a warning on
  the leg (AC-8), not a refusal; no price -> refused. A CLOSING trade needs only a price (exits are always allowed).
- Trade order: BUY trades first, then SELL (the playbook guard "buy legs first"), each group in leg order.
- The builder does not apply the playbook's adjustment limit (S-11) or the data-state hold: those are filters of the
  caller (REQ-157), so every approach is built whenever its own legs allow it.
- Exit and reduce (ADR-238): A-24 (take profit) and A-35 (time exit) close every open leg through the SAME code path as
  A-31 (``_close_all``). A-25 closes ``partial_close_percent`` % of EVERY leg's lots; refused naming the first leg
  (position order) whose share is not a whole number of lots (never rounded). A-26 buys back the untested short only
  when (entry - price) x 100 >= ``untested_decay_percent`` x entry (exact; entry <= 0 is refused, no division); its wing
  stays. A-27 buys back every short whose planned price passes T-09's own comparison against T-09's threshold of the
  current stage; A-35 is built on expiry day from the playbook's ``time_exit``. Their playbook inputs come from the
  CALLER as :class:`ExitInputs` (never a clock or a global): no T-09 -> A-27 refused ("no limit"); no ``time_exit``
  -> A-35 refused; no check time -> A-35 refused as before the time (fail closed). A short with no price: refused
  naming the leg, as every approach.
- Rolls (ADR-239): A-02 moves ONLY the tested short out by the roll distance above (``roll_distance``, the one rule);
  its wing stays, so the spread narrows; a new short at or beyond its wing is refused naming both strikes. A-04 closes
  the tested spread and opens it in the NEXT expiry the chain carries (the first later expiry of the rows passed in):
  the short by the same ``roll_distance`` read on THAT expiry's rows only, the wing at the old width; no later expiry
  in the chain -> refused naming the position's expiry; a later expiry with no priced row -> refused naming it.
  Every roll passes ``guard_debit`` (ADR-230).
- Take profit (ADR-238 (6)): A-24 and A-25 are refused when the whole trade (``Position.booked`` plus every open leg
  at its planned exit price, ``adjust_money.pnl_now``) is not in profit (``adjust_money.in_profit``: above zero);
  booked P&L not known -> refused (fail closed). A-24 prices (and names an unpriced leg) first, as A-31; A-25 checks
  the profit before its whole-lots rule.
"""
from __future__ import annotations

import datetime
import enum
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Final, cast

from ofo.adjustment import liquidity
from ofo.checks.outcome import Met
from ofo.checks.pnl_percent import pnl_percent
from ofo.checks.time_of_day import time_exit_due
from ofo.engine import adjust_money
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.model import live_book
from ofo.errors import LegValue, UserFacingError, render
from ofo.errors.explanations import (
    BUILT_APPROACH_NAMES,
    EXIT_REDUCE_BUILT,
    ROLL_BUILT,
)
from ofo.instruments.catalogue import SUPPORTED_UNDERLYINGS, Catalogue
from ofo.instruments.models import Contract
from ofo.marketdata.forward import mid_price
from ofo.money import PAISE
from ofo.rules.inputs import DataHealth
from ofo.strategy import leg_edit
from ofo.strategy.leg_edit import EditLeg, LegEditRefused, Listing

APPROACH_IDS = ("A-36", "A-01", "A-05", "A-29", "A-28", "A-11", "A-31", *EXIT_REDUCE_BUILT, *ROLL_BUILT)
NO_CHANGE = APPROACH_IDS[0]  # A-36 "No change": always compared, always the first column (REQ-156 AC-1, AC-4)
NAMES = dict(BUILT_APPROACH_NAMES)  # one home: the same table the ApproachLabel slot validates on
KINDS = {"A-36": "none", "A-01": "roll", "A-05": "roll", "A-29": "reduce", "A-28": "close_part", "A-11": "convert",
         "A-31": "exit", "A-24": "exit", "A-25": "reduce", "A-26": "close_part", "A-27": "close_part", "A-35": "exit",
         "A-02": "roll", "A-04": "roll"}
_CLOSE_ALL = frozenset({"A-31", "A-24", "A-35"})  # ADR-238 (1), (5): one builder for every close-all
_HUNDRED = Decimal(100)
CALL, PUT = "call", "put"
#: ADR-361 (6): the two sold sides are exactly equally near the index, so neither is picked
BOTH_SIDES: Final = "both"
#: the one-side approaches: these act on the tested side, these on the untested one
_ON_TESTED: Final = frozenset({"A-05", "A-02", "A-04", "A-28", "A-29"})
_ON_UNTESTED: Final = frozenset({"A-01", "A-26"})
_OPPOSITE = {"BUY": "SELL", "SELL": "BUY"}


@dataclass(frozen=True)
class AlertLines:
    """None in a field = that alert is off or has no value at this stage."""

    percent: Decimal | None = None  # T-01
    points: Decimal | None = None  # T-01b
    delta: Decimal | None = None  # T-03

    def clear_distance(self, strike: Decimal, spot: Decimal) -> bool:
        """True when ``strike`` is outside both distance alerts (strictly: the alert fires at its own value)."""
        gap = abs(strike - spot)
        if self.percent is not None and gap * 100 <= self.percent * spot:
            return False
        return self.points is None or gap > self.points

    def clear_delta(self, delta: Decimal | None) -> bool:
        """True when a short of this delta would not set off the delta alert; no delta known -> True (not judged)."""
        return self.delta is None or delta is None or abs(delta) < self.delta


NO_ALERT_LINES = AlertLines()


def strictest(a: AlertLines, b: AlertLines) -> AlertLines:
    """The lines a strike must clear when both apply: the wider distances and the lower delta."""
    def pick(fn: Callable, x: Decimal | None, y: Decimal | None) -> Decimal | None:
        return y if x is None else x if y is None else fn(x, y)
    return AlertLines(pick(max, a.percent, b.percent), pick(max, a.points, b.points), pick(min, a.delta, b.delta))


def _level(value: Decimal, rounding: str) -> Decimal:
    """An alert's level as a message states it: never below zero, at most four decimals."""
    shown = max(value, Decimal(0))
    exponent = shown.as_tuple().exponent
    return shown if not isinstance(exponent, int) or exponent >= -4 else shown.quantize(  # noqa: PLR2004
        Decimal("0.0001"), rounding).normalize()


def _alerts_set_off(lines: AlertLines, row: ChainRow, spot: Decimal) -> list[tuple[str, Decimal]]:
    """The warning and level of every alert a short at ``row`` would set off, by ``AlertLines``' own two tests."""
    out: list[tuple[str, Decimal]] = []
    percent = AlertLines(percent=lines.percent)
    if lines.percent is not None and not percent.clear_distance(row.strike, spot):
        out.append(("adjust_roll_cleared_alert", _level(lines.percent, ROUND_CEILING)))
    if lines.points is not None and not AlertLines(points=lines.points).clear_distance(row.strike, spot):
        out.append(("adjust_roll_cleared_points_alert", _level(lines.points, ROUND_CEILING)))
    if lines.delta is not None and not lines.clear_delta(row.delta):
        out.append(("adjust_roll_cleared_delta_alert", _level(lines.delta, ROUND_FLOOR)))
    return out


@dataclass(frozen=True)
class Config:
    """A user's approach preferences (REQ-168 AC-1), built by ``ofo.adjustment.preferences.from_values``."""

    target_short_delta: Mapping[str, Decimal]
    roll_points_without_delta: Mapping[str, Decimal]
    iron_fly_min_days_left: int
    reduce_divisor: int
    partial_close_percent: int  # ADR-238 (2): A-25 closes this % of every leg's lots
    untested_decay_percent: int  # ADR-238 (3): A-26 needs the untested short this % below its entry
    #: ADR-243: the roll basis in force for THIS strategy (``ofo_app.adjustment_check.roll_basis_of``, through the
    #: three-layer resolver). None = NOT RESOLVED: every roll is refused (``adjust_roll_basis_unreadable``), never the
    #: target delta silently. A caller with no strategy passes ``NO_STRATEGY_BASIS`` explicitly; every production path
    #: sets it through ``ofo_app.routes.adjustment.priced_approach`` / ``with_basis`` (required ``roll_basis``)
    roll_basis: RollBasis | None = None
    #: ADR-331 (1): the "distance from the market" basis, percent of spot by expiry kind
    roll_percent_from_market: Mapping[str, Decimal] = field(default_factory=dict)
    #: ADR-331 (5): the user's own alert lines in force, by the expiry a roll opens; an expiry absent = none on. The
    #: app sets it in ``priced_approach`` (required ``alerts``)
    alerts: Mapping[datetime.date, AlertLines] = field(default_factory=dict)
    #: the "alert distance with no playbook" preference (percent)
    near_level_percent: Decimal | None = None


#: ADR-243 roll basis codes; the registry setting ``adjustments.roll_basis`` stores them as 1 / 2 (``BASIS_CODES``)
ROLL_TARGET_DELTA: Final = "target_delta"
ROLL_ENTRY_DISTANCE: Final = "entry_distance"
ROLL_MARKET_PERCENT: Final = "market_percent"  # ADR-331 (1): a percent distance from spot
BASIS_CODES: Final = {Decimal(1): ROLL_TARGET_DELTA, Decimal(2): ROLL_ENTRY_DISTANCE,
                      Decimal(3): ROLL_MARKET_PERCENT}


@dataclass(frozen=True)
class RollBasis:
    """The roll basis in force for one strategy (ADR-243). Answer states:
    - ``code`` target_delta -> today's rule (``roll_distance``), unchanged;
    - ``code`` entry_distance + the side's STORED entry distance (``call_distance`` / ``put_distance``, written once
      at the strategy's first fill, ``entry_facts_of``) -> keep widths, re-place the short at that distance from spot,
      snapped to the nearest listed strike of its type and expiry (a tie goes to the strike farther from spot). Never
      the current strike's distance: after a second roll it would inflate (353 -> 603);
    - ``code`` entry_distance, the side's distance None (no entry facts stored, unreadable, or no short on that side
      at entry) -> every roll of that side refused (``adjust_roll_entry_spot_unknown``), never the target delta;
    - ``reason`` set (a settings layer that exists but could not be read) -> every roll refused
      (``adjust_roll_basis_unreadable``), never a default.
    ``source`` = where the basis came from (``ofo.settings.layers`` codes strategy / user / default)."""

    code: str | None
    source: str | None
    entry_spot: Decimal | None = None
    reason: str | None = None  # a resolver reason code (logs; the refusal is the catalogue's)
    call_distance: Decimal | None = None  # entry short call strike - entry spot (stored at the first fill)
    put_distance: Decimal | None = None  # entry spot - entry short put strike (stored at the first fill)


#: the explicit basis of a caller that has no strategy (a pure what-if, a domain test): today's target-delta rule,
#: no source. Production paths never use it: they resolve the strategy's basis (``adjustment_check.roll_basis_of``)
NO_STRATEGY_BASIS: Final = RollBasis(ROLL_TARGET_DELTA, None)


@dataclass(frozen=True)
class EntryFacts:
    """A strategy's facts at its FIRST fill (ADR-243): the spot then and each side's short distance from it. Written
    once, never rewritten; a side with no short at entry has None."""

    entry_spot: Decimal
    call_distance: Decimal | None
    put_distance: Decimal | None
    #: the ATM IV at entry (ADR-270 (1), migration 0046); None = not known at entry
    entry_atm_iv: Decimal | None = None
    #: when the facts were stored (the first fill, DB clock); the F-71 entry baseline's clock (issue 65). Not compared
    at: datetime.datetime | None = field(default=None, compare=False)


def entry_facts_of(spot: Decimal, shorts: Sequence[tuple[str, Decimal]]) -> EntryFacts:
    """The entry facts from the spot at the first fill and the SOLD legs of that fill (type, strike): the call side's
    short is the lowest sold call (the one nearest spot), the put side's the highest sold put. Distances are signed
    (call: strike - spot; put: spot - strike), so an in-the-money short gives a negative distance."""
    calls = [k for t, k in shorts if t == "CE"]
    puts = [k for t, k in shorts if t == "PE"]
    return EntryFacts(spot, min(calls) - spot if calls else None, spot - max(puts) if puts else None)


class ExpiryMode(enum.Enum):
    """ADR-360: by which expiry a sold leg is judged."""

    EACH_LEG = "each_leg"  # its own (the default)
    FIRST_EXPIRY = "first_expiry"  # the whole trade from its first expiry (the reading before ADR-360)


def judged_expiry(leg_expiry: datetime.date | None, first: datetime.date | None,
                  mode: ExpiryMode = ExpiryMode.EACH_LEG) -> datetime.date | None:
    """ADR-360: the ONE answer to "by which expiry is this sold leg judged?". ``first`` = the trade's first (nearest)
    expiry, which also stands for a leg that states none."""
    return first if mode is ExpiryMode.FIRST_EXPIRY or leg_expiry is None else leg_expiry


def stage_expiry(legs: Sequence[PositionLeg], mode: ExpiryMode = ExpiryMode.EACH_LEG) -> datetime.date:
    """ADR-360: the expiry whose days left give the WHOLE trade its stage (every whole-trade limit): the nearest SOLD
    leg's, never a bought leg's. No sold leg, or the whole trade judged from its first expiry: the nearest leg's."""
    first = min(x.expiry for x in legs)
    sold = [x.expiry for x in legs if x.side == "SELL"]
    return first if mode is ExpiryMode.FIRST_EXPIRY or not sold else min(sold)


def kind_of_expiry(kinds: Mapping[datetime.date, str] | None, position: Position, expiry: datetime.date,
                   nearest_kind: str) -> str:
    """ADR-360: "weekly" / "monthly" of ``expiry``, "" = not known. ``kinds``: what the market read states per expiry;
    once it states any, a later expiry it does not state is not known, so a monthly leg never reads the weekly numbers.
    The nearest leg's expiry is ``nearest_kind`` (the read's ``expiry_kind`` or the position's own), as before. None
    stated at all: the one stated kind is every expiry's."""
    if expiry == min((x.expiry for x in position.legs), default=None):
        return nearest_kind or (kinds or {}).get(expiry, "")
    return kinds.get(expiry, "") if kinds else nearest_kind


@dataclass(frozen=True)
class ExitInputs:
    """The playbook inputs of A-27 and A-35 (ADR-238 (4), (5)), passed in by the caller (``playbook_eval.exit_inputs``).

    ``t09`` = T-09's threshold of the current stage and its comparison ("le" / "ge"); None = T-09 off, absent or with
    no value this stage. ``time_exit`` = the playbook guard "HH:MM"; None = not set. ``hhmm`` = the check's IST clock
    "HH:MM"; None = not known."""

    t09: tuple[Decimal, str] | None = None
    time_exit: str | None = None
    hhmm: str | None = None
    #: ADR-330 (7): the plan time exit's own day (ISO date); None = expiry day (a blank date, or an old plain "HH:MM")
    time_exit_on: datetime.date | None = None
    #: ADR-360: T-09's threshold of each sold leg's OWN expiry, when the trade's sold legs are not all on the
    #: nearest one; an expiry not listed here reads ``t09``
    t09_by_expiry: tuple[tuple[datetime.date, tuple[Decimal, str] | None], ...] = ()
    #: ADR-361: the user's close-within % of the expiry-day close rule; None = no such rule
    close_within_pct: Decimal | None = None
    expiry_mode: ExpiryMode = ExpiryMode.EACH_LEG
    #: ADR-358 "Stay quiet": A-35 is not offered for a dated time exit whose day passed (ADR-351 otherwise offers it)
    missed_exit_quiet: bool = False


@dataclass(frozen=True)
class ChainRow:
    strike: Decimal
    type: str  # CE / PE
    expiry: datetime.date
    tradingsymbol: str
    ltp: Decimal | None = None
    bid: Decimal | None = None
    ask: Decimal | None = None
    delta: Decimal | None = None
    listed: bool = True
    tradable: bool = True
    low_oi_state: str = "stated"  # stated / unknown
    low_oi_blocked: bool | None = False
    oi: int | None = None  # open interest; None = no source gave it (F-78), read by liquidity.evaluate_strike
    health: DataHealth | None = None  # the quote's health (ADR-241: mid only on an AVAILABLE book); None = not known
    lot: int = field(kw_only=True)  # THIS contract's own lot size: two expiries can carry two (75 and 65)


@dataclass(frozen=True)
class PositionLeg:
    side: str  # BUY / SELL
    type: str  # CE / PE
    strike: Decimal
    expiry: datetime.date
    lots: int
    entry: Decimal
    tradingsymbol: str
    #: THIS contract's own lot size, required: a position has no lot size of its own (its expiries can carry two)
    lot: int = field(kw_only=True)

    @property
    def units(self) -> int:
        """The leg's quantity in units: its lots x its own lot size. The one place the product is formed."""
        return self.lots * self.lot


@dataclass(frozen=True)
class Position:
    underlying: str
    expiry_kind: str  # weekly / monthly
    today: datetime.date
    legs: tuple[PositionLeg, ...]
    booked: Decimal | None = None  # the P&L already booked (ADR-238 (6)); None = not known
    #: ADR-360 (6): expiry -> weekly / monthly ("" = not known), read through ``kind_of_expiry``
    expiry_kinds: Mapping[datetime.date, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Trade:
    """A planned trade of an approach, shown for decision support; never sent from here (ADR-003)."""

    action: str
    type: str
    strike: Decimal
    expiry: datetime.date
    lots: int
    quantity: int
    price: Decimal
    tradingsymbol: str


@dataclass(frozen=True)
class ClosedLeg:
    side: str
    type: str
    strike: Decimal
    expiry: datetime.date
    lots: int
    quantity: int
    entry: Decimal
    exit: Decimal
    tradingsymbol: str


@dataclass(frozen=True)
class ApproachLegs:
    id: str
    name: str
    kind: str
    side: str  # call / put / both / none
    trades: tuple[Trade, ...] = ()
    after: tuple[PositionLeg, ...] = ()
    closed: tuple[ClosedLeg, ...] = ()
    refusal: str | None = None
    warnings: tuple[str, ...] = ()
    step_basis: str | None = None  # "delta" / "points" (rolls only)
    step_value: Decimal | None = None  # the target delta, the points moved, or the entry distance in points
    #: ADR-243: where the roll basis came from (strategy / user / default); None when no basis was read or no roll
    basis_source: str | None = None
    #: the refusal and warnings as catalogue messages, for the API door (``refusal`` / ``warnings`` hold their text)
    refusal_message: UserFacingError | None = None
    warning_messages: tuple[UserFacingError, ...] = ()
    #: (expiry, type, strike) of every contract this build needed and found no price / no delta for (the caller's ONE
    #: second pass holds them, GC-IC1 round 3); empty when none
    unpriced: tuple[tuple[datetime.date, str, Decimal], ...] = ()
    #: D-25 (ADR-294 (4)): A-24 / A-25 only: the whole trade's P&L BEFORE charges at the planned exit prices, the figure
    #: the "in profit" test compared (the engine's ``pnl_now``); None for every other approach
    whole_before_charges: Decimal | None = None


class _Refused(Exception):
    def __init__(self, message: UserFacingError) -> None:
        super().__init__(message.what_happened)
        self.reason = message.what_happened
        self.message = message


def _refusal(template: str, **slots: object) -> _Refused:
    """A refusal whose text is the catalogue template's (``render``), never a sentence of this module."""
    return _Refused(render(template, **slots))


@dataclass(frozen=True)
class _Condor:
    index: Mapping[tuple[str, str], int]  # (side, "short"/"wing") -> leg index


def is_no_change(built: ApproachLegs) -> bool:
    """The "No change" approach (A-36), whose After is the current legs."""
    return built.id == NO_CHANGE


def planned_price(row: ChainRow | None) -> Decimal | None:
    """ADR-241: the bid-ask mid when the row's book is live (``live_book``, the ADR-172 rule ``iv_price`` uses, health
    gate included; ``forward.mid_price``, half-even), else a positive LTP, half-up to 0.01; else None (no fake
    price, no model price, ADR-020 Q185)."""
    if row is None:
        return None
    if live_book(row.bid, row.ask, row.health):
        return mid_price(row.bid, row.ask)  # type: ignore[arg-type]  # the ONE mid (half-even), as iv_price uses
    if row.ltp is not None and row.ltp > 0:
        return row.ltp.quantize(PAISE, rounding=ROUND_HALF_UP)
    return None


def listing_from_chain(underlying: str, chain: Sequence[ChainRow], today: datetime.date,
                       tick: Decimal = Decimal("0.05")) -> Listing:
    """The leg_edit Listing of the strikes the chain marks listed (the route passes the instrument file's own)."""
    cat = Catalogue()
    seg = SUPPORTED_UNDERLYINGS[underlying]
    cat.load([Contract(seg, n + 1, underlying, r.expiry, r.strike, tick, r.lot, r.type)
              for n, r in enumerate(chain) if r.listed])
    return Listing(cat, today)


def _condor(legs: Sequence[PositionLeg]) -> _Condor | None:
    if len(legs) != 4 or len({x.expiry for x in legs}) != 1:  # noqa: PLR2004 - an iron condor has 4 legs
        return None
    return _shaped(legs)


def _shaped(legs: Sequence[PositionLeg]) -> _Condor | None:
    """The four legs as a condor's shorts and wings by strike, whatever their expiries; None when they are not one."""
    found = _Condor({(CALL if x.type == "CE" else PUT, "short" if x.side == "SELL" else "wing"): i
                     for i, x in enumerate(legs)})
    if len(found.index) != 4:  # noqa: PLR2004
        return None
    cs, cw = legs[found.index[(CALL, "short")]], legs[found.index[(CALL, "wing")]]
    ps, pw = legs[found.index[(PUT, "short")]], legs[found.index[(PUT, "wing")]]
    if not (cw.strike > cs.strike and pw.strike < ps.strike and ps.strike <= cs.strike):
        return None
    return found


def _expiring_side(position: Position, spot: Decimal,
                   close_within_pct: Decimal | None) -> tuple[tuple[str, ...], _Condor] | None:
    """ADR-361: on expiry day, a condor whose other side expires later -> the sides that may be closed and its legs.
    None = not that trade. The side expiring today is offered when it is in danger: its sold leg within
    ``close_within_pct`` of the index (the user's own close-within limit, the one the expiry-day alert reads) or the
    nearer side. Both sides equally near -> BOTH are returned, never one of them. Refused when a sold leg and its cover
    do not share an expiry (the pair would be a guess), or when the expiring side is not in danger."""
    legs = position.legs
    expiries = {x.expiry for x in legs}
    if len(legs) != 4 or len(expiries) != 2 or not is_expiry_day(position.today, min(expiries)):  # noqa: PLR2004
        return None
    found = _shaped(legs)
    if found is None:
        return None
    pair = {s: (legs[found.index[(s, "short")]], legs[found.index[(s, "wing")]]) for s in (CALL, PUT)}
    if any(short.expiry != wing.expiry for short, wing in pair.values()):
        raise _refusal("adjust_close_side_pair_unknown")
    nearer = nearer_side(pair[CALL][0].strike, pair[PUT][0].strike, spot)
    if nearer == BOTH_SIDES:
        return (CALL, PUT), found
    side = next(s for s in (CALL, PUT) if is_expiry_day(position.today, pair[s][0].expiry))
    near = close_within_pct is not None and isinstance(
        pnl_percent(abs(pair[side][0].strike - spot) * 100, spot, close_within_pct, "le"), Met)
    if not near and nearer != side:
        raise _refusal("adjust_close_side_far_is_nearer")
    return (side,), found


def nearer_side(call: Decimal, put: Decimal, spot: Decimal) -> str:
    """The side whose sold strike is nearer spot: CALL, PUT, or BOTH_SIDES when they are exactly equally near (ADR-361
    (6): no side is picked). One shared strike (iron fly): the side whose short is in the money (ADR-361 (5)); with the
    index exactly at it, BOTH_SIDES."""
    if call == put and spot != call:
        return PUT if spot < put else CALL
    to_call, to_put = abs(call - spot), abs(spot - put)
    if to_call == to_put:
        return BOTH_SIDES
    return CALL if to_call < to_put else PUT


def tested_side(position: Position, spot: Decimal) -> str | None:
    """``nearer_side`` of an iron condor's two shorts; None when not an iron condor."""
    found = _condor(position.legs)
    if found is None:
        return None
    return nearer_side(position.legs[found.index[(CALL, "short")]].strike,
                       position.legs[found.index[(PUT, "short")]].strike, spot)


def split_variant(approach_id: str) -> tuple[str, str | None]:
    """"A-28.put" -> ("A-28", "put"): the side variant of a one-side approach offered for both sides (ADR-361 (6)); any
    other id -> (itself, None)."""
    base, _, side = approach_id.partition(".")
    return (base, side) if side in (CALL, PUT) and base in _ON_TESTED | _ON_UNTESTED else (approach_id, None)


def side_variants(position: Position, spot: Decimal, approach_id: str,
                  exits: ExitInputs | None = None) -> tuple[str, ...]:
    """The ids to build for ``approach_id``: both side variants when the approach acts on one side and the two sides are
    equally near the index (for A-28 on two expiries: only where ADR-361's close applies), else the approach itself."""
    base = split_variant(approach_id)[0]
    if base not in _ON_TESTED | _ON_UNTESTED:
        return (approach_id,)
    exits = exits or ExitInputs()
    tied = tested_side(position, spot) == BOTH_SIDES
    if not tied and base == "A-28" and _condor(position.legs) is None and exits.expiry_mode is ExpiryMode.EACH_LEG:
        try:
            two = _expiring_side(position, spot, exits.close_within_pct)
        except _Refused:
            two = None
        tied = two is not None and len(two[0]) > 1
    return (f"{base}.{CALL}", f"{base}.{PUT}") if tied else (base,)


class _Builder:
    def __init__(self, position: Position, chain: Sequence[ChainRow], spot: Decimal, config: Config,  # noqa: PLR0913
                 listing: Listing | None, limits: liquidity.Limits | None = None,
                 max_profit: Decimal | None = None) -> None:
        self.p, self.spot, self.cfg = position, spot, config
        self.rows = {(r.expiry, r.type, r.strike): r for r in chain}
        self.chain = chain
        self.listing = listing or listing_from_chain(position.underlying, chain, position.today)
        self.warnings: list[str] = []
        self.warning_messages: list[UserFacingError] = []  # the same warnings as catalogue messages (API door)
        self.basis: tuple[str, Decimal] | None = None
        # the roll moved past its setting's strike to clear an alert: the leg, the last strike refused, its lines
        self.cleared: tuple[PositionLeg, ChainRow, AlertLines] | None = None
        self.limits, self.max_profit = limits, max_profit  # the playbook's saved liquidity limits (ADR-230 (1))
        self.unpriced: list[tuple[datetime.date, str, Decimal]] = []

    def guard_debit(self, trades: Sequence[Trade]) -> None:
        """ADR-230 (1): a roll whose net debit is above the playbook's limit is refused, with the reason."""
        if self.limits is None:
            return
        debit = -adjust_money.trade_credit((t.action, t.price, t.quantity) for t in trades)  # ADR-008: the engine's sum
        verdict = liquidity.check_roll_debit(self.limits, debit, self.max_profit)
        if verdict.reason == "unreadable":
            raise _refusal("adjust_roll_limit_unreadable", debit=debit.quantize(PAISE, rounding=ROUND_HALF_UP))
        if not verdict.allowed:  # the verdict used the exact figures; the message's Money slots take whole paise
            raise _refusal("adjust_roll_debit_over_limit", debit=debit.quantize(PAISE, rounding=ROUND_HALF_UP),
                           limit=verdict.limit.quantize(PAISE, rounding=ROUND_HALF_UP))

    def ref(self, leg: PositionLeg) -> LegValue:
        """The leg as a message names it: its number in the position, side, contract and expiry."""
        number = next(i for i, x in enumerate(self.p.legs)  # a moved leg keeps its old symbol (A-04: a new expiry)
                      if (x.side, x.type) == (leg.side, leg.type)
                      and ((x.expiry == leg.expiry and x.strike == leg.strike) or x.tradingsymbol == leg.tradingsymbol)
                      ) + 1
        engine = Leg(Action(leg.side), Instrument(leg.type), leg.strike, leg.expiry, leg.units,
                     self.p.legs[number - 1].entry, exact_entry=True)
        return LegValue(number, engine, self.p.underlying)

    def kind_of(self, leg: PositionLeg) -> str:
        """ADR-360 (6): weekly / monthly of the expiry ``leg`` is placed on (A-04: the next one); "" = not known."""
        return kind_of_expiry(self.p.expiry_kinds, self.p, leg.expiry, self.p.expiry_kind)

    def price_of(self, leg: PositionLeg) -> Decimal:
        price = planned_price(self.rows.get((leg.expiry, leg.type, leg.strike)))
        if price is None:
            self.unpriced.append((leg.expiry, leg.type, leg.strike))
            raise _refusal("adjust_no_price", leg=self.ref(leg))
        return price

    def _gap(self, short: PositionLeg, row: ChainRow) -> _Refused:
        """A strike of the roll search with no delta: named (as the short moved there), listed for the second pass."""
        self.unpriced.append((row.expiry, row.type, row.strike))
        return _refusal("adjust_no_price", leg=self.ref(replace(short, strike=row.strike)))

    def close(self, leg: PositionLeg, lots: int) -> tuple[Trade, ClosedLeg]:
        price = self.price_of(leg)
        qty = lots * leg.lot
        return (Trade(_OPPOSITE[leg.side], leg.type, leg.strike, leg.expiry, lots, qty, price, leg.tradingsymbol),
                ClosedLeg(leg.side, leg.type, leg.strike, leg.expiry, lots, qty, leg.entry, price, leg.tradingsymbol))

    def open(self, leg: PositionLeg) -> tuple[Trade, PositionLeg]:
        """A new contract: every answer state of its chain row (module docstring). ``leg`` keeps the old leg's
        trading symbol until it lands, so the message can number it."""
        row = self.rows.get((leg.expiry, leg.type, leg.strike))
        if row is None or not row.listed or not row.tradable:  # the landing rule already refused an unlisted strike
            raise _refusal("leg_edit_landing_not_tradable", leg=self.ref(leg))
        if row.low_oi_state == "stated" and row.low_oi_blocked:
            raise _refusal("adjust_low_oi_blocked", leg=self.ref(leg))
        if row.low_oi_state != "stated":
            warning = render("adjust_low_oi_unknown", leg=self.ref(leg))
            self.warnings.append(warning.what_happened)
            self.warning_messages.append(warning)
        price = self.price_of(leg)
        # the lots stay; the quantity follows the NEW contract's lot size (as leg_edit's move of expiry, REQ-076 AC-5)
        new = replace(leg, entry=price, tradingsymbol=row.tradingsymbol, lot=row.lot)
        return Trade(new.side, new.type, new.strike, new.expiry, new.lots, new.units, price, new.tradingsymbol), new

    def edit_legs(self, moved: Mapping[int, datetime.date] | None = None) -> list[EditLeg]:
        """The position as leg_edit reads it; ``moved`` puts a leg on another expiry (A-04) before it lands."""
        moved = moved or {}
        return [EditLeg(Leg(Action(x.side), Instrument(x.type), x.strike, moved.get(i, x.expiry), x.units,
                            x.entry, exact_entry=True), x.lots, x.lots) for i, x in enumerate(self.p.legs)]

    def land(self, targets: Mapping[int, Decimal], expiry: datetime.date | None = None) -> dict[int, Decimal]:
        """REQ-078's one landing rule: refuses (naming the leg) any target strike the listing does not hold.
        ``expiry``: the moved legs land on that expiry's listing (A-04), never the position's."""
        edit = self.edit_legs(dict.fromkeys(targets, expiry) if expiry is not None else None)
        try:
            moved = leg_edit.land(self.listing, self.p.underlying, edit, targets)
        except LegEditRefused as refused:
            # the message is the catalogue's rendered error (leg_edit annotates it as str)
            raise _Refused(cast(UserFacingError, refused.message)) from refused
        return {i: strike for i in targets if (strike := moved.legs[i].leg.strike) is not None}

    def otm(self, row: ChainRow) -> bool:
        """Out of the money: a call strike above spot, a put strike below it (at spot is neither)."""
        return row.strike > self.spot if row.type == "CE" else row.strike < self.spot

    def roll_distance(self, leg: PositionLeg, outward: bool) -> Decimal:
        """How far the short moves (signed points) to the strike the roll basis names, ALWAYS counted from the market
        (ADR-331 (1)), never from the old strike; records the basis used in ``self.basis``. The search reads the rows of
        ``leg.expiry`` only (A-04 passes the leg on the next expiry). Whether that strike is a roll at all (farther
        out, or nearer for a roll in) is ``_moves``, the caller's check."""
        found = self.cfg.roll_basis
        if found is None or found.reason is not None:  # not resolved / unreadable: refused, never the delta silently
            raise _refusal("adjust_roll_basis_unreadable", leg=self.ref(leg))
        if found.code == ROLL_ENTRY_DISTANCE:
            return self.entry_distance(leg, found)
        if found.code == ROLL_MARKET_PERCENT:
            percent = self.cfg.roll_percent_from_market.get(self.kind_of(leg))
            if percent is None:
                raise _refusal("adjust_roll_basis_unreadable", leg=self.ref(leg))
            self.basis = (ROLL_MARKET_PERCENT, percent)
            return self.from_market(leg, self.spot * percent / _HUNDRED)
        if found.code != ROLL_TARGET_DELTA:
            raise _refusal("adjust_roll_basis_unreadable", leg=self.ref(leg))
        return self.target_delta(leg, outward)

    def target_delta(self, leg: PositionLeg, outward: bool) -> Decimal:
        """The default basis: the first out-of-the-money strike from the market at or under the target delta that also
        clears the user's alerts; no delta in the chain -> the points distance from the market."""
        if not self.chain:  # #857: a spot beside an empty chain (a market not connected): no price to roll to, stated
            raise _refusal("adjust_no_price", leg=self.ref(leg))
        up = leg.type == "CE"
        rows = sorted((r for r in self.chain if r.type == leg.type and r.expiry == leg.expiry and self.otm(r)
                       and (outward or (r.strike < leg.strike if up else r.strike > leg.strike))),  # in: short of old
                      key=lambda r: abs(r.strike - self.spot))  # the walk away from the market
        if not any(r.delta is not None for r in rows):
            points = self.cfg.roll_points_without_delta[self.p.underlying]
            self.basis = ("points", points)
            return self.from_market(leg, points)
        target = self.cfg.target_short_delta.get(self.kind_of(leg))  # #857: unknown kind: a refusal, no KeyError
        if target is None:
            raise _refusal("adjust_roll_basis_unreadable", leg=self.ref(leg))
        self.basis = ("delta", target)
        lines = self.lines(leg)
        fits = [i for i, r in enumerate(rows) if r.delta is not None and abs(r.delta) <= target]  # |delta| (puts < 0)
        at = next((i for i in fits if lines.clear_distance(rows[i].strike, self.spot)
                   and lines.clear_delta(rows[i].delta)), None)
        if at is not None and at != fits[0]:  # the setting's own strike is inside the user's alert: said so
            self.cleared = (leg, rows[fits[fits.index(at) - 1]], lines)
        if at is None:
            gap = next((r for r in rows if r.delta is None), None)
            if gap is not None:  # an unquoted strike might have fitted: named, never "no strike"
                raise self._gap(leg, gap)
            raise _refusal("adjust_no_strike_at_delta", leg=self.ref(leg))
        if at and rows[at - 1].delta is None and lines.clear_distance(rows[at - 1].strike, self.spot):  # might fit too
            raise self._gap(leg, rows[at - 1])
        return rows[at].strike - leg.strike

    def lines(self, leg: PositionLeg) -> AlertLines:
        return self.cfg.alerts.get(leg.expiry, NO_ALERT_LINES)

    def from_market(self, leg: PositionLeg, distance: Decimal) -> Decimal:
        """The signed move to the first listed strike of ``leg``'s type and expiry that is out of the money and at
        least ``distance`` points from spot (ADR-331 (1), (2)); none that far -> refused naming the leg."""
        lines = self.lines(leg)
        wanted = [r for r in self.chain if r.listed and r.type == leg.type and r.expiry == leg.expiry
                  and self.otm(r) and abs(r.strike - self.spot) >= distance]
        return self.first_clear(leg, sorted(wanted, key=lambda r: abs(r.strike - self.spot)), lines) - leg.strike

    def first_clear(self, leg: PositionLeg, rows: list[ChainRow], lines: AlertLines) -> Decimal:
        """The first of ``rows`` (walking away from the market) outside the user's alerts. With a delta alert on, a
        strike with no delta in a chain that carries deltas cannot be judged: named, never taken as clear."""
        judged = lines.delta is not None and any(r.delta is not None and self.otm(r) for r in self.chain
                                                 if r.type == leg.type and r.expiry == leg.expiry)
        for at, row in enumerate(rows):
            if not lines.clear_distance(row.strike, self.spot):
                continue
            if judged and row.delta is None and not self.clear_nearer(row, lines):
                raise self._gap(leg, row)
            if lines.clear_delta(row.delta):
                if at:
                    self.cleared = (leg, rows[at - 1], lines)
                return row.strike
        raise _refusal("adjust_no_strike_that_far", leg=self.ref(leg))

    def clear_nearer(self, row: ChainRow, lines: AlertLines) -> bool:
        """A strike nearer the market is already under the delta alert, so ``row``, farther out, is too."""
        gap = abs(row.strike - self.spot)
        return any(r.delta is not None and r.type == row.type and r.expiry == row.expiry and self.otm(r)
                   and abs(r.strike - self.spot) < gap and lines.clear_delta(r.delta) for r in self.chain)

    def entry_distance(self, leg: PositionLeg, basis: RollBasis) -> Decimal:
        """ADR-243 / REQ-046 Q255: the short re-placed at its STORED entry distance from spot (the side's distance at
        the first fill, never the current strike's), snapped to the nearest LISTED out-of-the-money strike of its type
        on ``leg.expiry`` (a tie: the strike farther from spot; ADR-331 (2): never at or through spot); returns the
        signed move. No entry spot -> refused naming the leg (fail closed, never the delta rule)."""
        stored = basis.call_distance if leg.type == "CE" else basis.put_distance
        if stored is None:
            raise _refusal("adjust_roll_entry_spot_unknown", leg=self.ref(leg))
        distance = stored if leg.type == "CE" else -stored  # signed: a put sits below spot
        target = self.spot + distance
        strikes = sorted({r.strike for r in self.chain if r.listed and r.type == leg.type and r.expiry == leg.expiry
                          and self.otm(r)})
        if not strikes:
            raise _refusal("leg_edit_landing_not_tradable", leg=self.ref(leg))
        snapped = min(strikes, key=lambda k: (abs(k - target), -abs(k - self.spot)))
        lines = self.lines(leg)
        rows = {r.strike: r for r in self.chain if r.listed and r.type == leg.type and r.expiry == leg.expiry}
        outward = sorted((k for k in strikes if abs(k - self.spot) >= abs(snapped - self.spot)),
                         key=lambda k: abs(k - self.spot))
        snapped = self.first_clear(leg, [rows[k] for k in outward], lines)
        self.basis = (ROLL_ENTRY_DISTANCE, abs(distance))
        return snapped - leg.strike

    def note_cleared(self, new: Decimal) -> None:
        """Every suggestion names the setting that shaped it: say when the user's own alert moved the strike."""
        if self.cleared is None:
            return
        leg, refused, lines = self.cleared
        ref = self.ref(self.p.legs[self._index(leg)])
        for name, alert in _alerts_set_off(lines, refused, self.spot):  # each one named, with its level
            warning = render(name, leg=ref, strikes=(new,), alert=alert)
            self.warnings.append(warning.what_happened)
            self.warning_messages.append(warning)

    def _index(self, leg: PositionLeg) -> int:
        return next(i for i, x in enumerate(self.p.legs) if (x.side, x.type) == (leg.side, leg.type))

    def _moves(self, short: PositionLeg, new: Decimal, outward: bool) -> None:
        """A roll must really move the short (issue 708): out means farther up for a call and down for a put, in means
        the other way. The strike the setting names being no further that way -> refused naming it."""
        up = (short.type == "CE") == outward
        if not (new > short.strike if up else new < short.strike):
            raise _refusal("adjust_roll_setting_not_beyond" if outward else "adjust_roll_setting_not_inside",
                           leg=self.ref(short), strikes=(new,))

    def roll(self, found: _Condor, side: str, outward: bool) -> tuple[list[Trade], list[PositionLeg],
                                                                        list[ClosedLeg]]:
        si, wi = found.index[(side, "short")], found.index[(side, "wing")]
        short = self.p.legs[si]
        distance = self.roll_distance(short, outward)
        self._moves(short, short.strike + distance, outward)
        self.note_cleared(short.strike + distance)
        landed = self.land({si: short.strike + distance, wi: self.p.legs[wi].strike + distance})
        if not outward:
            other = self.p.legs[found.index[(CALL if side == PUT else PUT, "short")]].strike
            new = landed[si]
            if (side == PUT and new > other) or (side == CALL and new < other):
                raise _refusal("adjust_roll_would_cross", leg=self.ref(short), strikes=(new,), other=(other,))
        rolled = self.replace(landed)
        self.guard_debit(rolled[0])
        return rolled

    def roll_short(self, found: _Condor, side: str) -> tuple[list[Trade], list[PositionLeg], list[ClosedLeg]]:
        """A-02 (ADR-239 (1)): only the tested short moves out; its wing stays; at or beyond the wing is refused."""
        si, wi = found.index[(side, "short")], found.index[(side, "wing")]
        short, wing = self.p.legs[si], self.p.legs[wi]
        new = short.strike + self.roll_distance(short, outward=True)
        self._moves(short, new, outward=True)
        self.note_cleared(new)
        if (new >= wing.strike) if short.type == "CE" else (new <= wing.strike):
            raise _refusal("adjust_roll_short_past_wing", leg=self.ref(short), strikes=(new,), wing=(wing.strike,))
        rolled = self.replace(self.land({si: new}))
        self.guard_debit(rolled[0])
        return rolled

    def roll_out(self, found: _Condor, side: str) -> tuple[list[Trade], list[PositionLeg], list[ClosedLeg]]:
        """A-04 (ADR-239 (2)): the tested spread closed and opened on the NEXT expiry the chain carries, the short by
        ``roll_distance`` read on that expiry's rows, the wing at the old width."""
        si, wi = found.index[(side, "short")], found.index[(side, "wing")]
        short, wing = self.p.legs[si], self.p.legs[wi]
        later = sorted({r.expiry for r in self.chain if r.expiry > short.expiry})
        if not later:
            raise _refusal("adjust_roll_out_no_next_expiry", expiry=short.expiry)
        nxt = later[0]
        if not any(planned_price(r) is not None for r in self.chain if r.expiry == nxt):
            raise _refusal("adjust_roll_out_no_prices", expiry=nxt)
        distance = self.roll_distance(replace(short, expiry=nxt), outward=True)
        self.note_cleared(short.strike + distance)
        landed = self.land({si: short.strike + distance, wi: wing.strike + distance}, nxt)
        rolled = self.replace(landed, nxt)
        self.guard_debit(rolled[0])
        return rolled

    def replace(self, landed: Mapping[int, Decimal], expiry: datetime.date | None = None) -> tuple[
            list[Trade], list[PositionLeg], list[ClosedLeg]]:
        """Close each landed leg and open it at its new strike (and ``expiry``, A-04; None: the same expiry)."""
        trades, after, closed = [], [], []
        for i, leg in enumerate(self.p.legs):
            if i in landed and (landed[i] != leg.strike or (expiry is not None and expiry != leg.expiry)):
                close_trade, booked = self.close(leg, leg.lots)
                open_trade, new = self.open(replace(leg, strike=landed[i], expiry=expiry or leg.expiry))
                trades += [close_trade, open_trade]
                closed.append(booked)
                after.append(new)
            else:
                after.append(leg)
        return trades, after, closed


def _close_side(b: _Builder, legs: Sequence[PositionLeg], found: _Condor, side: str) -> tuple[
        list[Trade], list[ClosedLeg], list[PositionLeg]]:
    """A-28: one side's sold leg and its wing closed (buy trades are placed first, :func:`_ordered`)."""
    gone = {found.index[(side, "short")], found.index[(side, "wing")]}
    pairs = [b.close(legs[i], legs[i].lots) for i in sorted(gone)]
    return [t for t, _ in pairs], [c for _, c in pairs], [x for i, x in enumerate(legs) if i not in gone]


def _close_all(b: _Builder, legs: Sequence[PositionLeg]) -> tuple[list[Trade], list[ClosedLeg], list[PositionLeg]]:
    """A-31, A-24 and A-35 (ADR-238 (1), (5)): every open leg closed at its planned price; nothing stays open."""
    pairs = [b.close(x, x.lots) for x in legs]
    return [t for t, _ in pairs], [c for _, c in pairs], []


def _take_profit_guard(b: _Builder, legs: Sequence[PositionLeg]) -> Decimal:
    """ADR-238 (6): A-24 / A-25 only when the whole trade is in profit at the planned exit prices (the engine sums
    and compares, ADR-008); booked unknown -> refused. Returns the figure it compared (before charges, ADR-294 (4))."""
    if b.p.booked is None:
        raise _refusal("adjust_take_profit_booked_unknown")
    pnl = adjust_money.pnl_now(b.p.booked, [(x.side, x.entry, b.price_of(x), x.units) for x in legs])
    if not adjust_money.in_profit(pnl):
        raise _refusal("adjust_take_profit_not_in_profit")
    return pnl


def _partial(b: _Builder, legs: Sequence[PositionLeg], percent: int) -> tuple[list[Trade], list[ClosedLeg],
                                                                               list[PositionLeg]]:
    """A-25 (ADR-238 (2)): ``percent`` % of every leg's lots, refused naming the first leg whose share is fractional."""
    trades, closed, after = [], [], []
    for x in legs:
        share = Decimal(x.lots) * percent / _HUNDRED
        if share != share.to_integral_value() or share <= 0:
            raise _refusal("adjust_partial_not_whole_lots", leg=b.ref(x), lots=x.lots, percent=percent)
        n = int(share)
        t, c = b.close(x, n)
        trades.append(t)
        closed.append(c)
        if x.lots > n:
            after.append(replace(x, lots=x.lots - n))
    return trades, closed, after


def _untested_decayed(b: _Builder, legs: Sequence[PositionLeg], short_at: int, percent: int) -> tuple[
        list[Trade], list[ClosedLeg], list[PositionLeg]]:
    """A-26 (ADR-238 (3)): buy back the untested short (wing stays) when (entry - price) x 100 >= percent x entry."""
    short = legs[short_at]
    price = b.price_of(short)
    if short.entry <= 0:
        raise _refusal("adjust_untested_no_entry", leg=b.ref(short))
    if not adjust_money.fell_at_least_pct(short.entry, price, percent):
        shown = short.entry.quantize(PAISE, rounding=ROUND_HALF_UP)  # shown only; the test used the exact entry
        raise _refusal("adjust_untested_not_decayed", leg=b.ref(short), entry=shown, now=price, percent=percent)
    t, c = b.close(short, short.lots)
    return [t], [c], [x for i, x in enumerate(legs) if i != short_at]


def _cheap_shorts(b: _Builder, legs: Sequence[PositionLeg], exits: ExitInputs) -> tuple[
        list[Trade], list[ClosedLeg], list[PositionLeg]]:
    """A-27 (ADR-238 (4)): buy back every short whose planned price passes T-09's comparison against the threshold of
    that leg's own expiry (ADR-360)."""
    by_expiry = dict(exits.t09_by_expiry)
    limit_of = {i: by_expiry.get(x.expiry, exits.t09) for i, x in enumerate(legs) if x.side == "SELL"}
    stated = [t for t in limit_of.values() if t is not None] if limit_of else [t for t in (exits.t09,) if t is not None]
    if not stated:
        raise _refusal("adjust_buyback_no_limit")
    picked = []
    for i, x in enumerate(legs):
        t09 = limit_of.get(i)
        if t09 is None:
            continue
        limit, cmp = t09
        price = b.price_of(x)
        if (price <= limit) if cmp == "le" else (price >= limit):
            picked.append(i)
    if not picked:
        raise _refusal("adjust_buyback_none_at_limit", limit=stated[0][0].quantize(PAISE, rounding=ROUND_HALF_UP))
    pairs = [b.close(legs[i], legs[i].lots) for i in picked]
    return [t for t, _ in pairs], [c for _, c in pairs], [x for i, x in enumerate(legs) if i not in picked]


def is_expiry_day(today: datetime.date | None, expiry: datetime.date | None) -> bool:
    """ADR-310 (4), ADR-360: the ONE definition of "expiry day": ``today`` is ``expiry``; either unknown -> False.
    ``expiry`` is the one the question is judged by (:func:`judged_expiry` for a sold leg, :func:`expiry_day_of` for
    the trade), no longer always the trade's nearest."""
    return today is not None and expiry is not None and today == expiry


def expiry_day_of(today: datetime.date | None, nearest: datetime.date | None,
                  sold: Sequence[datetime.date],
                  mode: ExpiryMode = ExpiryMode.EACH_LEG) -> datetime.date | None:
    """ADR-360 (changes ADR-310's nearest-leg reading): the expiry a trade-level expiry-day question reads, to be
    asked of :func:`is_expiry_day`. A sold leg's own expiry when one expires ``today``, else the earliest sold leg's
    (the next expiry day to wait for). No sold leg -> ``nearest``, the nearest leg of the trade, as before."""
    judged = [d for d in (judged_expiry(x, nearest, mode) for x in sold) if d is not None]
    if not judged:
        return nearest
    return today if today in judged else min(judged)


def _time_exit_due(position: Position, exits: ExitInputs) -> None:
    """A-35 (ADR-238 (5)): built on expiry day from the playbook's time exit; otherwise refused naming the time."""
    if exits.time_exit is None:
        raise _refusal("adjust_time_exit_not_set")
    if exits.time_exit_on is not None:  # ADR-330 (7): the plan's own day
        due = time_exit_due(position.today, exits.hhmm, exits.time_exit_on, exits.time_exit,
                            tell_missed=not exits.missed_exit_quiet)
    else:
        day = None if not position.legs else expiry_day_of(
            position.today, min(x.expiry for x in position.legs), [x.expiry for x in position.legs if x.side == "SELL"],
            exits.expiry_mode)
        due = is_expiry_day(position.today, day) \
            and time_exit_due(position.today, exits.hhmm, position.today, exits.time_exit, tell_missed=False)
    if not due:
        raise _refusal("adjust_time_exit_not_yet", time=exits.time_exit)


def _ordered(trades: Sequence[Trade]) -> tuple[Trade, ...]:
    return tuple(t for t in trades if t.action == "BUY") + tuple(t for t in trades if t.action == "SELL")


def build_approach(position: Position, chain: Sequence[ChainRow], spot: Decimal, approach_id: str,  # noqa: C901, PLR0912, PLR0913, PLR0915 - one branch per approach
                   config: Config, listing: Listing | None = None, limits: liquidity.Limits | None = None,
                   max_profit: Decimal | None = None, exits: ExitInputs | None = None) -> ApproachLegs:
    """The exact trades, After legs and closed legs of one approach, or its refusal naming the leg (AC-1, AC-8).
    ``limits`` = the playbook's saved liquidity limits (None: not applied); ``max_profit`` = the engine's, for the
    "% of max profit" part of the roll debit limit; ``exits`` = A-27's and A-35's playbook inputs (None: none known,
    so both are refused with the reason). ``approach_id`` may be a side variant ("A-28.put", ``side_variants``): only
    when the sides are equally near; without one such a trade's one-side approach is refused, never built on a side."""
    built_id = approach_id
    approach_id, picked = split_variant(approach_id)
    if approach_id not in APPROACH_IDS:
        raise ValueError(f"unknown approach {approach_id!r}")
    b = _Builder(position, chain, spot, config, listing, limits, max_profit)
    legs = list(position.legs)
    found = _condor(legs)
    exits = exits or ExitInputs()
    tested = tested_side(position, spot)
    two: tuple[tuple[str, ...], _Condor] | None = None
    two_refused: _Refused | None = None
    if approach_id == "A-28" and found is None and exits.expiry_mode is ExpiryMode.EACH_LEG:
        try:
            two = _expiring_side(position, spot, exits.close_within_pct)
        except _Refused as refused:
            two_refused = refused
    tied = tested == BOTH_SIDES or (two is not None and len(two[0]) > 1)
    if picked is not None and not tied:
        raise ValueError(f"{built_id}: the sides are not equally near, so there is no side to pick")
    unpicked = tied and picked is None and approach_id in _ON_TESTED | _ON_UNTESTED
    if tied and picked is not None:  # the side ACTED on was chosen; an "untested" approach leaves the other as tested
        tested = picked if approach_id in _ON_TESTED else (PUT if picked == CALL else CALL)
    untested = None if tested is None else (PUT if tested == CALL else CALL)
    side = {"A-36": "none", "A-31": "both", "A-11": "both", "A-24": "both", "A-25": "both", "A-27": "both",
            "A-35": "both"}.get(approach_id) or \
        ((untested or "none") if approach_id in ("A-01", "A-26") else (tested or "none"))
    if unpicked:
        side = BOTH_SIDES
    trades: list[Trade] = []
    closed: list[ClosedLeg] = []
    after = legs
    whole: Decimal | None = None
    try:
        if unpicked:
            raise _refusal("adjust_sides_equally_near")
        if two_refused is not None:
            raise two_refused
        if approach_id == "A-36":
            pass
        elif approach_id in _CLOSE_ALL:
            if approach_id == "A-35":
                _time_exit_due(position, exits)
            trades, closed, after = _close_all(b, legs)
            if approach_id == "A-24":
                whole = _take_profit_guard(b, legs)
        elif approach_id == "A-25":
            whole = _take_profit_guard(b, legs)
            trades, closed, after = _partial(b, legs, config.partial_close_percent)
        elif approach_id == "A-27":
            trades, closed, after = _cheap_shorts(b, legs, exits)
        elif two is not None:
            side = picked or two[0][0]  # ADR-361: one side, its sold leg and cover together
            trades, closed, after = _close_side(b, legs, two[1], side)
        elif found is None or tested is None or untested is None:
            raise _refusal("adjust_needs_two_spreads")
        elif approach_id == "A-26":
            trades, closed, after = _untested_decayed(b, legs, found.index[(untested, "short")],
                                                      config.untested_decay_percent)
        elif approach_id == "A-05":
            trades, after, closed = b.roll(found, tested, outward=True)
        elif approach_id == "A-02":
            trades, after, closed = b.roll_short(found, tested)
        elif approach_id == "A-04":
            trades, after, closed = b.roll_out(found, tested)
        elif approach_id == "A-01":
            trades, after, closed = b.roll(found, PUT if tested == CALL else CALL, outward=False)
        elif approach_id == "A-28":
            trades, closed, after = _close_side(b, legs, found, tested)
        elif approach_id == "A-29":
            cut = {found.index[(tested, "short")], found.index[(tested, "wing")]}
            short = legs[found.index[(tested, "short")]]
            if min(legs[i].lots for i in cut) < 2:  # noqa: PLR2004 - half of one lot is not a whole lot
                raise _refusal("adjust_reduce_needs_two_lots", leg=b.ref(short))
            if min(legs[i].lots for i in cut) // config.reduce_divisor < 1:  # C11: never a 0-lot trade
                raise _refusal("adjust_reduce_below_one_lot", leg=b.ref(short), divisor=config.reduce_divisor)
            after = []
            for i, x in enumerate(legs):
                if i in cut:
                    n = x.lots // config.reduce_divisor
                    t, c = b.close(x, n)
                    trades.append(t)
                    closed.append(c)
                    after.append(replace(x, lots=x.lots - n))
                else:
                    after.append(x)
        elif approach_id == "A-11":
            days = (legs[0].expiry - position.today).days
            if days < config.iron_fly_min_days_left:
                raise _refusal("adjust_recentre_days_left", need=config.iron_fly_min_days_left, days=max(days, 0))
            grid = set(b.listing.strikes(position.underlying, legs[0].expiry, Instrument.CE)) & \
                set(b.listing.strikes(position.underlying, legs[0].expiry, Instrument.PE))
            if not grid:
                raise _refusal("adjust_no_strike_both_types", expiry=legs[0].expiry)
            atm = min(grid, key=lambda k: (abs(k - spot), -k))
            targets = {}
            for s in (CALL, PUT):
                si, wi = found.index[(s, "short")], found.index[(s, "wing")]
                targets[si] = atm
                targets[wi] = atm + (legs[wi].strike - legs[si].strike)
            trades, after, closed = b.replace(b.land(targets))
            b.guard_debit(trades)  # design decision 15: A-11 is a roll too, so the same ADR-230 (1) debit limit
    except _Refused as refused:
        refusal: str | None = refused.reason
        refusal_message: UserFacingError | None = refused.message
    else:
        refusal = refusal_message = None
    basis, value = b.basis if b.basis is not None else (None, None)
    source = config.roll_basis.source if config.roll_basis is not None and basis is not None else None
    base = ApproachLegs(built_id, NAMES[approach_id], KINDS[approach_id], side, step_basis=basis, step_value=value,
                        basis_source=source)
    base = replace(base, unpriced=tuple(dict.fromkeys(b.unpriced)))
    if refusal is not None:
        return replace(base, refusal=refusal, refusal_message=refusal_message)
    return replace(base, trades=_ordered(trades), after=tuple(after), closed=tuple(closed), warnings=tuple(b.warnings),
                   warning_messages=tuple(b.warning_messages), whole_before_charges=whole)


def applicable_approaches(position: Position, chain: Sequence[ChainRow], spot: Decimal, config: Config,  # noqa: PLR0913
                          listing: Listing | None = None, exits: ExitInputs | None = None) -> list[ApproachLegs]:
    """Every built approach of the iron condor, in ``APPROACH_IDS`` order; a refused one comes back with its reason
    (never dropped silently), every other approach still builds (AC-8)."""
    return [build_approach(position, chain, spot, a, config, listing, exits=exits) for a in APPROACH_IDS]

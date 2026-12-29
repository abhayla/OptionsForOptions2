"""GET /paper/strategies, GET /paper/strategies/{id}, POST /paper/strategies/{id}/orders: the paper book (GC-TP 1b).

Spec basis: REQ-109 AC-1 (typed paper prices), AC-4 ("The one engine derives the net position per contract from the
orders"), AC-5 (a stale or missing price pauses unbooked and total); ADR-207 (paper trading the Sensibull Draft
Portfolio way, Net Positions | Orderbook, screens 274-279); ADR-008 (the browser formats nothing: every money field
goes out as an exact Decimal string beside the server's own text).

- The figures come only from ofo.tracking.orderbook.net_positions over the stored orders (paper_store). This module
  adds no arithmetic of its own. An average that does not divide out evenly is exact in the engine and SHOWN rounded to
  the paisa (``average`` and ``average_text``); booked / unbooked / total are the engine's exact values.
- Prices of open contracts come from the same market context as the tracking routes, through
  ofo_app.tracked_contracts.resolve (a stored contract id reaches a feed key only there). A contract that is not live,
  or whose price is stale or missing, has no unbooked figure, and the strategy's unbooked and total are absent with
  the pause reason (AC-5). Booked is always known.
- POST takes typed prices (AC-1): each must be above 0 and a multiple of 0.05; an exit is priced by the server,
  except on a position held at the user's broker, whose typed exit price is booked (ADR-330 (79)); an exit may not
  exceed the open quantity; only the kinds open, add and exit are accepted from a request (settle and stop are
  server-only). All orders of one call are stored in one transaction (paper_store.place) or none are.
- Answer states: no such strategy or another user's -> 404; a strategy with no orders -> 404 on GET; an empty order
  list, a bad price or kind -> 422 with the reason text.
- This module imports nothing from the order path (tests_app/test_paper_order_door.py walks its import graph).
The user comes from the session (``current_user_ref``), never from the request.
"""
from __future__ import annotations

import dataclasses
import datetime
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from types import SimpleNamespace
from typing import Annotated, Any, Literal, get_args

from fastapi import APIRouter, Depends, Query, Request
from ofo import market_calendar
from ofo.adjustment.approaches import EntryFacts
from ofo.charges import ChargeRates
from ofo.charges.paper_charges import PaperFill, charges_sum, paper_charges
from ofo.charges.round_trip import ChargesNotComputable
from ofo.engine import adjust_history as ah
from ofo.engine.book_totals import book_totals
from ofo.engine.duplicate_leg import paper_duplicate_leg
from ofo.engine.extremes import (
    UNLIMITED,
    ContractTerms,
    ExitRisk,
    ExtremesReason,
    book_breakevens,
    book_extremes,
    book_pnl_at_zero,
    exit_risk,
)
from ofo.engine.extremes_charges import (
    AfterSplit,
    BookAfterCharges,
    after_split,
    book_after_charges,
    expiry_hold,
    max_after_charges,
    open_exit_charges,
    open_round_trip_charges,
    sum_after_charges,
    sum_booked_after,
)
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.position import round_greek_total
from ofo.errors import render
from ofo.errors.explanations import render_explanation, restore_explanation
from ofo.instruments.models import FUTURE_TYPE, is_lot_aligned
from ofo.limits import INTEGER_MAX
from ofo.market_calendar import after_close_before_settlement
from ofo.money import PAISE, shown_price
from ofo.outcome import read_snapshot
from ofo.outcome.price_text import price_text
from ofo.outcome.serialize import breakevens_display
from ofo.outcome.snapshot import forward_strike_ids
from ofo.outcome.whole_trade_words import WholeTradeWords, closed_words, whole_trade_words
from ofo.settings import calc
from ofo.strategy import stored_form as sf
from ofo.strategy.definition import describe_contract, display_contract
from ofo.strategy.no_cover import no_cover_text
from ofo.table.model import display_number
from ofo.timeutil import IST
from ofo.tracking import paper, paper_decay, paper_greeks, stops
from ofo.tracking.closing import open_legs_to_close
from ofo.tracking.orderbook import ClosedLeg, NetPosition, PaperOrder, is_average_price, is_typed_price, net_positions
from ofo.tracking.paper_alert import restore_alert_body, restore_order_reason, settle_history_body
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import SQLAlchemyError

from ofo_app import (
    actionable_alerts,
    alert_title,
    auto_plan,
    expired_legs,
    held_entry_store,
    market_read,
    may_act,
    paper_exit,
    paper_leg_stops,
    paper_limit,
    paper_monitor,
    paper_store,
    paper_trigger_store,
    plan_ending,
    playbook_store,
    position_kind,
    real_action_store,
    request_key,
    tracked_contracts,
    user_preferences_store,
)
from ofo_app import strategy_store as store
from ofo_app.api_models import ApiModel, CatalogueText, Money
from ofo_app.db import get_db, release_connection
from ofo_app.errors import ClosedRoute, Failure, refuse_request
from ofo_app.live_push import POLL_SECONDS, LiveFeed
from ofo_app.order_outcome import guard_paper_outcome  # B2: the unknown-outcome block, every paper order route
from ofo_app.paper_reasons import (
    breakevens_reason_text,
    extremes_reason_text,
    greeks_reason_text,
    no_price_text,
    reason_text,
    unpriced_text,
)
from ofo_app.read_door import NO_TOKEN, read_quotes
from ofo_app.real_action_store import RecordOut
from ofo_app.routes.adjustment import TrackedReader, get_tracked_reader
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.catalogue import get_shown_date
from ofo_app.routes.outcome import (
    AnswerClock,
    MarketContext,
    feed_scope,
    get_answer_clock,
    get_calc_settings,
    get_market_context,
    load_charge_rates,
)
from ofo_app.routes.planned_entry import get_live_feed
from ofo_app.routes.strategies import StrategyRefused, refused_answer
from ofo_app.scenario_guard import guard_paper_order
from ofo_app.strategy_money import strategy_money_view
from ofo_app.underlying import Underlying

_LOG = logging.getLogger(__name__)
_UNREADABLE = may_act.TRIGGER_PRICE_UNREADABLE  # ADR-327 (2)

router = APIRouter(route_class=ClosedRoute)
#: REQ-163 AC-1: a basket naming a suggestion record it may not link (the opportunities routes' own answers)
_LINK_REFUSAL = {playbook_store.SUGGESTION_NOT_FOUND: Failure.NOT_FOUND,
                 playbook_store.SUGGESTION_NOT_OPEN: Failure.CONFLICT}

#: The order kinds a request may carry; settle and stop are written by the server only (ADR-207).
REQUEST_KINDS = ("open", "add", "exit")
RequestKind = Literal["open", "add", "exit"]
BookState = Literal["LIVE", "PAUSED", "NOT_CONNECTED", "EXITED"]
SIGNED_PAISA = "summary_paisa_signed"
#: GC-TP step 3a: the text of a side with no bound (a net short call above every strike); existing catalogue words.
NO_FIXED_LIMIT = "summary_reward_risk_none"
Extreme = Money | Literal["unlimited"] | None


class PaperOrderIn(BaseModel):
    """One typed paper order (REQ-109 AC-1). The price is checked by the route (its own reason text), not here."""
    model_config = ConfigDict(extra="forbid")
    contract_id: int = Field(gt=0, le=INTEGER_MAX)
    side: Literal["BUY", "SELL"]
    quantity: int = Field(gt=0, le=INTEGER_MAX, description="units (lots x lot size)")
    price: Decimal = Field(allow_inf_nan=False)
    kind: RequestKind
    #: #731: on an exit, the signed units (below 0 = short) the screen showed as open on this contract. Another number
    #: under the strategy's lock refuses the basket. Not part of what is ordered: left out of the request key.
    open_units: int | None = Field(default=None, ge=-INTEGER_MAX, le=INTEGER_MAX, exclude=True)


class HeldIn(BaseModel):
    """ADR-292 (2): a position the user already holds at their own broker. ``entry_at`` carries an offset (a naive
    time is refused); ``broker`` is optional free text, trimmed, blank -> None, at most 40 characters, one line.
    """
    model_config = ConfigDict(extra="forbid")
    entry_at: AwareDatetime
    broker: str | None = Field(default=None, max_length=40, pattern=r"^[^\r\n\x0b\x0c\x85\u2028\u2029]*$")

    @field_validator("broker", mode="before")
    @classmethod
    def _trim(cls, value: object) -> object:
        return (value.strip() or None) if isinstance(value, str) else value


class PaperOrdersIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: ADR-292: the first basket only, every order `open`; stored with the basket (one held row, same transaction)
    held: HeldIn | None = None
    orders: list[PaperOrderIn] = Field(min_length=1, max_length=64)
    #: REQ-163 AC-1: the acted-on suggestion records this basket answers (Compare -> Open in builder); each must be
    #: of this strategy and user, acted on and not yet linked, or the whole basket is refused (nothing stored)
    suggestion_ids: list[Annotated[int, Field(gt=0, le=INTEGER_MAX)]] = Field(default_factory=list, max_length=16)
    #: REQ-112 (IC e2e 11): how many legs the prepared basket held; with it the linked records read completed (all
    #: placed) or partly completed (some); without it they stay acted on
    basket_legs: int | None = Field(default=None, gt=0, le=64)
    #: ADR-326 (1) (D-25): the approach this basket was prepared as; a Take profit (A-24, A-25) is refused at an
    #: after-charges loss by the build path that offers it (offered and accepted agree). Other ids: nothing checked
    approach_id: Literal["A-24", "A-25"] | None = None
    #: ADR-330 (28): the user ticked the "prices are not live" line; only then may the save start its rules from the
    #: last index value the app holds. Absent / false: a save without a live index price is refused.
    prices_not_live_confirmed: bool = False
    #: Lane FD2 item 2 (#869, #871; ADR-017): one UUID per Confirm, sent again with every resend of it. A repeat of the
    #: same key (same strategy, same orders) answers the first result and stores nothing (``ofo_app.request_key``).
    client_request_id: uuid.UUID | None = None
    #: ADR-330 (78)(b): the alert whose "Exit the position" opened this exit; an accepted basket with an exit order
    #: answers it "exit" in the same transaction. Not part of what is ordered: left out of the request key's body.
    exit_alert_id: int | None = Field(default=None, gt=0, le=INTEGER_MAX)


class PaperNetOut(ApiModel):
    """One contract's net position (screens 274-279: Lots / Avg / LTP / Booked / Unbooked)."""
    contract_id: int
    contract_text: CatalogueText
    instrument: Literal["CE", "PE", "FUT"]
    strike: Money | None
    expiry: datetime.date
    net_quantity: int  # signed: above 0 long, below 0 short, 0 flat
    lot_size: int  # the catalogue contract's lot size: the Paper tab shows Lots = |net_quantity| / lot_size
    average: Money | None  # rounded to the paisa for display; None when flat
    average_text: CatalogueText | None
    ltp: Money | None  # the live price; None when flat or not live
    ltp_text: CatalogueText | None
    price_state: paper.LegState | None  # None when flat
    price_state_text: CatalogueText | None = None  # ADR-210: the sentence for a contract reason (retired, ...)
    price_at: datetime.datetime | None
    booked: Money
    booked_text: CatalogueText
    unbooked: Money | None  # None (never 0) when open and not live
    unbooked_text: CatalogueText | None
    total: Money | None
    total_text: CatalogueText | None
    no_price_text: CatalogueText | None = None  # ADR-311: "no price" on an open contract with no live price


class PaperClosedOut(ApiModel):
    """D-10 (ADR-207 (2)): one CLOSED lifecycle of a contract (open to flat) with its own entry, exit and booked P&L; a
    contract bought back and opened again has this row AND an open row whose booked starts at 0."""
    contract_id: int
    contract_text: CatalogueText
    instrument: Literal["CE", "PE", "FUT"]
    strike: Money | None
    expiry: datetime.date
    side: Literal["BUY", "SELL"]  # the side that opened it: SELL = a short that was bought back
    quantity: int
    lot_size: int
    lots: int | None  # None when the quantity is not whole lots
    average_entry: Money
    average_entry_text: CatalogueText
    average_exit: Money  # 0.00 for an option that expired worthless (settled)
    average_exit_text: CatalogueText  # "174.73 (avg of 2)" when over more than one exit (N-28, ADR-330 (27))
    exit_fills: int  # how many exit orders the average exit is over; the Orderbook keeps each fill
    booked: Money
    booked_text: CatalogueText
    opened_at: datetime.datetime
    closed_at: datetime.datetime
    #: D-22 / D-71: why it closed when a stop or an expiry settlement closed it (the reason with the index value at that
    #: moment, or the close it settled at); None for an exit the trader made
    reason_text: CatalogueText | None = None


class UnpricedLegOut(ApiModel):
    """ADR-311: an open leg with no live price, named by its contract; ``expired`` says the contract has expired."""
    leg_index: int
    contract_text: CatalogueText
    expired: bool


class UnpricedFields(ApiModel):
    """ADR-311: which open legs have no price. Totals stay paused whenever this is not empty; ``unpriced_text`` is the
    one line naming them (reviewed templates), absent when every open leg has a price."""
    unpriced_legs: list[UnpricedLegOut] = Field(default_factory=list)
    unpriced_text: CatalogueText | None = None
    # D-64: set after the close and before the settlement time while an open leg expires today (server clock, one place)
    after_close_text: CatalogueText | None = None


class PaperOrderOut(ApiModel):
    """One row of the orderbook: time, side, contract text, quantity, price, kind."""
    id: int
    placed_at: datetime.datetime
    side: Literal["BUY", "SELL"]
    contract_id: int
    contract_text: CatalogueText
    quantity: int
    #: ADR-330 (23): quantity in lots, units / the contract's catalogue lot size (as the Net Positions lots); None when
    #: the units are not whole lots or the lot size is not positive. The browser never divides.
    lots: int | None
    price: Money
    price_text: CatalogueText
    kind: Literal["open", "add", "exit", "settle", "stop"]
    #: D-22 / D-71: why a stop or settle order was recorded, with the index value at that moment (the stored reason read
    #: back through its reviewed wording); None for an order with no reason or a reason no wording fits
    reason_text: CatalogueText | None = None


#: Why a Charges figure is absent: no charge rate set could be read, or an order the rate table cannot price (a futures
#: order, an index without a known segment).
ChargesReason = Literal["rates_unavailable", "not_priced"]
RATES_UNAVAILABLE: ChargesReason = "rates_unavailable"
NOT_PRICED: ChargesReason = "not_priced"
PAPER_CHARGES = "paper_charges"
AfterChargesReason = Literal["rates_unavailable", "not_priced", "prices_not_live"]


class PaperFigures(UnpricedFields):
    expired_open: bool = False  # D-40 (ADR-324): an open leg is on an expired contract, whatever the connection state
    state: BookState
    pause_reason: paper.PauseReason | None
    as_of: datetime.datetime | None = None  # REQ-109 AC-5: PAUSED only: oldest known quote time of a contract not live
    booked: Money
    unbooked: Money | None
    total: Money | None
    booked_text: CatalogueText
    unbooked_text: CatalogueText | None
    total_text: CatalogueText | None
    positions: list[PaperNetOut]
    # D-10: every closed lifecycle; booked here + the open positions' booked = booked. A contract that went flat
    # appears in ``positions`` with net 0 AND here, so consumers sum the OPEN positions + closed, never all + closed
    closed: list[PaperClosedOut] = Field(default_factory=list)
    # GC-TP step 8a (REQ-109 AC-10, ADR-207 (7), Sensibull 050): the charges engine's sum over every paper order, BESIDE
    # the P&L above (never subtracted from it); absent with ``charges_reason`` (never 0) when it cannot be computed
    charges: Money | None = None
    charges_text: CatalogueText | None = None
    charges_reason: ChargesReason | None = None
    pause_reason_text: CatalogueText | None = None  # ADR-210: the sentence for ``pause_reason`` / ``charges_reason``
    charges_reason_text: CatalogueText | None = None
    # GC-ICFIX u122/u123 (ADR-263, ADR-008): the total AFTER charges = total - charges paid - estimated charges to close
    # what is open (ofo.engine.extremes_charges.book_after_charges); ``total`` above stays the before-charges figure.
    # Absent, with ``after_charges_reason``, when any part is unknown (never 0).
    total_after: Money | None = None
    total_after_text: CatalogueText | None = None
    charges_paid: Money | None = None
    charges_paid_text: CatalogueText | None = None
    charges_to_close: Money | None = None
    charges_to_close_text: CatalogueText | None = None
    after_charges_reason: AfterChargesReason | None = None
    after_charges_reason_text: CatalogueText | None = None
    # GC-ICFIX u123 (ADR-303): Booked after = booked - ALL charges paid; Unbooked after = open-leg P&L - the estimated
    # charges to close; the two add up to ``total_after`` exactly. Absent with ``after_charges_reason`` (never 0).
    booked_after: Money | None = None
    booked_after_text: CatalogueText | None = None
    booked_after_reason: AfterChargesReason | None = None  # ADR-311: why it is absent (charges paid unknown)
    booked_after_reason_text: CatalogueText | None = None
    unbooked_after: Money | None = None
    unbooked_after_text: CatalogueText | None = None


#: GC-TP R-19b: a figure the list leaves out because the whole strategy is exited (the Paper card says Exited).
EXITED = "exited"
FigureReason = ExtremesReason | Literal["exited"]
GreeksFigureReason = paper.PauseReason | paper_greeks.GreeksReason | Literal["exited"]


class PaperExtremes(ApiModel):
    # GC-TP step 3a (REQ-109 AC-9, Drafts Mode summary 278-279): ofo.engine.extremes; absent with extremes_reason
    profit_left: Extreme
    loss_left: Extreme
    max_profit: Extreme
    max_loss: Extreme
    profit_left_text: CatalogueText | None
    loss_left_text: CatalogueText | None
    max_profit_text: CatalogueText | None
    max_loss_text: CatalogueText | None
    max_profit_at_zero: bool = False  # #692 item 1: max_profit is the value with the index at 0 only
    extremes_reason: FigureReason | None
    extremes_reason_text: CatalogueText | None = None
    # F-94 (ADR-082 (2)): the round-trip charges inside Max Profit / Max Loss, and the sentence that says so
    extremes_charges: Money | None = None
    extremes_charges_text: CatalogueText | None = None
    # #957 (ADR-338 proposed): the plain answers and Reward/Risk of the WHOLE trade, from the Max Profit / Max Loss /
    # breakevens above (booked P&L in, the same charges): the Builder shows these beside those figures
    what_can_i_make: CatalogueText | None = None
    what_can_i_lose: CatalogueText | None = None
    where_do_i_start_losing: CatalogueText | None = None
    reward_risk: Money | None = None
    risk_reward: Money | None = None
    reward_risk_reason: CatalogueText | None = None
    max_profit_note_text: CatalogueText | None = None  # #713 (ADR-346 proposed): why Max Profit is not above zero
    no_cover_text: CatalogueText | None = None  # ADR-364 (5): units with no cover
    # D-10 (ADR-306 (5)): a fully closed book: "Closed: result Rs X." beside (in place of) the two equal maxima
    closed_text: CatalogueText | None = None
    # ADR-330 (57): a fully closed book also says what its plan was and how it ended (None while any leg is open)
    plan_final_text: CatalogueText | None = None
    # ADR-306: Profit left / Loss left after = Max profit / Max loss after - Total after, not capped (ADR-302);
    # ``recover`` = minus Total after when negative. Absent when the book has no after total (see after_charges_reason).
    profit_left_after: Extreme = None
    loss_left_after: Extreme = None
    # ADR-320 (2), D-14: on the trade's expiry day only, Max profit / Profit left "If held to expiry" (paid charges
    # only, as settlement books it); the max_profit / profit_left above are then the "If exited now" pair. Else None.
    max_profit_hold: Extreme = None
    profit_left_hold: Extreme = None
    max_profit_hold_text: CatalogueText | None = None
    profit_left_hold_text: CatalogueText | None = None
    profit_left_after_text: CatalogueText | None = None
    loss_left_after_text: CatalogueText | None = None
    recover: Money | None = None
    recover_text: CatalogueText | None = None


class PaperBreakevens(ApiModel):
    """GC-TP R-19b (Sensibull 090): the at-expiry breakevens, exact; an empty list is a real answer, None is absent."""
    breakevens: list[Money] | None
    breakevens_display: list[CatalogueText] | None
    breakevens_reason: FigureReason | None
    breakevens_reason_text: CatalogueText | None = None  # ADR-211 (5): the sentence beside the dash
    # D-16 (ADR-263): booked P&L and charges are in the levels, or before charges
    breakevens_basis_text: CatalogueText | None = None
    # D-11 / D-16: the levels where the DRAWN curve (booked in, before charges: ADR-167 (1)) crosses zero; the chart's
    # triangles read these, the tiles read ``breakevens`` (after charges, with their basis line)
    breakevens_curve: list[Money] | None = None


class GreekFigures(ApiModel):
    """Position-level Greeks (per unit x quantity x sign), 4 dp, with the table's display text."""
    delta: Money
    gamma: Money
    theta: Money
    vega: Money
    delta_text: CatalogueText
    gamma_text: CatalogueText
    theta_text: CatalogueText
    vega_text: CatalogueText
    # D-12 (ADR-320 (1)): on expiry day, the time value left until the close in rupees, replacing theta on screen
    decay_left_today: Money | None = None
    decay_left_today_text: CatalogueText | None = None


class PaperLegGreeks(GreekFigures):
    contract_id: int


class PaperGreeksOut(ApiModel):
    legs: list[PaperLegGreeks]  # the open contracts, in the positions' order
    net: GreekFigures
    expiry_count: int = 1  # D-63: the distinct expiries the net adds across
    basis_text: CatalogueText | None = None  # D-63: "Greeks are summed across 2 expiries." only when expiry_count > 1


class PaperGreeksBlock(ApiModel):
    greeks: PaperGreeksOut | None
    greeks_reason: GreeksFigureReason | None
    greeks_reason_text: CatalogueText | None = None  # ADR-210: the sentence beside the dash


class HeldEntryOut(ApiModel):
    """ADR-292 (3): a strategy entered "held at my broker": the stated entry time, the broker's name as typed, and the
    moment its rules start (the stored basket-0 fill clock; None when no fill facts were stored)."""
    source: Literal["held_elsewhere"]
    entry_at: datetime.datetime
    broker: CatalogueText | None
    rules_start_at: datetime.datetime | None


def _held_out(row: Any) -> dict | None:
    if row is None:
        return None
    broker = None if row.broker_text is None else sf.shown_broker(row.broker_text)
    return {"source": "held_elsewhere", "entry_at": row.entry_at, "broker": broker,
            "rules_start_at": row.rules_start_at}


#: R9: the page's own request timeout is 10 s (frontend services/api.js); a request that reaches its commit after this
#: many seconds refuses instead of committing late (the user has seen a failure and may press again). FD5 N5: the
#: seconds count from the request's entry (the function's first line), not from after the key lookup.
COMMIT_DEADLINE_S = 8.0
_monotonic = time.monotonic  # the clock the deadline reads (a test replaces it)


async def _stamp_request(request: Request) -> None:
    """RA N5 (Opus review F-1): the first dependency of an order request records its arrival on the deadline's clock, so
    the 8 s counts the dependencies (settings, charge rates, the pool wait) and not only the handler body."""
    request.state.arrived_at = _monotonic()



class CancelledStopOut(ApiModel):
    """Lane FD2 item 1 (F3; ADR-330 (48)): one leg stop the order request cancelled: the leg as the book words it, the
    contract id and the stop's premium level (exact, as text). Read from the transaction that cancelled it."""
    leg: CatalogueText
    contract: int
    level: Money


class AdjustmentBlockOut(ApiModel):
    """D-04 (TR-039): the save door would refuse a next basket holding an order of a kind not in ``allowed_kinds``."""
    message: CatalogueText
    allowed_kinds: list[Literal["exit", "settle", "stop"]]


class PaperBookOut(PaperFigures, PaperExtremes, PaperBreakevens, PaperGreeksBlock):
    """GET /paper/strategies/{id} and the answer of POST .../orders. ``cancelled_stops`` is filled only by the order
    answer (the stops that request cancelled); every other read answers an empty list."""
    strategy_id: int
    name: CatalogueText  # REQ-134: quoted user text
    underlying: Underlying
    answered_at: datetime.datetime
    orders: list[PaperOrderOut]
    status_word: Literal["Draft", "Running", "Completed", "Unknown"]  # ADR-299 (D-28): the same word /strategies says
    held: HeldEntryOut | None = None  # GC-TRACK1 k07
    adjustment_block: AdjustmentBlockOut | None = None  # None: the save door would take a next adjustment
    cancelled_stops: list[CancelledStopOut] = []  # noqa: RUF012 - pydantic copies the default per instance
    # Lane R1 (ADR-330 (73)): the frozen field contract. ``stored_not_sent`` is true ONLY for a real position's stored
    # action (nothing was sent to the broker); ``record`` is the latest record the answer is about (real only).
    position_kind: Literal["paper", "real", "unknown", "none"] | None = None
    position_kind_text: CatalogueText | None = None
    stored_not_sent: Literal[True] | None = None
    record: RecordOut | None = None


class PaperStrategyOut(PaperFigures, PaperExtremes, PaperBreakevens, PaperGreeksBlock):
    strategy_id: int
    name: CatalogueText
    underlying: Underlying
    status_word: Literal["Draft", "Running", "Completed", "Unknown"]  # ADR-299 (D-28): the same word /strategies says
    held: HeldEntryOut | None = None  # GC-TRACK1 k07
    open_count: int  # GC-TP step 4a: positions with a non-zero net quantity ("N of M positions")
    position_count: int
    # Lane R1 (ADR-330 (73)): the frozen field contract on EVERY list row (never missing): the stored tag, the row's one
    # sentence, true for a REAL position (nothing is sent), and the newest stored record. An unreadable kind reads
    # "unknown" (the page then locks Exit and Stops: fail closed).
    position_kind: Literal["paper", "real", "unknown", "none"]
    position_kind_text: CatalogueText | None = None
    stored_not_sent: Literal[True] | None = None
    record: RecordOut | None = None


TotalsReason = paper.PauseReason | paper_decay.DecayReason


class PaperTotalsOut(ApiModel):
    """GC-TP step 4a (screens 050-053 totals strip): the sums over every paper strategy of the user, from the server."""
    total_after: Money | None = None  # GC-ICFIX: sum of every total_after; None (never partial) if one is absent
    total_after_text: CatalogueText | None = None
    charges_paid: Money | None = None  # the sum of every strategy's charges paid; None (never partial) if one absent
    charges_paid_text: CatalogueText | None = None
    charges_to_close: Money | None = None  # the sum of every strategy's estimated charges to close what is open
    charges_to_close_text: CatalogueText | None = None
    after_charges_reason: AfterChargesReason | None = None
    after_charges_reason_text: CatalogueText | None = None
    # GC-ICFIX u123: the sum of every booked_after; None (never partial) if one absent, with its reason
    booked_after: Money | None = None
    booked_after_text: CatalogueText | None = None
    booked_after_reason: AfterChargesReason | None = None
    booked_after_reason_text: CatalogueText | None = None
    unbooked_after: Money | None = None
    unbooked_after_text: CatalogueText | None = None
    booked: Money | None  # None only when a row's kind is unknown (ADR-330 (80): the paper sum would be partial)
    booked_text: CatalogueText | None
    unbooked: Money | None  # None (never a partial sum) when any strategy's unbooked is absent (REQ-109 AC-5)
    unbooked_text: CatalogueText | None
    total: Money | None
    total_text: CatalogueText | None
    totals_reason: paper.PauseReason | None
    totals_as_of: datetime.datetime | None = None  # the oldest as_of among the paused books (None: no known quote time)
    decay: Money | None  # REQ-145 AC-2: rupees to the next market open over every open contract, rounded once
    decay_text: CatalogueText | None
    decay_reason: TotalsReason | None
    charges: Money | None = None  # GC-TP step 8a: every strategy's Charges summed; None (never partial) if one absent
    charges_text: CatalogueText | None = None
    charges_reason: ChargesReason | None = None
    totals_reason_text: CatalogueText | None = None  # ADR-210: the sentence beside each dash above
    decay_reason_text: CatalogueText | None = None
    charges_reason_text: CatalogueText | None = None
    # D-40 (ADR-324): strategies whose open contract has expired are left out of every figure above, and counted here
    left_out_count: int = 0
    left_out_text: CatalogueText | None = None
    # P11 (ADR-330 (10)): how many closed strategies the figures include (the screen prints closed_text)
    closed_count: int = 0
    closed_text: CatalogueText | None = None


class PaperTodayOut(PaperTotalsOut):
    """D-68 (ADR-320 point 6): the header's "Today" total: the same sums as ``totals`` (one function,
    ``_totals``), over the real trades opened or closed today (IST) only. ``count`` 0 = nothing today
    (``empty_text`` says so; the figures are then not shown)."""
    count: int = 0
    empty_text: CatalogueText | None = None


class PaperListOut(ApiModel):
    strategies: list[PaperStrategyOut]  # newest strategy first (first order time, then id)
    totals: PaperTotalsOut  # ADR-330 (80): paper rows only ("Paper P&L")
    held_totals: PaperTotalsOut | None = None  # "Held at my broker P&L": the held rows; None when none is held
    today: PaperTodayOut | None = None
    answered_at: datetime.datetime
    # the server's shown date: a list label leaves the year off inside this year (ADR-330 (19))
    shown_date: datetime.date


def _connected(ctx: MarketContext | None) -> bool:
    return ctx is not None and ctx.provider.status().connected


#: GC-LIVE 30 Oct 2026: the longest the paper read waits for the index and the forward strikes' first live quotes.
FORWARD_WAIT_S = 3.0


def _iv_inputs_missing(snapshot) -> bool:
    """True when an IV cannot be solved yet for an option leg of a market that is open: no index reading, or an option
    expiry whose forward is missing or fell back to spot (ADR-061: parity needs the ATM call/put pairs, D-C33). A
    closed market waits for nothing (ADR-212: the figures are the last close)."""
    if snapshot.market_closed:
        return False
    expiries = {lm.contract.contract.expiry for lm in snapshot.legs.values()
                if lm.contract is not None and lm.contract.contract.instrument_type in ("CE", "PE")}
    if not expiries:
        return False
    return snapshot.spot is None or any(
        (f := snapshot.forwards.get(e)) is None or f.source != "parity" for e in expiries)


def _read_ready(snapshot, ids: list[str]) -> bool:
    """Every open contract has its display price and the IV inputs are there."""
    return (all(paper.display_price(snapshot, i).state == paper.LIVE for i in ids)
            and not _iv_inputs_missing(snapshot))


async def _hold_until_ready(feed: LiveFeed, ctx: MarketContext, underlying: str, ids: list[str], snapshot):
    """ONE hold for the whole read, released once at the end (GC-LIVE). Holds the open contracts nobody else holds, the
    index and ``forward_strike_ids`` (the outcome push's own D-C33 choice) until every contract is priced and an IV can
    be solved, or ``FORWARD_WAIT_S`` passes. RCA 1 (F-1, 'every paper book is no_iv'): the read held only the book's
    contracts, so with no other screen open the index had no quote and the chain no call/put pair. RCA 2 (F-3): the
    contracts' own hold was released before the IV inputs were read, and a released contract's quote is parked, so an
    unheld contract came back 'missing'. A provider that knows none of the ids leaves the read as it is."""
    provider = ctx.provider
    spot = provider.underlying_quote(underlying)
    live_spot = spot.ltp if spot is not None and spot.ltp is not None and spot.ltp > 0 else None
    index_id = getattr(provider, "index_id", lambda _u: None)(underlying)
    wanted = [*ids, *([index_id] if index_id else []),
              *forward_strike_ids(provider.instrument_master(), underlying, ids, live_spot)]
    held = await read_quotes(
        feed, wanted,
        lambda: read_snapshot(provider, underlying, ids, ctx.clock(), ctx.rate, feed_scope(ctx),
                              quality=ctx.forward_quality),
        lambda snap: _read_ready(snap, ids), lambda: provider.status().connected, FORWARD_WAIT_S, POLL_SECONDS)
    # NO_TOKEN: a contract the provider has no token for, the answer stands
    return snapshot if held is NO_TOKEN else held


async def _snapshot(ctx: MarketContext, feed: LiveFeed | None, underlying: str, ids: list[str]):
    """One market read (the tracking routes' rule): with a live feed, a read that is not ready (a contract unpriced, or
    no IV inputs) holds what it needs in one hold until it is, or the wait passes (GC-LIVE F-1, F-3)."""
    snapshot = read_snapshot(ctx.provider, underlying, ids, ctx.clock(), ctx.rate, feed_scope(ctx),
                             quality=ctx.forward_quality)
    if feed is not None and ids:
        snapshot = await _hold_until_ready(feed, ctx, underlying, ids, snapshot)
    return snapshot


async def _stored_close_snapshot(ctx: MarketContext | None, underlying: str, ids: list[str]):
    """Lane RA2 item 1 (D-TG-1; ADR-330 (60), ADR-212): with NO broker session the book may still hold the stored last
    close (``last_close_store`` seeds it while the market is closed). One plain read through the same ``_snapshot`` (no
    feed, so no hold and no wait): used only when the snapshot says the market is closed (an open market never serves
    a stored figure), else None. Display only: stops, exits and fills read ``leg_price`` and never see this."""
    if ctx is None or not ids:
        return None
    if market_calendar.market_status(ctx.clock()) is market_calendar.MarketStatus.NO_CALENDAR:
        return None  # Lane B1b item 4: unknown counts as closed for ORDERS, never as a stored close shown LIVE
    snapshot = await _snapshot(ctx, None, underlying, ids)
    return snapshot if snapshot.market_closed else None


def _served(connected: bool, snapshot: Any, prices: dict[int, paper.Price]) -> bool:
    """The books read as served when a session is connected, or when no session is but the stored close prices at
    least one open contract WITH a quote time (the figures then carry the close's own time; Lane B1b item 4 backstop: a
    LIVE book with no session never has an empty ``as_of``); else NOT_CONNECTED, as before."""
    return connected or (snapshot is not None and any(paper.is_live(p) and p.at is not None for p in prices.values()))


def _paper(orders: Sequence[paper_store.StoredOrder]) -> list[PaperOrder]:
    return [o.order.as_paper() for o in orders]


async def _armed_leg_stops(db: Any, strategy_id: int) -> list[Any]:
    """The armed leg stops on a contract the book holds open now: what this request may cancel (F3). F4 (review): an
    ORPHAN (armed on a contract nothing holds: old data) is cancelled here, before the fill, in this transaction; the
    store's own sweep sees the book AFTER the new orders, where an orphan on a contract this request opens again would
    revive and watch the new leg at an old level. An orphan is not a stop this request's move removed: not returned."""
    armed = [r.trigger for r in await paper_trigger_store.list_for(db, strategy_id)
             if _state(r) == "armed" and r.trigger.kind == "leg_stop"]
    held = set(_open_ids(await paper_store.load(db, strategy_id)))
    for orphan in [t for t in armed if t.contract_id not in held]:
        await paper_trigger_store.cancel(db, strategy_id, orphan.id)
    return [t for t in armed if t.contract_id in held]


async def _cancel_leaving_stops(db: Any, strategy_id: int, book: Sequence[paper_store.StoredOrder],
                                before: Sequence[Any], swept: Sequence[int] = ()) -> list[Any]:
    """#774 (ADR-330 (48)): cancel every armed leg stop whose contract the book no longer holds open (the same function,
    ``paper_leg_stops.leaving``, gives the confirm list its lines). Returns the leg stops that were armed ``before`` and
    were cancelled by THIS request: the ids the stale-stop sweep inside the fill returned (``swept``, from ``place``)
    and the ids ``paper_trigger_store.cancel`` returned here, each from its own ``UPDATE ... RETURNING`` (FD5 2a), so
    the order reply names exactly what the request cancelled. A stop the monitor fired first, or one cancelled by
    someone else, is in neither list and is not named."""
    armed = [r.trigger for r in await paper_trigger_store.list_for(db, strategy_id) if _state(r) == "armed"]
    cancelled = set(swept)
    for gone in paper_leg_stops.leaving(armed, _open_ids(book)):
        cancelled.update(await paper_trigger_store.cancel(db, strategy_id, gone.id))
    return [t for t in before if t.id in cancelled]


def _open_ids(orders: Sequence[paper_store.StoredOrder]) -> list[int]:
    """The contracts with a non-zero net quantity (the quantity does not depend on any live price)."""
    if not orders:
        return []  # net_positions refuses an empty book
    return [int(p.instrument_id) for p in net_positions(_paper(orders), {}).positions if p.net_quantity != 0]


def _identity(found: tracked_contracts.TrackedContract) -> tuple[str, Instrument, Any, datetime.date]:
    if found.stored is None:
        raise RuntimeError(f"paper order contract id {found.contract_id} has no stored contract row ({found.state})")
    contract = found.stored.listed.contract
    instrument = Instrument(contract.instrument_type)
    strike = None if contract.instrument_type == FUTURE_TYPE else contract.strike
    return contract.name, instrument, strike, contract.expiry


identity_of = _identity  # the public name other routes import (plan_watch.py)


def _exact(value: Decimal | None) -> Decimal | None:
    """The engine's exact value; a value that is a whole number of paise goes out with its two decimals."""
    if value is None:
        return None
    paisa = value.quantize(PAISE)
    return paisa if paisa == value else value


def _signed(value: Decimal | None) -> str | None:
    return None if value is None else render_explanation(SIGNED_PAISA, amount=value)


def _position(p: NetPosition, found: tracked_contracts.TrackedContract, price: paper.Price | None) -> dict:
    underlying, instrument, strike, expiry = _identity(found)
    average = None if p.average is None else shown_price(p.average)
    live = price is not None and paper.is_live(price)
    text_ = describe_contract((underlying, instrument, strike, expiry))
    return {"contract_id": found.contract_id, "contract_text": text_,
            "instrument": instrument.value, "strike": strike, "expiry": expiry, "net_quantity": p.net_quantity,
            "lot_size": found.stored.listed.contract.lot_size,  # _identity above already refused a missing stored row
            "average": average, "average_text": price_text(average),
            "ltp": price.price if live and price is not None else None,
            "ltp_text": price_text(price.price) if live and price is not None else None,
            "price_state": None if price is None else price.state, "price_state_text": _state_text(price),
            "price_at": None if price is None else price.at,
            "booked": _exact(p.booked), "booked_text": _signed(p.booked),
            "unbooked": _exact(p.unbooked), "unbooked_text": _signed(p.unbooked),
            "total": _exact(p.total), "total_text": _signed(p.total),
            "no_price_text": no_price_text() if p.net_quantity != 0 and not live else None}


def _closing_reasons(orders: Sequence[paper_store.StoredOrder]) -> dict[tuple[int, datetime.datetime], str]:
    """The stored reason of each stop / settle order by (contract, time): the order that closed a lifecycle."""
    return {(o.order.contract_id, o.order.placed_at): o.order.reason for o in orders
            if o.order.kind in ("stop", "settle") and o.order.reason}


def exit_text(exit_: Decimal, fills: int) -> Any:
    """N-28 (ADR-330 (27)): the bare price for one exit, "174.73 (avg of 2)" for an average over several exits."""
    if fills <= 1:
        return price_text(exit_)
    return render_explanation("closed_exit_average", value=exit_, count=fills)


def closed_figures_row(leg: ClosedLeg, identity: tuple) -> dict:
    """One closed lifecycle's figures and texts: the paper page's closed row and the tracking reply's earlier row."""
    entry, exit_ = shown_price(leg.average_entry), shown_price(leg.average_exit)
    return {"contract_id": int(leg.instrument_id), "contract_text": describe_contract(identity), "side": leg.side,
            "average_entry": entry, "average_entry_text": price_text(entry),
            "average_exit": exit_, "average_exit_text": exit_text(exit_, leg.exit_fills), "exit_fills": leg.exit_fills,
            "booked": _exact(leg.booked), "booked_text": _signed(leg.booked),
            "opened_at": leg.opened_at, "closed_at": leg.closed_at}


def _closed_row(leg: ClosedLeg, found: tracked_contracts.TrackedContract, reason: str | None = None) -> dict:
    identity = _identity(found)
    _, instrument, strike, expiry = identity
    lot = found.stored.listed.contract.lot_size
    return closed_figures_row(leg, identity) | {
        "instrument": instrument.value, "strike": strike, "expiry": expiry,
        "quantity": leg.quantity, "lot_size": lot,
        "lots": leg.quantity // lot if is_lot_aligned(leg.quantity, lot) else None,
        "reason_text": restore_order_reason(reason)}


def _state_text(price: paper.Price | None) -> Any:
    """ADR-210: the sentence for a contract that is not shown (retired, delisted, ...); None for a price state."""
    if price is None or price.state not in get_args(paper.ContractReason):
        return None
    return reason_text(price.state)


def _prices(open_ids: Sequence[int], found: dict[int, tracked_contracts.TrackedContract],
            snapshot: Any) -> dict[int, paper.Price]:
    """Per open contract: a contract reason (never priced), else the snapshot's answer; no snapshot = missing."""
    out: dict[int, paper.Price] = {}
    for cid in open_ids:
        contract = found[cid]
        key = contract.feed_key
        if contract.state != tracked_contracts.LIVE or key is None:
            out[cid] = paper.Price(contract.identity or str(cid), contract.state, None, None)  # type: ignore[arg-type]
        elif snapshot is None:
            out[cid] = paper.Price(key, "missing", None, None)
        else:
            out[cid] = paper.display_price(snapshot, key)  # ADR-212: display only; fills use paper.leg_price
    return out


def _today(snapshot: Any) -> datetime.date | None:
    """The snapshot's India date (the tracking page's rule), None without a snapshot."""
    return None if snapshot is None else snapshot.valuation.astimezone(paper.IST).date()


def _day_snapshot(snapshot: Any, connected: bool) -> Any:
    """RA2 item 1 (Opus review F3): the snapshot a stored close came from carries the close's own date, never today's;
    with no session the book day and the Today total follow the answer's own date."""
    return snapshot if connected else None


def _book_time(snapshot: Any, answered_at: datetime.datetime) -> datetime.datetime:
    """D-40: the time an expiry is judged against: the snapshot's, else the answer's own (no snapshot)."""
    return (answered_at if snapshot is None else snapshot.valuation).astimezone(paper.IST)


def _book_day(snapshot: Any, answered_at: datetime.datetime) -> datetime.date:
    return _book_time(snapshot, answered_at).date()


def _expiry_clock(snapshot: Any, answered_at: datetime.datetime) -> datetime.datetime:
    """D-64: the clock reading a leg is judged expired by, as the order door judges it: never the newest frame's
    instant, which stays before the close all evening."""
    clock = None if snapshot is None else snapshot.clock
    return clock.astimezone(paper.IST) if clock is not None else _book_time(snapshot, answered_at)


def _no_cover(figures: dict, found: dict[int, tracked_contracts.TrackedContract], underlying: str,
              at: datetime.datetime, *, says_unlimited: bool = False) -> Any:
    """ADR-364 (5): the open legs' units with no cover, in one line; none when Max Loss beside it reads unlimited. An
    expired leg not settled yet is not counted, on either side (it can neither lose more nor cover)."""
    return no_cover_text(underlying, [
        (Instrument(p["instrument"]), p["expiry"], p["net_quantity"]) for p in figures["positions"]
        if p["net_quantity"] != 0 and not expired_legs.is_past_expiry(found[p["contract_id"]], at)],
        says_unlimited=says_unlimited)


def _figures(orders: Sequence[paper_store.StoredOrder], found: dict[int, tracked_contracts.TrackedContract],  # noqa: PLR0913
             prices: dict[int, paper.Price], connected: bool, today: datetime.date | None = None,
             stored_close: bool = False) -> dict:
    """The strategy's figures from the one engine at the live prices of its open contracts. ``stored_close``: no
    session, the prices are the stored last close (RA2 item 1): state LIVE, ``as_of`` = the oldest price time."""
    view = strategy_money_view(_paper(orders), prices).lifecycle()  # D-10: the book's totals, split at every flat point
    positions = [_position(p, found[int(p.instrument_id)], prices.get(int(p.instrument_id))) for p in view.positions]
    why = _closing_reasons(orders)
    closed = [_closed_row(leg, found[int(leg.instrument_id)], why.get((int(leg.instrument_id), leg.closed_at)))
              for leg in view.closed]
    reason = next((found[c].state for c in prices if found[c].state != tracked_contracts.LIVE), None)
    paused = view.unbooked is None
    as_of = None
    if not prices:
        state, pause = "EXITED", None
    elif not connected:
        state, pause = "NOT_CONNECTED", reason
    elif paused:
        state, pause = "PAUSED", reason or paper.PRICES_NOT_LIVE
        as_of = paper.paused_as_of(prices.values())  # the engine's own rule (ofo.tracking.paper), not a second way
    else:
        state, pause = "LIVE", None
        if stored_close:  # ADR-330 (60): a stored close is labelled with its own as-of time (the oldest leg's)
            as_of = min((p.at for p in prices.values() if paper.is_live(p) and p.at is not None), default=None)
    # ADR-311: a paused book names the contracts with no price (every total stays paused); expired = retired contract
    # leg_index = the leg's place among ALL the book's legs (closed ones count), as on the tracking page
    cids = [int(p.instrument_id) for p in view.positions]
    open_ = [(n, str(c), _identity(found[c])[3], prices[c]) for n, c in enumerate(cids) if c in prices]
    named = paper.unpriced_legs(open_, today)  # independent of the connection state
    expired_open = any(u.expired for u in named)
    gone = named if state == "PAUSED" else tuple(u for u in named if u.expired)  # not paused: only the expired legs
    names = [(display_contract(_identity(found[cids[u.index]])), u.expired) for u in gone]
    return {"unpriced_legs": [{"leg_index": u.index, "contract_text": n, "expired": u.expired}
                              for u, (n, _) in zip(gone, names, strict=True)], "unpriced_text": unpriced_text(names),
            "expired_open": expired_open, "state": state, "pause_reason": pause,
            "pause_reason_text": reason_text(pause), "as_of": as_of,
            "booked": _exact(view.booked), "unbooked": _exact(view.unbooked),
            "total": _exact(view.total), "booked_text": _signed(view.booked), "unbooked_text": _signed(view.unbooked),
            "total_text": _signed(view.total), "positions": positions, "closed": closed}


def _extreme(value: Any) -> tuple[Decimal | str | None, Any]:
    """One extreme figure and its text: the exact Decimal, "unlimited" with the no-fixed-limit words, or absent."""
    if value is None:
        return None, None
    if value is UNLIMITED:
        return "unlimited", render_explanation(NO_FIXED_LIMIT)
    return _exact(value), _signed(value)


def _extremes(orders: Sequence[paper_store.StoredOrder], found: dict[int, tracked_contracts.TrackedContract],  # noqa: PLR0913
              prices: dict[int, paper.Price], underlying: str = "", rates: ChargeRates | None = None,
              today: datetime.date | None = None) -> dict:
    """Max Profit / Max Loss from the one engine (ofo.engine.extremes_charges.max_after_charges) and Profit left / Loss
    left AFTER charges (ADR-306 (1)-(3), D-13): the ``after_split`` figures, the same ones as ``profit_left_after``, so
    Total after + Profit left = Max profit on the served fields. Absent with the after-charges reason when the book
    has no after total (ADR-306 (6): never a gross range beside a net maximum). ``today`` = the trade's nearest open
    expiry (ADR-320 (2), D-14): the "If held to expiry" pair (``max_profit_hold`` / ``profit_left_hold``) is served
    beside the usual figures, which are the "If exited now" pair; other days it is absent."""
    money = strategy_money_view(_paper(orders), prices)
    live, view = money.live, money.book
    terms = terms_of(orders, found)
    paid = paid_exact_of(orders, found, underlying, rates)  # ADR-263: the charges really paid on every filled order
    got = max_after_charges(view, terms, live, underlying, rates, paid) if paid is not None else \
        book_extremes(view, terms, live)  # unpriced: before charges, and says so
    charges = None if paid is None else open_round_trip_charges(view, terms, underlying, rates, paid, live)
    shown = _charges(orders, found, underlying, rates)
    after = after_charges(view, terms, live, shown["charges"], shown["charges_reason"], underlying, rates)
    split = after_split(view, terms, live, underlying, rates, after, paid)
    closed = not any(p.net_quantity for p in view.positions)  # ADR-306 (5): 0 and 0 on any basis
    left = (got.profit_left, got.loss_left) if closed else (split.profit_left_after, split.loss_left_after)
    figures = {"profit_left": left[0], "loss_left": left[1],
               "max_profit": got.max_profit, "max_loss": got.max_loss}
    out: dict[str, Any] = {"extremes_reason": got.reason, "extremes_reason_text": extremes_reason_text(got.reason)}
    for name, value in figures.items():
        out[name], out[f"{name}_text"] = _extreme(value)
    out["max_profit_at_zero"] = got.max_profit_at_zero
    is_open = got.max_profit is not None  # open or fully closed: both carry the charges (or say "before charges")
    out["extremes_charges"] = charges if is_open else None
    out["extremes_charges_text"] = (
        None if not is_open else render_explanation("paper_extremes_before_charges") if charges is None else
        render_explanation("paper_extremes_with_charges", charges=charges))
    closed_id = "paper_closed_result" if paid is not None else "paper_closed_result_before"
    out["closed_text"] = (render_explanation(closed_id, result=got.max_profit)
                          if closed and isinstance(got.max_profit, Decimal) else None)
    held = None
    nearest = min((terms[p.instrument_id].expiry for p in view.positions if p.net_quantity), default=None)
    if today is not None and nearest == today and split.profit_left_after is not None:
        held = expiry_hold(book_extremes(view, terms, live), after)
    for i, name in enumerate(("max_profit_hold", "profit_left_hold")):
        out[name], out[f"{name}_text"] = _extreme(None if held is None else held[i])
    words = closed_words(out["closed_text"]) if closed else whole_trade_words(
        underlying, view, terms, got, charges, exit_now=today is not None and nearest == today)
    return out | words.reply_fields()  # #957: the sentences and the ratio of exactly the figures above


def _breakevens(orders: Sequence[paper_store.StoredOrder], found: dict[int, tracked_contracts.TrackedContract],
                spot: Decimal | None, charges: Decimal | None = None) -> dict:
    """GC-TP R-19b: the book's at-expiry breakevens from the one engine (ofo.engine.extremes.book_breakevens), each with
    its level text and the signed percent from spot (REQ-153) when the spot is usable. Needs no live price.
    D-16 (ADR-263): on the same basis as Max Profit / Max Loss beside them: the booked P&L is in and so are the
    round-trip ``charges`` they carry (``extremes_charges``); None = those could not be priced, and
    ``breakevens_basis_text`` says the levels are before charges.
"""
    terms = {}
    for cid in {o.order.contract_id for o in orders}:
        _, instrument, strike, expiry = _identity(found[cid])
        terms[str(cid)] = ContractTerms(instrument, strike, expiry)
    view = net_positions(_paper(orders), {})
    got = book_breakevens(view, terms, charges or Decimal(0))
    if got.levels is None:
        return {"breakevens": None, "breakevens_display": None, "breakevens_reason": got.reason,
                "breakevens_reason_text": breakevens_reason_text(got.reason), "breakevens_basis_text": None,
                "breakevens_curve": None}
    curve = got.levels if not charges else book_breakevens(view, terms, Decimal(0)).levels
    texts = breakevens_display(got.levels, spot)  # GC-TPD R-34: the outcome summary's own function and shape
    basis = (render_explanation("paper_breakevens_before_charges") if charges is None else
             render_explanation("paper_breakevens_with_charges", charges=charges))
    return {"breakevens": [_exact(x) for x in got.levels], "breakevens_display": texts, "breakevens_reason": got.reason,
            "breakevens_reason_text": None, "breakevens_basis_text": basis,
            "breakevens_curve": None if curve is None else [_exact(x) for x in curve]}


def _open_contracts(figures: dict,
                    found: dict[int, tracked_contracts.TrackedContract]) -> list[paper_decay.OpenContract]:
    return [paper_decay.OpenContract(found[p["contract_id"]].feed_key or "", Instrument(p["instrument"]), p["strike"],
                                     p["expiry"], p["net_quantity"], p["ltp"])
            for p in figures["positions"] if p["net_quantity"] != 0]


def _greek_figures(g: Any, left: Decimal | None = None) -> dict:
    """``g`` is UNROUNDED: the figure (4 dp) and its text (2 dp, gamma 4) are each rounded once from it (ADR-008), as
    the builder's Greeks cell is; a text is never made from the 4-decimal figure. A figure that is zero at 4 dp reads
    0.00: what is left of a sum that nets to zero is solver noise, not a small Greek (D-46's two digits)."""
    shown = None if left is None else left.quantize(PAISE, rounding=ROUND_HALF_EVEN)
    out = {"decay_left_today": shown,
           "decay_left_today_text": None if shown is None else render_explanation("decay_left_today_text",
                                                                                   amount=shown)}
    for name, value, places in (("delta", g.delta, 2), ("gamma", g.gamma, 4), ("theta", g.theta, 2),
                                ("vega", g.vega, 2)):
        out[name] = figure = round_greek_total(value)
        out[f"{name}_text"] = display_number(value if figure else figure, places)
    return out


def _greeks(figures: dict, found: dict[int, tracked_contracts.TrackedContract], snapshot: Any,
            underlying: str) -> dict:
    """GC-TP R-19b: the open position's per-contract and net Greeks (ofo.tracking.paper_greeks, one snapshot). Absent
    with the book's pause reason when an open contract is not live, never stale numbers; nothing open: absent."""
    held = [p for p in figures["positions"] if p["net_quantity"] != 0]
    if not held:
        return {"greeks": None, "greeks_reason": None, "greeks_reason_text": None}
    if figures["unbooked"] is None or snapshot is None:
        why = figures["pause_reason"] or paper.PRICES_NOT_LIVE
        return {"greeks": None, "greeks_reason": why, "greeks_reason_text": greeks_reason_text(why)}
    got = paper_greeks.book_greeks(snapshot, underlying, _open_contracts(figures, found))
    if got.net is None or got.legs is None:
        return {"greeks": None, "greeks_reason": got.reason, "greeks_reason_text": greeks_reason_text(got.reason)}
    lefts = got.legs_left_today or (None,) * len(got.legs)
    legs = [{"contract_id": p["contract_id"]} | _greek_figures(g, x) for p, g, x in zip(held, got.legs, lefts,
                                                                                      strict=True)]
    expiries = len({p["expiry"] for p in held})
    basis = render_explanation("paper_greeks_across_expiries", count=expiries) if expiries > 1 else None
    return {"greeks": {"legs": legs, "net": _greek_figures(got.net, got.net_left_today), "expiry_count": expiries,
                       "basis_text": basis},
            "greeks_reason": None,
            "greeks_reason_text": None}


def _spot(snapshot: Any) -> Decimal | None:
    quote = None if snapshot is None else snapshot.spot
    return None if quote is None or quote.ltp is None else quote.ltp


_ABSENT = {"profit_left": None, "loss_left": None, "max_profit": None, "max_loss": None, "profit_left_text": None,
           "loss_left_text": None, "max_profit_text": None, "max_loss_text": None, "extremes_reason": EXITED,
           "max_profit_at_zero": False,
           "extremes_reason_text": extremes_reason_text(EXITED),
           "extremes_charges": None, "extremes_charges_text": None, "max_profit_hold": None,
           "max_profit_hold_text": None, "profit_left_hold": None, "profit_left_hold_text": None,
           "breakevens": None, "breakevens_display": None, "breakevens_reason": EXITED,
           "breakevens_reason_text": breakevens_reason_text(EXITED), "breakevens_basis_text": None,
           "breakevens_curve": None, "greeks": None,
           "greeks_reason": EXITED, "greeks_reason_text": greeks_reason_text(EXITED), "no_cover_text": None,
           **{f.name: None for f in dataclasses.fields(WholeTradeWords)}}


def _summary(orders: Sequence[paper_store.StoredOrder],  # noqa: PLR0913
             found: dict[int, tracked_contracts.TrackedContract],
             prices: dict[int, paper.Price], figures: dict, snapshot: Any, underlying: str, *,
             exited_absent: bool, at: datetime.datetime, rates: ChargeRates | None = None) -> dict:
    """Max Profit / Max Loss (and Profit / Loss left), Breakeven and net Greeks of one book: ONE function behind both
    the list and the single-strategy reply, so the two can never differ. ``exited_absent`` (the list): a fully exited
    strategy has every one of them absent with the reason ``exited`` (never 0). ``at``: the time an expiry is
    judged against (``_expiry_clock``)."""
    if exited_absent and figures["state"] == "EXITED":
        return dict(_ABSENT)
    spot = _spot(snapshot) if figures["state"] == "LIVE" else None  # no percent from a spot that is not live
    extremes = _extremes(orders, found, prices, underlying, rates, _today(snapshot))
    # D-16: the charges Max Profit carries
    return (extremes | {"no_cover_text": _no_cover(figures, found, underlying, at,
                                                   says_unlimited=extremes["max_loss"] == "unlimited")}
            | _breakevens(orders, found, spot, extremes["extremes_charges"])
            | _greeks(figures, found, snapshot, underlying))


def _order_rows(orders: Sequence[paper_store.StoredOrder], found: dict[int, tracked_contracts.TrackedContract]) -> list:
    rows = []
    for stored in orders:
        o = stored.order
        identity = _identity(found[o.contract_id])  # refuses a contract with no stored row
        lot = found[o.contract_id].stored.listed.contract.lot_size
        lots = o.quantity // lot if lot > 0 and is_lot_aligned(o.quantity, lot) else None  # ADR-330 (23)
        rows.append({"id": stored.id, "placed_at": o.placed_at, "side": o.side, "contract_id": o.contract_id,
                     "contract_text": describe_contract(identity), "quantity": o.quantity, "lots": lots,
                     "price": o.price, "price_text": price_text(o.price), "kind": o.kind,
                     "reason_text": restore_order_reason(o.reason)})
    return rows


def _charges(orders: Sequence[paper_store.StoredOrder], found: dict[int, tracked_contracts.TrackedContract],
             underlying: str, rates: ChargeRates | None) -> dict:
    """The strategy's Charges (ofo.charges.paper_charges), shown rounded up to the paisa; absent with its reason."""
    fills = [PaperFill(o.order.kind, o.order.side, o.order.quantity, o.order.price,
                       _identity(found[o.order.contract_id])[1] is not Instrument.FUT) for o in orders]
    shown, why = paid_charges(fills, underlying, rates)
    if shown is None:
        return {"charges": None, "charges_text": None, "charges_reason": why, "charges_reason_text": reason_text(why)}
    return {"charges": shown, "charges_text": render_explanation(PAPER_CHARGES, amount=shown), "charges_reason": None,
            "charges_reason_text": None}


def paid_exact_of(orders: Sequence[paper_store.StoredOrder], found: dict[int, tracked_contracts.TrackedContract],
                  underlying: str, rates: ChargeRates | None) -> Decimal | None:
    """The EXACT charges paid on every stored order (``paper_charges(...).total``, not yet rounded); None when no rates
    are set or an order cannot be priced. ``shown`` of the same call is the Charges figure."""
    if rates is None or not orders:
        return None
    fills = [PaperFill(o.order.kind, o.order.side, o.order.quantity, o.order.price,
                       _identity(found[o.order.contract_id])[1] is not Instrument.FUT) for o in orders]
    try:
        return paper_charges(fills, underlying, rates).total
    except ChargesNotComputable:
        return None


def paid_charges(fills: Sequence[PaperFill], underlying: str,
                 rates: ChargeRates | None) -> tuple[Decimal | None, ChargesReason | None]:
    """The charges already paid on ``fills`` (ofo.charges.paper_charges), shown rounded up; (None, reason) when no rates
    are set or an order cannot be priced."""
    if rates is None:
        return None, RATES_UNAVAILABLE
    try:
        return paper_charges(list(fills), underlying, rates).shown, None
    except ChargesNotComputable:
        return None, NOT_PRICED


def terms_of(orders: Sequence[paper_store.StoredOrder],
             found: dict[int, tracked_contracts.TrackedContract]) -> dict[str, ContractTerms]:
    """The instrument, strike and expiry of every contract the orders touch, keyed by the engine's instrument id."""
    out = {}
    for cid in {o.order.contract_id for o in orders}:
        _, instrument, strike, expiry = _identity(found[cid])
        out[str(cid)] = ContractTerms(instrument, strike, expiry)
    return out


def after_charges_fields(got: BookAfterCharges) -> dict:
    """The reply fields of one ``BookAfterCharges`` (shared by the paper book, tracking and the history routes)."""
    reason = got.reason
    return {"total_after": _exact(got.total_after), "total_after_text": _signed(got.total_after),
            "charges_paid": _exact(got.paid), "charges_paid_text": _paid_text(got.paid),
            "charges_to_close": _exact(got.open_exit),
            "charges_to_close_text": None if got.open_exit is None else render_explanation(PAPER_CHARGES,
                                                                                            amount=got.open_exit),
            "after_charges_reason": reason, "after_charges_reason_text": reason_text(reason)}


def _paid_text(paid: Decimal | None) -> str | None:
    """The sentence beside Charges paid: the same form as ``charges_to_close_text`` (one catalogue entry)."""
    return None if paid is None else render_explanation(PAPER_CHARGES, amount=paid)


def after_charges(view: Any, terms: Mapping[str, ContractTerms], live: Mapping[str, Decimal],  # noqa: PLR0913
                  paid: Decimal | None, paid_reason: str | None, underlying: str,
                  rates: ChargeRates | None) -> BookAfterCharges:
    """The one after-charges total of a book view: ``paid`` is the shown Charges (None + its reason when absent)."""
    open_exit, exit_reason = open_exit_charges(view, terms, live, underlying, rates)
    return book_after_charges(view, paid, open_exit, paid_reason if paid is None else exit_reason)


def split_fields(got: AfterSplit) -> dict:
    """The reply fields of Booked after / Unbooked after (paper book, list and tracking)."""
    return {"booked_after": _exact(got.booked_after), "booked_after_text": _signed(got.booked_after),
            "booked_after_reason": got.booked_reason, "booked_after_reason_text": reason_text(got.booked_reason),
            "unbooked_after": _exact(got.unbooked_after), "unbooked_after_text": _signed(got.unbooked_after)}


def left_fields(got: AfterSplit) -> dict:
    """The reply fields of Profit left / Loss left after charges and ``recover``."""
    out = {"recover": _exact(got.recover), "recover_text": _signed(got.recover)}
    for name, value in (("profit_left_after", got.profit_left_after), ("loss_left_after", got.loss_left_after)):
        out[name], out[f"{name}_text"] = _extreme(value)
    return out


def _after(orders: Sequence[paper_store.StoredOrder], found: dict[int, tracked_contracts.TrackedContract],  # noqa: PLR0913
           prices: dict[int, paper.Price], charges: dict, underlying: str, rates: ChargeRates | None) -> dict:
    money = strategy_money_view(_paper(orders), prices)
    live, view = money.live, money.book
    terms = terms_of(orders, found)
    got = after_charges(view, terms, live, charges["charges"], charges["charges_reason"], underlying, rates)
    split = after_split(view, terms, live, underlying, rates, got, paid_exact_of(orders, found, underlying, rates))
    return after_charges_fields(got) | split_fields(split) | left_fields(split)


async def _load_strategy(db: Any, user_ref: str, strategy_id: int):
    try:
        return await store.load(db, user_ref, strategy_id)
    except store.StrategyStoreError as exc:
        raise refused_answer(exc, 409) from None


async def _book(db: Any, stored: Any, orders: Sequence[paper_store.StoredOrder],  # noqa: PLR0913
                ctx: MarketContext | None, feed: LiveFeed | None, answered_at: datetime.datetime,
                rates: ChargeRates | None = None, cancelled: Sequence[Mapping[str, Any]] = ()) -> PaperBookOut:
    ids = sorted({o.order.contract_id for o in orders})
    found = {c.contract_id: c for c in await tracked_contracts.resolve(db, ids)}
    open_ids = _open_ids(orders)
    connected = _connected(ctx)
    underlying = stored.saved.definition.underlying  # fixed for the strategy's life
    snapshot = None
    keys = [k for k in (found[c].feed_key for c in open_ids) if k is not None]
    if connected and keys:
        await release_connection(db)  # D-36 (c): the feed hold below waits up to FORWARD_WAIT_S
        snapshot = await _snapshot(ctx, feed, underlying, keys)  # type: ignore[arg-type]
    elif keys:
        snapshot = await _stored_close_snapshot(ctx, underlying, keys)  # RA2 item 1: no session, the stored close
    prices = _prices(open_ids, found, snapshot)
    served = _served(connected, snapshot, prices)
    at = _book_time(_day_snapshot(snapshot, connected), answered_at)
    base = _figures(orders, found, prices, served, at.date(),
                    stored_close=served and not connected)
    charges = _charges(orders, found, underlying, rates)
    figures = (base | _summary(orders, found, prices, base, snapshot, underlying, exited_absent=False,
                              at=_expiry_clock(_day_snapshot(snapshot, connected), answered_at), rates=rates)
               | charges | _after(orders, found, prices, charges, underlying, rates))
    figures |= await settle_line_after_close(db, answered_at, figures, connected)
    figures["plan_final_text"] = await _plan_final(
        db, (stored.user_ref, stored.id), orders, figures.get("closed_text") is not None,
        _book_day(_day_snapshot(snapshot, connected), answered_at))
    held = _held_out((await held_entry_store.read_many(db, [stored.id])).get(stored.id))
    if held is not None:
        figures = _held_words(figures)
    block = await paper_limit.next_adjustment_block(db, stored.user_ref, stored.id, orders, found)
    return PaperBookOut.model_validate(figures | {
        "adjustment_block": None if block is None else {
            "message": block, "allowed_kinds": sorted(paper_store.REDUCING_KINDS)},
        "strategy_id": stored.id, "name": sf.shown_name(stored.name), "underlying": underlying,
        "answered_at": answered_at, "orders": _order_rows(orders, found),
        "cancelled_stops": list(cancelled),
        "status_word": _paper_word(stored.status, figures["positions"]),
        "held": held})


async def _plan_final(db: Any, owner: tuple[str, int], orders: Sequence[paper_store.StoredOrder], closed: bool,
                      today: datetime.date) -> Any:
    """ADR-330 (57): the plan's final line of a fully closed book, else None. A failed read leaves the line out (the
    page then shows the closed sentence and the result alone, never a half line); the book reply never waits on it."""
    if not closed:
        return None
    try:
        async with db.begin_nested():
            return await plan_ending.plan_final_text(db, *owner, orders, today)
    except (SQLAlchemyError, ValueError):
        _LOG.error("plan final line of strategy %s left out", owner[1], exc_info=True)
        return None


@router.get("/paper/strategies/{strategy_id}", response_model=PaperBookOut)
async def get_paper_strategy(strategy_id: int,  # noqa: PLR0913 - FastAPI dependencies
                             db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                             ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                             feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                             now: Annotated[AnswerClock, Depends(get_answer_clock)],
                             rates: Annotated[ChargeRates | None, Depends(load_charge_rates)]) -> PaperBookOut:
    stored = await _load_strategy(db, user_ref, strategy_id)
    orders = await paper_store.load(db, strategy_id)
    if not orders:
        raise StrategyRefused("user_input_request_not_available", Failure.NOT_FOUND)
    return await _book(db, stored, orders, ctx, feed, now(), rates)


@router.get("/paper/strategies", response_model=PaperListOut)
async def list_paper_strategies(db: Annotated[Any, Depends(get_db)],  # noqa: PLR0913 - FastAPI dependencies
                                user_ref: Annotated[str, Depends(current_user_ref)],
                                ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                                feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                                now: Annotated[AnswerClock, Depends(get_answer_clock)],
                                rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
                                shown_date: Annotated[datetime.date, Depends(get_shown_date)]) -> PaperListOut:
    """Every paper strategy of the signed-in user, newest first: fixed cost whatever the count (finding F-3): one orders
    query, one contract batch (two queries) and ONE market read per underlying for every open contract together."""
    books = await paper_store.load_all(db, user_ref)
    ids = sorted({o.order.contract_id for b in books for o in b.orders})
    found = {c.contract_id: c for c in await tracked_contracts.resolve(db, ids)}
    connected = _connected(ctx)
    answered = now()
    keys: dict[str, list[str]] = {}
    for b in books:
        for cid in _open_ids(b.orders):
            key = found[cid].feed_key
            if key is not None and key not in keys.setdefault(b.underlying, []):
                keys[b.underlying].append(key)
    snapshots = {}
    if connected and keys:
        await release_connection(db)  # D-36 (c): the feed holds below wait; the session re-checks out afterwards
        for underlying, wanted in keys.items():
            snapshots[underlying] = await _snapshot(ctx, feed, underlying, wanted)  # type: ignore[arg-type]
    elif keys:
        for underlying, wanted in keys.items():
            if (stored := await _stored_close_snapshot(ctx, underlying, wanted)) is not None:  # RA2 item 1
                snapshots[underlying] = stored
    held_rows = await held_entry_store.read_many(db, [b.strategy_id for b in books])
    kinds = await _list_kinds(db, [b.strategy_id for b in books])
    newest = await _list_records(db, kinds)
    out, decays, days = [], [], []
    newest_first = sorted(books, key=_newest_first, reverse=True)
    for b in newest_first:
        snapshot = snapshots.get(b.underlying)
        prices = _prices(_open_ids(b.orders), found, snapshot)
        served = _served(connected, snapshot, prices)
        at = _book_time(_day_snapshot(snapshot, connected), answered)
        figures = _figures(b.orders, found, prices, served, at.date(),
                           stored_close=served and not connected)
        summary = _summary(b.orders, found, prices, figures, snapshot, b.underlying, exited_absent=True,
                           at=_expiry_clock(_day_snapshot(snapshot, connected), answered), rates=rates)
        decays.append(_decay(figures, found, snapshot, b.underlying))
        open_legs = sum(1 for p in figures["positions"] if p["net_quantity"] != 0)
        charges = _charges(b.orders, found, b.underlying, rates)
        figures |= charges | summary | _after(b.orders, found, prices, charges, b.underlying, rates)
        figures |= await settle_line_after_close(db, answered, figures, connected)
        figures = _held_words(figures) if b.strategy_id in held_rows else figures  # ADR-330 (81)
        days.append(_book_day(_day_snapshot(snapshot, connected), answered))
        out.append(figures | {"strategy_id": b.strategy_id, "name": sf.shown_name(b.name), "underlying": b.underlying,
                              "held": _held_out(held_rows.get(b.strategy_id)),
                              "status_word": _paper_word(b.status, figures["positions"]),
                              "open_count": open_legs, "position_count": len(figures["positions"]),
                              "position_kind": kinds[b.strategy_id],
                              "position_kind_text": position_kind.line_of(kinds[b.strategy_id]),
                              "stored_not_sent": position_kind.takes_records(kinds[b.strategy_id]) or None,
                              "record": real_action_store.record_out(newest.get(b.strategy_id))})
    await _list_plan_lines(db, user_ref, newest_first, out, days)
    live = [i for i, s in enumerate(out) if not _expired_open(s)]  # D-40: not expired
    totals, held_totals = _totals_by_kind(out, decays, held_rows.keys())
    day = today_day([_day_snapshot(snapshots.get(b.underlying), connected) for b in newest_first], answered)
    today = today_totals([_today_item(out[i], decays[i], newest_first[i]) for i in live], day)
    return PaperListOut.model_validate({"strategies": out, "totals": totals, "held_totals": held_totals,
                                       "today": today, "answered_at": now(), "shown_date": shown_date})


async def _list_plan_lines(db: Any, user_ref: str, books: Sequence[Any], rows: list[dict],
                           days: Sequence[datetime.date]) -> None:
    """Issue 824: each ended row says how its plan ended, from ONE read of their plans (a list's cost stays fixed,
    finding F-3). A failed read, or a plan that cannot be worked out, leaves that line out."""
    ended = []
    for b, row, day in zip(books, rows, days, strict=True):
        row["plan_final_text"] = None
        if row["open_count"] == 0:  # a list row has no closed_text
            ended.append((b, row, day))
    if not ended:
        return
    try:
        async with db.begin_nested():
            plans = await playbook_store.plans_for(db, user_ref, sorted(b.strategy_id for b, _, _ in ended))
    except SQLAlchemyError:
        _LOG.error("plan final lines of the paper list left out", exc_info=True)
        return
    for b, row, day in ended:
        try:
            row["plan_final_text"] = plan_ending.line_of(plans.get(b.strategy_id), b.orders, day)
        except ValueError:
            _LOG.error("plan final line of strategy %s left out", b.strategy_id, exc_info=True)


async def _list_kinds(db: Any, strategy_ids: Sequence[int]) -> dict[int, str]:
    """Lane R1: the kind of every row of a list, one read; a read that fails answers "unknown" for EVERY row (never a
    missing field, never a 5xx for a list the user only looks at): the page then offers no Exit and no Stops."""
    try:
        read = await store.kinds_of(db, list(strategy_ids))
    except SQLAlchemyError:
        _LOG.warning("position kinds of the paper list could not be read; every row reads unknown", exc_info=True)
        read = {}
    return {sid: read.get(sid, position_kind.UNKNOWN) for sid in strategy_ids}


async def _list_records(db: Any, kinds: Mapping[int, str]) -> dict[int, Any]:
    """The newest stored record of each REAL row (a failed read leaves the rows without their record line)."""
    try:
        return await real_action_store.latest_many(db, [sid for sid, k in kinds.items()
                                                        if position_kind.takes_records(k)])
    except SQLAlchemyError:
        _LOG.warning("records of the paper list could not be read", exc_info=True)
        return {}


async def settle_line_after_close(db: Any, now: datetime.datetime, figures: Mapping[str, Any],
                                  connected: bool) -> dict[str, Any]:
    """D-64: the line that replaces the raw "prices not live" / "cannot be used: expired" texts after the 15:30 close,
    while a leg expiring today is still open (the settlement at ``facts.paper_settle_from`` closes it). Past that time,
    with no broker session, a leg expiring today that is still open says it is awaiting settlement (#279 / #684,
    ADR-083), whatever a stored close prices. From the next day the unpriced line names it as expired (ADR-324 (3)).
    The market clock is ``ofo.market_calendar``; the legs are the book's own open positions."""
    from ofo_app import settings_store  # noqa: PLC0415 - one read, only when the clock says after close
    local = now.astimezone(IST)
    if not any(p["net_quantity"] != 0 and p["expiry"] == local.date() for p in figures["positions"]):
        return {}
    settle_from = calc.paper_settle_from(await settings_store.settings_in_force(db))
    if after_close_before_settlement(now, settle_from):
        return {"after_close_text": render_explanation("market_closed_settles", time=settle_from),
                "unpriced_text": None}
    if not connected and local.time() >= settle_from and not figures.get("expired_open"):
        return {"after_close_text": render_explanation("expired_awaiting_settlement"), "unpriced_text": None}
    return {}


def _expired_open(strategy: Mapping[str, Any]) -> bool:
    """D-40 (ADR-324): an open leg is on an expired contract (ADR-311: retired, or its expiry is past)."""
    return bool(strategy["expired_open"])


def _paper_word(status: str, positions: Sequence[Mapping[str, Any]]) -> str:
    """ADR-299 (1), D-28: a paper book has orders, so it is Running while at least one leg is open and Completed once
    every leg is closed, even before the strategy row is marked closed. An unknown status stays Unknown."""
    word = store.status_word(status, True)
    return word if word == "Unknown" or any(p["net_quantity"] != 0 for p in positions) else "Completed"


async def current_legs_many(db: Any, user_ref: str) -> dict[int, dict[str, Any]]:
    """GC-ICLIVE D-42 (ADR-299): per strategy with a paper book, the CURRENT legs and the status word, from the book
    the Positions page reads (open positions; a book with nothing open names the legs it traded) and the same
    ``_paper_word`` as the paper list. ``leg_count`` and ``first_leg`` replace the saved definition's legs on the My
    Strategies list; a strategy without a book is absent here (its saved legs stand).
    A book whose contract no longer resolves degrades
    only its own row: ``current_legs_text`` says so and the saved legs stand."""
    books = await paper_store.load_all(db, user_ref)
    found = {c.contract_id: c for c in await tracked_contracts.resolve(
        db, sorted({o.order.contract_id for b in books for o in b.orders}))}
    out: dict[int, dict[str, Any]] = {}
    for b in books:
        positions = net_positions(_paper(b.orders), {}).positions
        legs = [p for p in positions if p.net_quantity != 0] or list(positions)
        try:
            _, instrument, strike, expiry = _identity(found[int(legs[0].instrument_id)])
        except (KeyError, RuntimeError):
            out[b.strategy_id] = {"current_legs_text": render_explanation("current_legs_unreadable")}
            continue
        out[b.strategy_id] = {
            "leg_count": len(legs),
            "first_leg": {"instrument": instrument.value, "strike": None if strike is None else str(strike),
                          "expiry": expiry.isoformat()},
            "status_word": _paper_word(b.status, [{"net_quantity": p.net_quantity} for p in positions])}
        if out[b.strategy_id]["status_word"] == "Completed":
            # D-66: the close time is the last closing fill or settlement record of the book, never the last save
            out[b.strategy_id]["closed_at"] = max((o.order.placed_at for o in b.orders
                                                    if o.order.kind in paper_store.REDUCING_KINDS), default=None)
    return out


def _newest_first(book: paper_store.UserBook) -> tuple[datetime.datetime, int]:
    """The sort key of the list (reversed): the book's first order time, then the strategy id."""
    return min(o.order.placed_at for o in book.orders), book.strategy_id


def _decay(figures: dict, found: dict[int, tracked_contracts.TrackedContract], snapshot: Any,
           underlying: str) -> paper_decay.Decay:
    """One book's Decay (ofo.tracking.paper_decay): absent with the book's pause reason when an open contract is not
    live; a fully exited book decays 0."""
    if figures["unbooked"] is None:
        return paper_decay.Decay(None, figures["pause_reason"] or paper.PRICES_NOT_LIVE)
    contracts = [paper_decay.OpenContract(found[p["contract_id"]].feed_key or "", Instrument(p["instrument"]),
                                          p["strike"], p["expiry"], p["net_quantity"], p["ltp"])
                 for p in figures["positions"] if p["net_quantity"] != 0]
    return paper_decay.book_decay(snapshot, underlying, contracts)


def _priced(keys: Sequence[Any], strategies: Sequence[Mapping[str, Any]], booked_alone: bool = False) -> list[Any]:
    """AC-R06 / N-46 (ADR-324 (1) to (3)): the members of ``keys`` (parallel to ``strategies``) that CAN be priced, i.e.
    whose unbooked figure is present (a fully exited or settled book is). A strategy with no live price never pauses
    the whole total: it is left out and counted. When NONE can be priced the figure stays absent with its reason
    (every member kept), as before."""
    priced = [(k, s) for k, s in zip(keys, strategies, strict=True) if s["unbooked"] is not None]
    # ADR-330 (62) (amends (35); the HEADER total only, ``booked_alone``): a fully exited or settled
    # book has a booked result and needs no price, so when no running book can be priced the total is that booked result
    # and the unpriced ones are counted; absent with its reason only when NOTHING can be priced (every member stays).
    # Without ``booked_alone`` (the Today total, D-68, which has no left-out line on screen) the old rule stands: at
    # least one book with an open leg must be priced, else the figure is absent with its reason.
    if booked_alone:
        return [k for k, _ in priced] if priced else list(keys)
    return [k for k, _ in priced] if any(s["open_count"] for _, s in priced) else list(keys)


def _totals(strategies: Sequence[dict], decays: Sequence[paper_decay.Decay], expired: int = 0,
            unpriced: int = 0, closed: int = 0) -> dict:
    """The exact sums over every strategy that can be priced (the ``expired`` and ``unpriced`` ones left out are only
    counted, in one line). ``closed`` is the number of closed strategies the whole-paper total keeps (ADR-330 (15)).
    Unbooked and total are absent with the first absent strategy's reason, and Decay with the first absent book's
    reason: never a partial sum shown as a total (REQ-109 AC-5)."""
    got = book_totals([(s["booked"], s["unbooked"]) for s in strategies], [d.value for d in decays])
    paused = next((s for s in strategies if s["unbooked"] is None), None)
    missing = next((d for d in decays if d.value is None), None)
    booked, unbooked, total, decay = got.booked, got.unbooked, got.total, got.decay
    totals_reason = None if paused is None else (paused["pause_reason"] or paper.PRICES_NOT_LIVE)
    decay_reason = None if missing is None else missing.reason
    times = [s["as_of"] for s in strategies if s["unbooked"] is None and s.get("as_of") is not None]
    return {"totals_as_of": min(times) if times else None,
            "booked": _exact(booked), "booked_text": _signed(booked), "unbooked": _exact(unbooked),
            "unbooked_text": _signed(unbooked), "total": _exact(total), "total_text": _signed(total),
            "totals_reason": totals_reason, "totals_reason_text": reason_text(totals_reason),
            "decay": decay, "decay_text": _signed(decay), "decay_reason": decay_reason,
            "decay_reason_text": reason_text(decay_reason),
            "left_out_count": expired + unpriced, "left_out_text": _left_out_text(expired, unpriced),
            "closed_count": closed, "closed_text": _closed_text(closed),
            **_charges_total(strategies), **_after_total(strategies)}


def _held_words(value: Any) -> Any:
    """ADR-330 (81): a held position's reply says "P&L paused - prices not live", never "Paper P&L ...". The one place:
    every ``*_text`` field of a held reply that carries the paper pause sentence gets the held one."""
    if isinstance(value, Mapping):
        paper_line = reason_text(paper.PRICES_NOT_LIVE)
        return {k: (render_explanation("held_reason_prices_not_live")
                    if k.endswith("_text") and v == paper_line else _held_words(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_held_words(v) for v in value]
    return value


def _list_totals(strategies: Sequence[dict], decays: Sequence[paper_decay.Decay]) -> dict:
    """One group's header totals: D-40 (expired open contracts left out), AC-R06 (ADR-324) and ADR-330 (62) (unpriced
    books left out and counted), ADR-330 (15) (how many closed strategies are included)."""
    live = [i for i, s in enumerate(strategies) if not _expired_open(s)]
    kept = _priced(live, [strategies[i] for i in live], booked_alone=True)
    return _totals([strategies[i] for i in kept], [decays[i] for i in kept], len(strategies) - len(live),
                   len(live) - len(kept),
                   sum(1 for s in strategies if s["open_count"] == 0 or s["state"] == "EXITED"))


#: the figures that are absent when the paper group cannot be told apart (every other field of the totals is a count)
_TOTAL_FIGURES = tuple(name for name in PaperTotalsOut.model_fields
                       if name not in ("left_out_count", "left_out_text", "closed_count", "closed_text"))


def _totals_by_kind(strategies: Sequence[dict], decays: Sequence[paper_decay.Decay],
                    held_ids: Collection[int]) -> tuple[dict, dict | None]:
    """ADR-330 (80): (Paper P&L, Held at my broker P&L). Held = a stored held entry (ADR-292), so it needs no kind
    read; paper = a row whose kind is exactly "paper". A row of unknown kind that is not held is never counted as
    paper, and then no paper figure is stated at all (never a partial sum, REQ-109 AC-5). The held totals are None when
    nothing is held."""
    def group(chosen: Callable[[dict], bool]) -> tuple[list[dict], list[paper_decay.Decay]]:
        picked = [(s, d) for s, d in zip(strategies, decays, strict=True) if chosen(s)]
        return [s for s, _ in picked], [d for _, d in picked]

    held = group(lambda s: s["strategy_id"] in held_ids)
    paper_rows = group(lambda s: s["strategy_id"] not in held_ids and position_kind.is_paper(s["position_kind"]))
    totals = _list_totals(*paper_rows)
    if any(s["strategy_id"] not in held_ids and s["position_kind"] == position_kind.UNKNOWN for s in strategies):
        totals |= dict.fromkeys(_TOTAL_FIGURES) | {"closed_count": 0, "closed_text": None,
                                                   # the reviewed sentence of an unreadable kind: no bare dash
                                                   "totals_reason_text": position_kind.line_of(position_kind.UNKNOWN)}
    return totals, _held_words(_list_totals(*held)) if held[0] else None


@dataclass(frozen=True)
class TodayItem:
    """One strategy for the Today total: its figures (as the list builds them), decay, first and closing order times and
    its scenario marker. ``closed`` is None while any leg is open."""
    figures: dict
    decay: paper_decay.Decay
    opened: datetime.datetime
    closed: datetime.datetime | None
    scenario_id: str | None


def _today_item(figures: dict, decay: paper_decay.Decay, book: paper_store.UserBook) -> TodayItem:
    times = [o.order.placed_at for o in book.orders]
    return TodayItem(figures, decay, min(times), max(times) if figures["open_count"] == 0 else None, book.scenario_id)


def today_day(snapshots: Sequence[Any], answered: datetime.datetime) -> datetime.date:
    """D-68: "the current trading day in IST": the India date of the newest market snapshot (``_book_day``'s rule,
    so on a weekend or holiday it is the last session's day); with no snapshot, the answer's own India date."""
    days = [_today(s) for s in snapshots if s is not None]
    return max((d for d in days if d is not None), default=answered.astimezone(paper.IST).date())


def today_totals(items: Sequence[TodayItem], day: datetime.date) -> dict:
    """D-68 (ADR-320 point 6): the sums of ``_totals`` (the function the header already reads, so one reader; exact
    Decimal) over the REAL strategies opened or closed on ``day`` (the India date). A scenario strategy is left out;
    so is a trade opened on an earlier day that is still open or was closed on an earlier day. A paused strategy
    pauses the figure
    (REQ-109 AC-5: absent with the reason, never partial). Nothing today: count 0 and the sentence, no figure."""
    def on_day(at: datetime.datetime | None) -> bool:
        return at is not None and at.astimezone(paper.IST).date() == day
    chosen = [x for x in items if x.scenario_id is None and (on_day(x.opened) or on_day(x.closed))]
    kept = _priced(chosen, [x.figures for x in chosen])  # AC-R06: ADR-324's rule, not (62): Today has no left-out line
    out = _totals([x.figures for x in kept], [x.decay for x in kept], 0, len(chosen) - len(kept))
    return out | {"count": len(chosen), "empty_text": None if chosen else render_explanation("paper_today_none")}


def _left_out_text(expired: int, unpriced: int) -> Any:
    """The count line of the header (ADR-324 (1)): the reason is expiry, no live price, or both."""
    count = expired + unpriced
    if count == 0:
        return None
    if expired and unpriced:
        return render_explanation("paper_totals_left_out_mixed", count=count)
    if expired:
        return render_explanation("paper_totals_left_out_one") if count == 1 else render_explanation(
            "paper_totals_left_out_many", count=count)
    return render_explanation("paper_totals_left_out_unpriced_one") if count == 1 else render_explanation(
        "paper_totals_left_out_unpriced_many", count=count)


def _closed_text(count: int) -> Any:
    """P11: the sentence saying how many closed strategies the Paper totals include; absent when none."""
    if count == 0:
        return None
    return render_explanation("paper_totals_closed_one") if count == 1 else render_explanation(
        "paper_totals_closed_many", count=count)


def _after_total(strategies: Sequence[dict]) -> dict:
    """The sum of every strategy's after figure (ofo.engine.extremes_charges.sum_after_charges): absent with the first
    absent strategy's reason, never partial."""
    got = sum_after_charges([BookAfterCharges(s["total"], s["total_after"], s["charges_paid"], s["charges_to_close"],
                                              s["after_charges_reason"]) for s in strategies])
    unbooked = None if any(s["unbooked_after"] is None for s in strategies) else sum(
        (Decimal(s["unbooked_after"]) for s in strategies), Decimal(0))  # never a partial sum
    booked, booked_why = sum_booked_after([
        (None if s["booked_after"] is None else Decimal(s["booked_after"]),
         s.get("booked_after_reason") or s["after_charges_reason"]) for s in strategies])
    return {"total_after": _exact(got.total_after), "total_after_text": _signed(got.total_after),
            "booked_after": _exact(booked), "booked_after_text": _signed(booked),
            "booked_after_reason": booked_why, "booked_after_reason_text": reason_text(booked_why),
            "unbooked_after": _exact(unbooked), "unbooked_after_text": _signed(unbooked),
            "charges_paid": _exact(got.paid), "charges_paid_text": _paid_text(got.paid),
            "charges_to_close": _exact(got.open_exit),
            "charges_to_close_text": None if got.open_exit is None else render_explanation(PAPER_CHARGES,
                                                                                            amount=got.open_exit),
            "after_charges_reason": got.reason, "after_charges_reason_text": reason_text(got.reason)}


def _charges_total(strategies: Sequence[dict]) -> dict:
    """The sum of every strategy's shown Charges; absent with the first absent strategy's reason (never partial)."""
    total = charges_sum([s["charges"] for s in strategies])
    reason = next((s["charges_reason"] for s in strategies if s["charges"] is None), None)
    text_ = None if total is None else render_explanation(PAPER_CHARGES, amount=total)
    return {"charges": _exact(total), "charges_text": text_,
            "charges_reason": reason, "charges_reason_text": reason_text(reason)}


def _check_price(price: Decimal, *, held: bool = False) -> None:
    """REQ-109 AC-1: above 0, a multiple of 0.05, within the column (the reason text is the catalogue's). ``held``: a
    position held at the user's broker takes the broker's average price, at most two decimals (ADR-334, proposed)."""
    if not (is_average_price(price) if held else is_typed_price(price)):
        raise StrategyRefused("paper_price_invalid")


async def _server_exit_prices(ctx: MarketContext | None, feed: LiveFeed | None, underlying: str,
                              orders: Sequence[Any], state: Mapping[int, tracked_contracts.TrackedContract]
                              ) -> dict[int, Decimal]:
    """C10 (REQ-109 AC-4, ADR-008): order index -> the price the SERVER reads now for every `exit` order: the
    live price of that leg's OWN contract (``feed_key``; ``paper.leg_price``; ADR-212: never a closing price, an
    after-hours fill is refused before this runs). Answer states: no exit -> {} and no read; no market context ->
    tracking_not_connected; a contract not live (token reassigned, delisted, retired, missing) ->
    tracking_exit_contract_not_live; a leg with no live price (missing, failed read) ->
    tracking_exit_prices_not_live; nothing is written on any refusal. The browser's price is never used."""
    exits = [(i, state[o.contract_id]) for i, o in enumerate(orders) if o.kind == "exit"]
    if not exits:
        return {}
    keys = [c.feed_key for _, c in exits]
    # the one live exit read (paper_exit.live_exit_prices): the refusals and their order are the ones named above
    live = await paper_exit.live_exit_prices(
        ctx, feed, underlying, [None] if None in keys else sorted(set(keys)))  # type: ignore[type-var]
    if isinstance(live, may_act.Refused):
        may_act.require(live)
    return {i: live[c.feed_key].price for i, c in exits}  # type: ignore[index, misc] - priced: price set


async def entry_facts(ctx: MarketContext | None, underlying: str, orders: Sequence[Any],  # noqa: PLR0913
                      state: Mapping[int, tracked_contracts.TrackedContract],
                      confirmed: bool = False, feed: Any = None) -> EntryFacts | None:
    """ADR-243 + ADR-270 (1): the entry facts this fill would store if it is the strategy's first
    (``paper_store.place`` decides), through the one first-fill reader ``adjustment_readers.entry_facts_now``: the
    index's live spot now, each side's sold strike among the opening orders and the entry ATM IV. Answer states: not
    connected, no quote, or a quote that is not a positive price -> None (nothing stored; "Entry distance" then refuses
    this strategy's rolls by name, never a guessed spot); no IV readable -> the facts with no IV. ``confirmed``: the
    trader's "prices are not live" tick (ADR-330 (28), (39)): only then may a STALE index value start the facts.
    ``feed`` (FR 3.3): the route's live feed, so an index nobody holds yet is held until its first quote, and the
    feed being down with ``confirmed`` stores the held index value (``entry_facts_now``)."""
    from ofo_app.adjustment_readers import entry_facts_now  # noqa: PLC0415 - the readers import the route layer
    sold = [state[o.contract_id].stored.listed.contract for o in orders  # type: ignore[union-attr] - resolved above
            if o.side == "SELL" and o.kind != "exit"]
    return await entry_facts_now(ctx, underlying, sold, confirmed=confirmed, feed=feed)


async def _record_held(db: Any, strategy_id: int, held: HeldIn | None) -> None:
    if held is not None:
        await held_entry_store.record(db, strategy_id, held.entry_at, held.broker)


def _check_held(held: HeldIn | None, first: bool, orders: Sequence[Any], state: Mapping[int, Any],
                placed_at: datetime.datetime) -> None:
    """ADR-292 (2): a held entry is the first basket and all `open`; its time is not after now and not after the
    earliest leg expiry (its date in IST). Refused by name; nothing is stored. No held block: nothing to check."""
    if held is None:
        return
    if not first or any(o.kind != "open" for o in orders):
        raise StrategyRefused("held_entry_not_a_first_open_basket")
    if held.entry_at > placed_at:
        raise StrategyRefused("held_entry_later_than_now")
    earliest = min(state[o.contract_id].stored.listed.contract.expiry for o in orders)
    if held.entry_at.astimezone(IST).date() > earliest:
        raise StrategyRefused("held_entry_after_expiry", message=render("held_entry_after_expiry", expiry=earliest))


def _refuse_duplicate_legs(underlying: str, orders: Sequence[PaperOrderIn], state: Mapping[int, Any]) -> None:
    """ADR-319 (3): two opening orders on one contract and side are a kept duplicate leg; refused with the gate's own
    sentence (engine.duplicate_leg.paper_duplicate_leg). A buy and a sell of one contract stay two legs (REQ-030
    AC-11). Exits never count."""
    legs = []
    for o in orders:
        if o.kind == "exit":
            continue
        c = state[o.contract_id].stored.listed.contract
        legs.append(Leg(Action(o.side), Instrument(c.instrument_type), c.strike, c.expiry, o.quantity, o.price))
    failure = paper_duplicate_leg(legs, underlying)
    if failure is not None:
        raise StrategyRefused("gate_duplicate_leg", message=failure)


async def _refuse_take_profit_at_loss(db: Any, user_ref: str, strategy_id: int, approach_id: str,  # noqa: PLR0913
                                      ctx: MarketContext | None, rates: ChargeRates | None,
                                      tracked_reader: TrackedReader) -> None:
    """ADR-326 (1): the preferences and the default roll basis are read here only for a Take profit (the basis is not
    used by A-24 / A-25), then ``adjustment.refuse_take_profit_at_loss`` asks the offer's own build path."""
    from ofo.adjustment.preferences import from_values  # noqa: PLC0415 - only a Take profit basket needs it

    from ofo_app import adjustment_check as check  # noqa: PLC0415 - it imports the route layer
    from ofo_app.routes.adjustment import refuse_take_profit_at_loss  # noqa: PLC0415 - as above
    from ofo_app.user_preferences_store import values_for  # noqa: PLC0415 - as above
    prefs = from_values(await values_for(db, user_ref))
    await release_connection(db)  # FD3 item 4: the offer's build path waits on the feed and the market
    await refuse_take_profit_at_loss(approach_id, strategy_id, tracked_reader, ctx,
                                     rates if isinstance(rates, ChargeRates) else None, prefs,
                                     check.basis_in_force(None, None, None))


#: ADR-330 (64), the stated exception to (58): the position kinds that offer no paper exit and no paper stop (the one
#: rule, ``position_kind.kind_of``, names them)
_NO_PAPER_ACTION_KINDS = frozenset({"unknown"})  # Lane R1 (73): real is no longer here; unknown: fail closed


async def _refuse_real_position(db: Any, strategy_id: int) -> str:
    """Lane R1 (ADR-330 (73), withdraws (64)): the ONE kind read of a door, BEFORE its commit; that read decides and the
    answer built after the commit reuses it (RA N7). A real position takes the same exit, stop and orders as paper (they
    are stored as records, nothing is sent); only a kind that could not be read is refused (fail closed: 503, nothing
    stored). Returns the kind it read."""
    try:
        kind = (await store.kinds_of(db, [strategy_id])).get(strategy_id)
    except SQLAlchemyError:  # FD5 D (F4): a failed kind read refuses with a catalogue sentence (nothing stored)
        raise StrategyRefused("user_input_request_not_available", Failure.UPSTREAM_BUSY) from None
    if not position_kind.is_known(kind):
        raise StrategyRefused("user_input_request_not_available", Failure.UPSTREAM_BUSY)
    return kind


async def _records_door(db: Any, strategy_id: int, kind: str) -> bool:
    """Lane R1: whether this basket is stored as RECORDS only (no book to write). A real position sent from the app has
    no book: always. A held position (ADR-292 (4): the user records each broker change, exit included, with the paper
    forms) writes its own book, so any basket (an adjustment's exit + add too) takes the book's path and is ALSO noted
    as records (``_note_records``). Nothing is sent to a broker on either path (ADR-281)."""
    if not position_kind.takes_records(kind):
        return False
    return not await store.is_held(db, strategy_id)


async def _note_records(db: Any, user_ref: str, strategy_id: int, orders: Sequence[Any], facts: tuple) -> None:
    """A held position's action, already written to its own book in this transaction, is also noted as one record per
    action: the row's "Not sent to Zerodha" line (ADR-330 (73)). ``facts``: the server's exit prices (empty for a held
    position: its typed price stands, ADR-330 (79)), the time, the request key."""
    exit_prices, at, key = facts
    for action in dict.fromkeys(o.kind for o in orders):
        legs = [real_action_store.Leg(o.contract_id, o.side, o.quantity, exit_prices.get(i, o.price))
                for i, o in enumerate(orders) if o.kind == action]
        await real_action_store.record(db, user_ref=user_ref, strategy_id=strategy_id, action=action, legs=legs,
                                       stored_at=at, request_key=key)


async def _real_fields(db: Any, strategy_id: int, user_ref: str, kind: str | None, key: Any = None) -> dict[str, Any]:
    """Lane R1: the contract fields of an answer (``position_kind``, ``position_kind_text``, ``stored_not_sent``,
    ``record``) from the kind the door read BEFORE its commit (no second kind read here). ``record`` is the newest
    record of the request key when the request had one, else the strategy's newest. A failed records read leaves
    ``record`` out (the action is still reported as stored): never a 5xx after a commit."""
    out: dict[str, Any] = {"position_kind": kind, "position_kind_text": position_kind.line_of(kind or "unknown")}
    if not position_kind.takes_records(kind):
        return out
    out["stored_not_sent"] = True
    try:
        async with db.begin_nested():
            keyed = await real_action_store.for_key(db, user_ref, str(key)) if key is not None else ()
            newest = keyed[-1] if keyed else await real_action_store.latest(db, strategy_id)
    except SQLAlchemyError:
        _LOG.warning("records of strategy %s could not be read for the answer", strategy_id, exc_info=True)
        return out
    out["record"] = real_action_store.record_out(newest)
    return out


@router.post("/paper/strategies/{strategy_id}/orders", status_code=201, response_model=PaperBookOut,
             dependencies=[Depends(_stamp_request), Depends(guard_paper_order),
                           Depends(guard_paper_outcome, scope="function")])  # IC e2e 5
async def place_paper_orders(strategy_id: int, body: PaperOrdersIn,  # noqa: PLR0913 - FastAPI dependencies
                             db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                             ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                             feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                             now: Annotated[AnswerClock, Depends(get_answer_clock)],
                             rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
                             tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
                             settings: Annotated[Mapping[str, Decimal], Depends(get_calc_settings)],
                             keys: Annotated[request_key.KeyStore, Depends(request_key.get_key_store)],
                             request: Request = None  # type: ignore[assignment]  # a direct call has none
                             ) -> PaperBookOut:
    """The order door. With ``client_request_id`` the request is de-duplicated (ADR-017): the first request places; a
    repeat of the same key, strategy and orders answers the first result and stores nothing; see ``request_key``."""
    entered = _monotonic()  # FD5 N5: the deadline counts from the request's entry, not after the key lookup
    arrived = getattr(getattr(request, "state", None), "arrived_at", entered)  # RA F-1: before the dependencies
    stored = await _load_strategy(db, user_ref, strategy_id)
    kind = await _refuse_real_position(db, strategy_id)  # Lane R1: the ONE kind read; before any key is claimed
    to_records = await _records_door(db, strategy_id, kind)  # a sent basket: a record, not an order
    shown = "paper" if kind == "none" else kind  # the first paper order makes it paper (the store writes the tag)
    key = body.client_request_id
    sent = {} if key is None else body.model_dump(mode="json", exclude={"client_request_id", "exit_alert_id"})
    if key is not None:
        # FD3 item 2: the durable record first (the record of truth); Redis is the fast path for "still running"
        recorded = await request_key.lookup(db, user_ref, key, strategy_id, sent)
        if recorded is not None:  # a repeat of a request that committed: its result, nothing stored
            return await _read_back_after_store(lambda: _stored_answer(
                db, stored, user_ref, shown, key, (ctx, feed, now(), rates), recorded.get("cancelled_stops", [])))
        first = await request_key.begin(keys, user_ref, key, strategy_id, sent)
        if first is not None:  # a repeat: the first result, nothing stored
            return await _read_back_after_store(lambda: _stored_answer(
                db, stored, user_ref, shown, key, (ctx, feed, now(), rates),
                first.get("result", {}).get("cancelled_stops", [])))
    stage: dict[str, Any] = {"commit_started": False, "key": key, "sent": sent, "records": to_records,
                             "noted": position_kind.takes_records(kind) and not to_records,
                             "deadline": arrived + COMMIT_DEADLINE_S}
    try:
        placed_at, cancelled = await _place_orders(db, strategy_id, stored, body, (
            user_ref, ctx, feed, now, rates, tracked_reader, settings), stage)
    except request_key.Repeated as same_key:  # another request with this key committed first: nothing stored
        await db.rollback()
        stops = same_key.result.get("cancelled_stops", [])
        await request_key.finish(keys, user_ref, key, request_key.done(strategy_id, sent, {"cancelled_stops": stops}))
        return await _read_back_after_store(
            lambda: _stored_answer(db, stored, user_ref, shown, key, (ctx, feed, now(), rates), stops))
    except BaseException:
        if key is not None and not stage["commit_started"]:  # refused with nothing stored: the key is free again
            await request_key.free(keys, user_ref, key)
        raise  # an unknown commit leaves the key claimed until it expires: a repeat is never placed twice

    async def _finish() -> PaperBookOut:  # everything after the commit, inside the one unknown-result wrapper
        if key is not None:
            await request_key.finish(keys, user_ref, key,
                                     request_key.done(strategy_id, sent, {"cancelled_stops": cancelled}))
        return await _answer(db, stored, user_ref, shown, key, (ctx, feed, placed_at, rates), cancelled)
    return await _read_back_after_store(_finish)


class StoredReadBackFailed(RuntimeError):
    """The orders are stored (committed) but the answer could not be built. Never a refusal: the 500 answer reaches the
    page as an unknown result (``paperPostOutcome``: any 5xx), which keeps its lock and key and invites no retry."""


async def _read_back_after_store(build: Callable[[], Awaitable[PaperBookOut]]) -> PaperBookOut:
    """ADR-016/017, ADR-330 (74): every step after the commit of the order door runs here, so a failure in it (a
    statement timeout 57014 or a lock wait, which the error door would answer 409 store_busy "nothing was changed")
    answers as an unknown result, never a refusal 4xx. The raise is outside the ``except`` so the busy-store chain
    walk finds no DB error."""
    try:
        return await build()
    except Exception:  # noqa: BLE001 - any failure after the commit, see the docstring
        _LOG.error("paper orders stored but the answer could not be built", exc_info=True)
        failed = True
    if failed:
        raise StoredReadBackFailed("the orders were stored; the answer could not be built")
    raise AssertionError("unreachable")  # pragma: no cover


def _no_paper_book(stored: Any, at: datetime.datetime, cancelled: Sequence[Mapping[str, Any]]) -> PaperBookOut:
    """Lane R1: the answer for a REAL position that has no paper book (a sent basket): no figure of the app's own (the
    quantity and P&L are the broker's), the state PAUSED, the one status word. Every required figure is absent."""
    required = {k: None for k, f in PaperBookOut.model_fields.items() if f.is_required()}
    return PaperBookOut.model_validate(required | {
        "strategy_id": stored.id, "name": sf.shown_name(stored.name), "underlying": stored.saved.definition.underlying,
        "answered_at": at, "orders": [], "positions": [], "status_word": store.status_word(stored.status, True),
        "state": "PAUSED", "booked": Decimal(0), "booked_text": render_explanation("cell_dash"),
        "cancelled_stops": list(cancelled), "held": None})


async def _answer(db: Any, stored: Any, user_ref: str, kind: str, key: Any, deps: tuple,  # noqa: PLR0913
                  cancelled: Sequence[Mapping[str, Any]]) -> PaperBookOut:
    """The order door's answer: the paper book as it stands plus the contract fields (Lane R1). For a real position the
    book is whatever paper orders exist (none for a sent basket): the shown quantity and P&L are never changed by a
    record; the word is the one status word (an order exists): Running until the broker shows it closed."""
    ctx, feed, at, rates = deps
    orders = await paper_store.load(db, stored.id)
    out = (await _book(db, stored, orders, ctx, feed, at, rates, cancelled=cancelled) if orders
           else _no_paper_book(stored, at, cancelled))
    fields = await _real_fields(db, stored.id, user_ref, kind, key)
    kept = {name: value for name, value in out if name in out.model_fields_set}  # rebuilt by validation (frozen)
    return PaperBookOut.model_validate({**kept, **fields})


async def _stored_answer(db: Any, stored: Any, user_ref: str, kind: str, key: Any, deps: tuple,  # noqa: PLR0913
                         kept: Sequence[Mapping[str, Any]]) -> PaperBookOut:
    """A repeat of a stored request: the first request's cancelled stops, then the same answer."""
    return await _answer(db, stored, user_ref, kind, key, deps, await _replayed_stops(db, stored, kept))


async def _replayed_stops(db: Any, stored: Any, kept: Sequence[Mapping[str, Any]]) -> list[dict]:
    """FD3 item 2: the stops the FIRST request cancelled, as its record kept them (contract id and level; the leg's
    words came back from JSON as a plain string, which a typed text slot refuses). The words are made again from the
    contract by the one resolver (``_stops_out``), so a repeat answers what the first reply said."""
    return await _stops_out(db, stored, {}, [SimpleNamespace(contract_id=int(k["contract"]), level=Decimal(k["level"]))
                                             for k in kept])


async def _stops_out(db: Any, stored: Any, state: Mapping[int, Any], cancelled: Sequence[Any]) -> list[dict]:
    """The cancelled leg stops as the reply shows them (leg, contract id, level as text); a contract the basket did not
    carry is resolved by the one resolver."""
    missing = sorted({t.contract_id for t in cancelled if t.contract_id not in state})
    names = dict(state) | {c.contract_id: c for c in await tracked_contracts.resolve(db, missing)} if missing else state
    return [{"leg": _leg_name(names, stored, t), "contract": t.contract_id, "level": format(t.level, "f")}
            for t in cancelled]


def _settled_worthless(contract: tracked_contracts.TrackedContract) -> tuple[str, datetime.datetime, str]:
    """ADR-362 (4): (kind, placed at, reason) of an expired leg recorded at 0: the book's own ``settle`` order (the kind
    that may carry 0, migration 0030; no brokerage), at the close of the expiry day, as the settlement job writes it."""
    expiry = contract.stored.listed.contract.expiry  # type: ignore[union-attr]
    return "settle", expired_legs.settle_time(expiry), str(render_explanation("paper_settle_reason_typed"))


async def _check_whole_quantity(db: Any, strategy_id: int, orders: Sequence[PaperOrderIn],
                                state: Mapping[int, tracked_contracts.TrackedContract]) -> None:
    """A contract settles once (migration 0030), so a leg recorded at 0.00 is recorded whole. More than is open is the
    store's own refusal. Read under the strategy's row lock."""
    book = _paper(await paper_store.load(db, strategy_id))
    net = {int(p.instrument_id): abs(p.net_quantity) for p in net_positions(book, {}).positions} if book else {}
    for o in orders:
        if o.quantity < net.get(o.contract_id, 0):
            raise StrategyRefused("expired_leg_zero_whole_quantity", message=render(
                "expired_leg_zero_whole_quantity", contract=display_contract(_identity(state[o.contract_id]))))


async def _place_orders(  # noqa: C901, PLR0912, PLR0913, PLR0915
        db: Any, strategy_id: int, stored: Any, body: PaperOrdersIn, deps: tuple, stage: dict
        ) -> tuple[datetime.datetime, list[dict]]:
    """The order door's body: every refusal, the store and the commit. Returns the time it placed at and the stops it
    cancelled (read in the transaction that cancelled them); ``stage['commit_started']`` is set just before the commit
    (from there the outcome is unknown to the caller until it returns)."""
    user_ref, ctx, feed, now, rates, tracked_reader, settings = deps
    # ADR-330 (79): a position held at the user's broker (ADR-292) books the price the user typed for an exit too (and
    # the exit half of a roll). Every other exit's price is the server's (C10).
    held_position = bool(stage.get("noted"))
    held = held_position or body.held is not None  # ADR-334: typed prices of a held position are averages
    contracts = await tracked_contracts.resolve(db, sorted({o.contract_id for o in body.orders}))
    state = {c.contract_id: c for c in contracts}
    judged_at = now()
    # ADR-362 (4): a held leg that expired worthless is recorded at 0.00; never a live leg, never a paper one
    worthless = {i for i, o in enumerate(body.orders) if held_position and o.kind == "exit" and o.price == 0
                 and expired_legs.is_past_expiry(state[o.contract_id], judged_at)}
    for i, order in enumerate(body.orders):
        if i in worthless:
            continue
        if held_position and order.kind == "exit":
            _check_price(order.price, held=True)  # required, above 0: never a silent server price
        elif order.kind != "exit" and order.price > 0:  # 0 or less: below
            _check_price(order.price, held=held)
    for order in body.orders:  # Lane K item 4 (T3-13): a price of 0 or below is refused naming the leg
        if order.kind != "exit" and order.price <= 0 and state[order.contract_id].stored is not None:
            raise StrategyRefused("paper_entry_price_not_above_zero", message=render(
                "paper_entry_price_not_above_zero", contract=display_contract(_identity(state[order.contract_id]))))
    # a contract unknown to the catalogue never reaches the store; a new position needs a live contract (an exit of one
    # that expired is allowed: it only closes what is open)
    if any(state[o.contract_id].stored is None or (o.kind != "exit" and state[o.contract_id].state != "live")
           for o in body.orders):
        raise StrategyRefused("paper_contract_not_tradable")
    # a strategy is on one index (ADR-007 Q34, ADR-330 (16)): no order opens another index's contract. An exit is not
    # refused here: it only closes what is open (the store refuses a larger one).
    if any(o.kind != "exit" and state[o.contract_id].stored.listed.contract.name != stored.saved.definition.underlying
           for o in body.orders):
        raise StrategyRefused("strategy_underlying_mismatch")
    _refuse_duplicate_legs(stored.saved.definition.underlying, body.orders, state)  # ADR-319 (3)
    if body.approach_id is not None:  # ADR-326 (1): the offer's own build path decides, before any price read
        await release_connection(db)  # FD3 item 4: the offer's own build path waits on the feed; no connection held
        await _refuse_take_profit_at_loss(db, user_ref, strategy_id, body.approach_id, ctx, rates, tracked_reader)
    placed_at = now()
    may_act.refuse_unless_allowed(ctx, "place", placed_at)  # ADR-212: before any price read
    await release_connection(db)  # only reads so far (the strategy row lock is taken in place_checked, below)
    # ADR-330 (79): a held exit reads no leg price, as the held entry door reads none; {} = the typed price is booked
    exit_prices = ({} if held_position else
                   await _server_exit_prices(ctx, feed, stored.saved.definition.underlying, body.orders, state))
    # only a strategy with no paper order yet can be at its first fill (a book never shrinks): a later fill reads no IV
    records = stage.get("records", False)  # Lane R1: a real action is stored as a record, never a paper order
    if records and body.held is not None:
        raise StrategyRefused("held_entry_not_a_first_open_basket")  # a held block is a first paper basket's
    first = not records and not await paper_store.tracked_ids(db, [strategy_id])
    _check_held(body.held, first, body.orders, state, placed_at)
    await release_connection(db)  # I-47: tracked_ids above checked a connection out again; the entry IV read waits
    entry = (await entry_facts(ctx, stored.saved.definition.underlying, body.orders, state,
                               confirmed=body.prices_not_live_confirmed, feed=feed) if first else None)
    # I-158: the armed set is read UNDER the strategy row lock (taken here, kept to the commit), so no other writer that
    # takes the lock can cancel one between this read and the read-back that names the cancelled stops
    await store.lock_strategy(db, user_ref, strategy_id)
    if stage.get("key") is not None:  # FD3 item 2: the durable claim, in THIS transaction (commits with the orders)
        await request_key.claim_in_transaction(db, user_ref, stage["key"], strategy_id, stage["sent"], "paper")
    if records:  # before the orphan sweep below: a real position has no paper book, so every stop of it looks orphaned
        return await _store_records(db, user_ref, strategy_id, body, (ctx, settings, placed_at, exit_prices, stored),
                                    stage)
    if worthless:
        await _check_whole_quantity(db, strategy_id, [body.orders[i] for i in sorted(worthless)], state)
    armed_before = await _armed_leg_stops(db, strategy_id)  # F3: the stops this request may cancel
    swept: list[int] = []  # FD5 2a: the ids the stale-stop sweep inside the fill cancels
    try:
        await _refuse_stale_exit(db, strategy_id, stored, body.orders, state)
        book = await paper_limit.place_checked(
            db, user_ref, strategy_id, [
                paper_store.NewOrder(o.contract_id, o.side, o.quantity, exit_prices.get(i, o.price), *(
                    _settled_worthless(state[o.contract_id]) if i in worthless else (o.kind, placed_at)))
                for i, o in enumerate(body.orders)],
            entry=entry, ctx=ctx, at=placed_at, reader=tracked_reader, rates=rates,
            settings=settings, swept=swept)  # ADR-243: entry only if first fill; the size check is the door's (Lane K)
        # #774: a leg stop whose contract this basket closes (a move: exit A + add A') goes now, in this transaction,
        # exactly as the confirm list said; nothing is re-pointed (its premium level means another thing on A')
        cancelled = await _cancel_leaving_stops(db, strategy_id, book, armed_before, swept)
        if held_position:  # ADR-333 (proposed): a leg this basket closes waits for no stop any more
            still = await real_action_store.still_open(db, strategy_id, stored.saved)
            known = {c.contract_id: c for c in await tracked_contracts.resolve(db, sorted(still))} if still else {}
            # ADR-362: only expired legs are left: no exit can act on them, so no reached stop waits for them either
            trading, _expired = expired_legs.split(still, known, placed_at)
            ended = await real_action_store.end_closed_waits(db, strategy_id, still if trading else {})
            touched = {o.contract_id for o in body.orders}  # a waiting stop of a leg THIS order closed is named too
            named = {t.id: t for t in (*(t for t in ended if t.kind == "leg_stop" and t.contract_id in touched),
                                       *cancelled)}
            cancelled = list({(t.contract_id, t.direction, t.level): t for t in named.values()}.values())
        new_ids = [o.id for o in book][-len(body.orders):]  # place inserts in order under the strategy's row lock
        for suggestion_id in dict.fromkeys(body.suggestion_ids):  # REQ-163 AC-1: same transaction, or nothing
            await playbook_store.link_orders(db, user_ref, strategy_id, suggestion_id, new_ids,
                                           body.basket_legs)
        if any(o.kind == "exit" for o in body.orders) and body.exit_alert_id is not None:  # ADR-330 (78)(b)
            await actionable_alerts.answer_by_exit(
                db, user_ref, strategy_id, body.exit_alert_id, placed_at,
                exited={o.contract_id for o in body.orders if o.kind == "exit"})
        # TR-006: the screens' exit button comes through here. AFTER the links, so the alert a basket answers reads
        # "acted on"; whatever is still open on a trade with no leg left is closed by the system, in this transaction
        await paper_exit.close_alerts_if_flat(db, user_ref, strategy_id, book, placed_at)
        # ADR-283 (1): the market at this basket's fill = every rule's starting point, in this transaction
        from ofo_app.adjustment_readers import record_basket_facts  # noqa: PLC0415 - the readers import the routes
        await record_basket_facts(db, ctx, feed, strategy_id, (
            stored.saved.definition.underlying, book, placed_at,
            {o.contract_id: exit_prices.get(i, o.price) for i, o in enumerate(body.orders)},
            body.prices_not_live_confirmed))
        if body.held is not None and len(book) != len(body.orders):  # the store's own first-fill view, under its lock
            raise StrategyRefused("held_entry_not_a_first_open_basket")  # rolled back below: nothing stored
        await _record_held(db, strategy_id, body.held)  # ADR-292: the held row and its first basket: one transaction
        if first and body.held is None:  # ADR-358: a NEW trade only, for a user who turned it on
            await auto_plan.attach_to_new_trade(db, user_ref, stored, book, ctx)
        if stage.get("noted"):  # a leg recorded at 0.00 needs nothing done in Kite: its settle row is the record
            await _note_records(db, user_ref, strategy_id, [o for i, o in enumerate(body.orders) if i not in worthless],
                                (exit_prices, placed_at, stage.get("key")))
        cancelled_out = await _stops_out(db, stored, state, cancelled)
        if stage.get("key") is not None:
            await request_key.finish_in_transaction(db, user_ref, stage["key"], {"cancelled_stops": cancelled_out})
        if _monotonic() > stage["deadline"]:  # R9: the page has given up by now; a late commit would surprise the user
            raise StrategyRefused("order_request_too_slow", Failure.CONFLICT)  # RA N5: its own cause, not a busy store
        stage["commit_started"] = True
        await db.commit()
    except store.StrategyStoreError as exc:
        await db.rollback()
        if exc.code == paper_store.EXIT_EXCEEDS_OPEN:
            raise StrategyRefused("paper_exit_exceeds_open") from None
        if exc.code in _LINK_REFUSAL:
            raise StrategyRefused(exc.code, _LINK_REFUSAL[exc.code], message=render(exc.code)) from None
        raise refused_answer(exc, 409) from None
    except Exception:
        await db.rollback()
        raise
    return placed_at, cancelled_out


async def _refuse_stale_exit(db: Any, strategy_id: int, stored: Any, orders: Sequence[PaperOrderIn],
                             state: Mapping[int, Any]) -> None:
    """#731: an exit prepared from an out-of-date screen is refused, naming what is open now. Called under the
    strategy's row lock, so two exits of the same lots cannot both pass."""
    seen = {o.contract_id: o.open_units for o in orders if o.kind == "exit" and o.open_units is not None}
    changed = await paper_limit.changed_since_shown(db, strategy_id, seen)
    if changed is None:
        return
    contract_id, now_open = changed
    name = display_contract(_identity(state[contract_id]))
    if now_open * seen[contract_id] < 0:  # the same number on the other side would read as "no change"
        raise StrategyRefused("paper_exit_open_flipped", Failure.CONFLICT, message=render(
            "paper_exit_open_flipped", contract=name))
    raise StrategyRefused("paper_exit_open_changed", Failure.CONFLICT, message=render(
        "paper_exit_open_changed", contract=name, now=abs(now_open), seen=abs(seen[contract_id])))


async def _store_records(db: Any, user_ref: str, strategy_id: int, body: PaperOrdersIn, deps: tuple,  # noqa: PLR0913
                         stage: dict) -> tuple[datetime.datetime, list[dict]]:
    """Lane R1 (ADR-330 (73), ADR-281): the real position's branch of ``_place_orders``. The same checks, then ONE
    record per action in ``real_action_records`` (never a paper order, never a broker call), the request key's own
    result in the same transaction, the same deadline and the same commit rules. A stored exit cancels the stops it
    covers (review F1: a stop left armed after the user closed the leg would alert "place it in Kite" for a position
    that is gone); it links no suggestion (those read the paper book, which a real position does not have). Returns the
    time and the leg stops it cancelled."""
    ctx, settings, placed_at, exit_prices, stored = deps
    try:
        await paper_limit.record_checked(
            db, user_ref, strategy_id,
            [real_action_store.Draft(o.contract_id, o.side, o.quantity, exit_prices.get(i, o.price), o.kind, placed_at)
             for i, o in enumerate(body.orders)],
            ctx=ctx, at=placed_at, settings=settings, request_key=stage.get("key"))
        cancelled = await _cancel_covered_stops(db, strategy_id, stored)
        closing = {o.contract_id for o in body.orders if o.kind == "exit"}
        if closing:
            if body.exit_alert_id is not None:  # first: the asked alert takes the user's "exit" (ADR-330 (78)(b))
                await actionable_alerts.answer_by_exit(db, user_ref, strategy_id, body.exit_alert_id, placed_at,
                                                       exited=closing)
            await paper_exit.close_alerts_after_records(db, user_ref, strategy_id, placed_at)  # ADR-359
        cancelled_out = await _stops_out(db, stored, {}, cancelled)
        if stage.get("key") is not None:
            await request_key.finish_in_transaction(db, user_ref, stage["key"], {"cancelled_stops": cancelled_out})
        if _monotonic() > stage["deadline"]:  # R9: the page has given up by now; a late commit would surprise the user
            raise StrategyRefused("order_request_too_slow", Failure.CONFLICT)
        stage["commit_started"] = True
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    return placed_at, cancelled_out


async def _cancel_covered_stops(db: Any, strategy_id: int, stored: Any) -> list[Any]:
    """Lane R1 (review F1 and the three blockers; Q2 interim): after a REAL position's record is stored, disarm every
    stop that no longer applies, in the same transaction, by the ONE still-open rule (``real_action_store.still_open``:
    the plan's legs minus every exit and fired-stop record, by quantity): no leg open disarms every stop, a leg with no
    units left disarms its leg stops, a leg with units left keeps its stop. Exit in one press or in several: the same
    answer. Returns the leg stops cancelled (the answer lists them as paper's does)."""
    still = await real_action_store.still_open(db, strategy_id, stored.saved)
    return [t for t in await real_action_store.disarm_closed(db, strategy_id, still) if t.kind == "leg_stop"]


class ExitRiskOut(ApiModel):
    """ADR-256: the answer for a prepared basket in three states (``no`` only when proven), the book's Max Loss before /
    after when the answer is yes and they are known, and the one factual warning line."""
    state: Literal["yes", "no", "cannot_tell"]
    max_loss_before: Extreme
    max_loss_after: Extreme
    warning_text: CatalogueText | None
    #: ADR-330 (55): a leg stop that leaves a sold option bare answers three lines, each its own fact, built here (the
    #: page prints them as sent); ``warning_text`` is the same lines joined by newlines. None for every other answer.
    warning_lines: list[CatalogueText] | None = None
    #: FD2 item 4: the server's own aware clock when this answer was made, so the dialog tells the age of a price
    #: against it, never the browser's clock. Filled by the exit-risk answer.
    server_time: datetime.datetime | None = None


_UNPRICED = Decimal("0.05")  # placeholder order price only; the engine is told priced=False


def _stamped[ReplyT: ApiModel](answer: ReplyT, at: datetime.datetime) -> ReplyT:
    """FD2 item 4: the same reply plus the server's clock (rebuilt by validation, as ``echo_seq``; set fields only)."""
    kept = {name: value for name, value in answer if name in answer.model_fields_set}
    return type(answer).model_validate({**kept, "server_time": at})


def _exit_risk_answer(state: Literal["yes", "no", "cannot_tell"]) -> ExitRiskOut:
    return ExitRiskOut(state=state, max_loss_before=None, max_loss_after=None, warning_text=None)


async def _record_exit_warning(db: Any, user_ref: str, strategy_id: int, stored: Any,  # noqa: PLR0913
                               basket: Sequence[Any], at: datetime.datetime) -> str | None:
    """ADR-330 (71), proposed reading: a typed-in or sent position's exit is warned, never refused: the sentence naming
    the sold options left with no bought option, and how many lots. None = nothing to warn of."""
    if not any(o.kind == "exit" and o.side == "SELL" for o in basket):
        return None
    if not position_kind.takes_records((await store.kinds_of(db, [strategy_id])).get(strategy_id)):
        return None
    held = await paper_limit.open_units_for_user(db, user_ref, strategy_id)
    state = {c.contract_id: c for c in await tracked_contracts.resolve(
        db, sorted(set(held) | {o.contract_id for o in basket}))}
    if any(c.stored is None for c in state.values()):
        return None
    underlying = stored.saved.definition.underlying
    terms, names, lots = {}, {}, {}
    for cid, found in state.items():
        _, instrument, strike, expiry = _identity(found)
        terms[str(cid)] = ContractTerms(instrument, strike, expiry)
        names[str(cid)] = display_contract((underlying, instrument, strike, expiry))
        lots[str(cid)] = found.stored.listed.contract.lot_size
    try:
        was = paper_limit.open_position_orders(held, _UNPRICED, at)
        new = [PaperOrder(str(o.contract_id), o.side, o.quantity, _UNPRICED, o.kind, at) for o in basket]
        dead = {o.instrument_id for o in was if o.side == "SELL" and paper_limit.cannot_be_traded(
            state[int(o.instrument_id)].state, (underlying, terms[o.instrument_id].instrument,
                                                terms[o.instrument_id].strike, terms[o.instrument_id].expiry), at)}
        was, new = ([o for o in rows if o.instrument_id not in dead] for rows in (was, new))
        grew = paper_limit.bare_grown(was, new, terms)
        after = net_positions([*was, *new], {}).positions
    except (ValueError, KeyError):
        return None
    bare = [p.instrument_id for p in after if p.net_quantity < 0
            and (terms[p.instrument_id].instrument, terms[p.instrument_id].expiry) in grew]
    if not bare:
        return None
    count = sum(grew[kind] for kind in grew) // lots[bare[0]]
    return render_explanation("exit_record_leaves_sold_bare", lots=count, legs=tuple(str(names[c]) for c in bare))


def _stop_line(before: Decimal, after: Decimal | str) -> str:
    """ADR-330 (6): "If this stop fires, max loss becomes Rs X (now Rs Y)." A figure is negative for a loss; a figure
    that is >= 0 is a profit and has its own sentence (never abs). Unlimited after: no fixed maximum."""
    if after == "unlimited":
        return (render_explanation("paper_leg_stop_unlimited_from_profit", before=before) if before >= 0
                else render_explanation("paper_leg_stop_unlimited_loss", before=-before))
    figure = Decimal(after)
    if before >= 0 and figure >= 0:
        return render_explanation("paper_leg_stop_still_profit", before=before, after=figure)
    if before >= 0:
        return render_explanation("paper_leg_stop_from_profit", before=before, after=-figure)
    if figure >= 0:
        return render_explanation("paper_leg_stop_to_profit", before=-before, after=figure)
    return render_explanation("paper_leg_stop_widens_loss", before=-before, after=-figure)


def _bare_one_line(risk: ExitRisk, leg: Any, lot: int | None) -> Any:
    """#825 (ADR-347 proposed): the first line for the one sold leg whose cover shrinks. "Without protection" only when
    no unit of it keeps a cover; a partly covered leg says how many of its lots are bare (the engine's units, in lots);
    units that are not whole lots name no count."""
    if risk.bare is None or risk.bare[0] >= risk.bare[1]:
        return render_explanation("paper_leg_stop_bare_one", leg=leg)
    bare, sold = risk.bare
    if not lot or not is_lot_aligned(bare, lot) or not is_lot_aligned(sold, lot):
        return render_explanation("paper_leg_stop_less_cover_one", leg=leg)
    return render_explanation("paper_leg_stop_bare_part", leg=leg, bare=bare // lot, sold=sold // lot)


def leg_stop_lines(risk: ExitRisk, names: Mapping[str, Any], terms: Mapping[str, Any],
                   underlying: str, at_zero: Decimal | None = None) -> list[Any] | None:
    """ADR-330 (55), ADR-008: the three lines for a stop that leaves a sold option bare, from the engine's figures
    (Decimal, never computed in the page). None when no sold option is left bare (the one-line sentence applies).
    The case the figure stands for is named only when it is true: "worst case: <index> at zero" when the engine's
    P&L at zero (``at_zero``) IS the max loss then; "no upper limit" when the engine's figure is unlimited (a sold
    call left bare); any other loss prints its amount with no case named. A figure the engine did not give prints no
    number. ``underlying`` is the trade's own index (NIFTY or SENSEX), never a literal."""
    if not risk.exposed:
        return None
    legs = [names[i] for i in risk.exposed]
    joined = legs[0]
    for other in legs[1:]:
        joined = render_explanation("paper_alert_legs", rest=joined, leg=other)
    first = (_bare_one_line(risk, joined, terms[risk.exposed[0]].lot_size) if len(legs) == 1
             else render_explanation("paper_leg_stop_bare_many", legs=joined))
    before, after = risk.max_loss_before, risk.max_loss_after
    if before is UNLIMITED:
        now = render_explanation("paper_leg_stop_now_unlimited")
    elif not isinstance(before, Decimal):
        now = render_explanation("paper_leg_stop_now_unknown")
    elif before >= 0:
        now = render_explanation("paper_leg_stop_now_profit", amount=before)
    else:
        now = render_explanation("paper_leg_stop_now_loss", amount=-before)
    if after is UNLIMITED:
        then = render_explanation("paper_leg_stop_then_unlimited", index=underlying)
    elif not isinstance(after, Decimal):
        then = render_explanation("paper_leg_stop_then_unknown")
    elif after >= 0:
        then = render_explanation("paper_leg_stop_then_profit", amount=after)
    elif at_zero == after:
        then = render_explanation("paper_leg_stop_then_zero", amount=-after, index=underlying)
    else:
        then = render_explanation("paper_leg_stop_then_loss", amount=-after)
    return [first, now, then]


def _exit_warning(risk: ExitRisk, names: Mapping[str, Any], leg_stop: bool = False,  # noqa: PLR0913
                  terms: Mapping[str, Any] | None = None, underlying: str = "",
                  at_zero: Decimal | None = None, fired: bool = False) -> ExitRiskOut:
    """The yes answer says only what is known: the Max Loss figures (the catalogue's "No fixed maximum" when unlimited)
    when the engine gave them, and the sold legs left with less cover. Nothing known to say -> cannot_tell.
    ``leg_stop``: the figures are worded as the leg-stop line (ADR-330 (6)) instead of the exit confirmation's.
    ``fired`` (RA2 item 9): an index exit that HAS fired is worded in the past tense, not as the preview."""
    if leg_stop and risk.exposed and terms is not None and underlying:  # ADR-330 (55): the three lines
        three = leg_stop_lines(risk, names, terms, underlying, at_zero)
        if three is not None:
            (before, _), (after, _) = _extreme(risk.max_loss_before), _extreme(risk.max_loss_after)
            return ExitRiskOut(state="yes", max_loss_before=before, max_loss_after=after,
                               warning_text=render_explanation("paper_leg_stop_three_lines", first=three[0],
                                                               second=three[1], third=three[2]),
                               warning_lines=three)
    (before, before_text), (after, after_text) = _extreme(risk.max_loss_before), _extreme(risk.max_loss_after)
    lines = []
    if before is not None and after is not None:
        lines.append(_stop_line(before, after) if leg_stop else render_explanation(
            "paper_exit_fired_loss" if fired else "paper_exit_widens_loss", before=before_text, after=after_text))
    if risk.exposed:
        legs_text = names[risk.exposed[0]]
        for other in risk.exposed[1:]:
            legs_text = render_explanation("paper_alert_legs", rest=legs_text, leg=names[other])
        lines.append(render_explanation("paper_exit_fired_less_protected" if fired else "paper_exit_less_protected",
                                        legs=legs_text))
    if not lines:
        return _exit_risk_answer("cannot_tell")
    warning = lines[0] if len(lines) == 1 else render_explanation("paper_exit_warning_join", first=lines[0],
                                                                  second=lines[1])
    return ExitRiskOut(state="yes", max_loss_before=before, max_loss_after=after, warning_text=warning)


@router.get("/paper/strategies/{strategy_id}/exit-risk", response_model=ExitRiskOut)
async def paper_exit_risk(strategy_id: int, orders: Annotated[str, Query(max_length=8000)],  # noqa: PLR0913
                          db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                          ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                          feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                          now: Annotated[AnswerClock, Depends(get_answer_clock)]) -> ExitRiskOut:
    """The basket's risk (``_basket_risk``), and for a typed-in or sent position the sentence naming the sold lots it
    leaves with no bought option (ADR-330 (71)): added to what the risk answer already says, never in place of it."""
    answer = await _basket_risk(strategy_id, orders, db, user_ref, ctx, feed, now)
    stored = await _load_strategy(db, user_ref, strategy_id)
    basket = PaperOrdersIn.model_validate_json('{"orders":' + orders + "}").orders  # read once already: valid
    line = await _record_exit_warning(db, user_ref, strategy_id, stored, basket, answer.server_time)
    if line is None:
        return answer
    text = line if answer.warning_text is None else render_explanation(
        "exit_risk_then_record", first=answer.warning_text, second=line)
    return _stamped(ExitRiskOut(state="yes", max_loss_before=answer.max_loss_before,
                                max_loss_after=answer.max_loss_after, warning_text=text), answer.server_time)


async def _basket_risk(strategy_id: int, orders: Annotated[str, Query(max_length=8000)],  # noqa: PLR0913
                          db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                          ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                          feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                          now: Annotated[AnswerClock, Depends(get_answer_clock)]) -> ExitRiskOut:
    """Read only, nothing stored. The WHOLE prepared basket (exits and entries) is judged on the legs after all of it.
    Bad input is refused (422), an engine error is cannot_tell, never "no". When an exit price cannot be read the
    answer is judged without any Max Loss figure (never a stand-in price) and shows none."""
    served = now()  # FD2 item 4: one clock read, stamped on whichever answer is returned
    stored = await _load_strategy(db, user_ref, strategy_id)
    try:  # the prepared orders as JSON, the same shape the order route takes
        basket = PaperOrdersIn.model_validate_json('{"orders":' + orders + "}").orders
    except ValueError:
        refuse_request(("query", "orders"), "invalid_orders")
    booked = await paper_store.load(db, strategy_id)
    if not booked:  # nothing is open: an exit is larger than what is open; a first basket leaves nothing unprotected
        return _stamped(_exit_risk_answer("cannot_tell" if any(o.kind == "exit" for o in basket) else "no"), served)
    state = {c.contract_id: c for c in await tracked_contracts.resolve(
        db, sorted({o.order.contract_id for o in booked} | {o.contract_id for o in basket}))}
    if any(state[o.contract_id].stored is None for o in basket):
        raise StrategyRefused("paper_contract_not_tradable")
    await release_connection(db)  # read-only route: the live exit read waits on the feed
    try:
        prices = await _server_exit_prices(ctx, feed, stored.saved.definition.underlying, basket, state)
    except StrategyRefused:
        prices = {}
    at = now()
    exits = sum(1 for o in basket if o.kind == "exit")
    terms = {}
    names = {}
    for cid, found in state.items():
        if found.stored is not None:
            _, instrument, strike, expiry = _identity(found)
            names[str(cid)] = display_contract((stored.saved.definition.underlying, instrument, strike, expiry))
            terms[str(cid)] = ContractTerms(instrument, strike, expiry)
    try:
        legs = [PaperOrder(str(o.contract_id), o.side, o.quantity,
                           prices.get(i, _UNPRICED if o.kind == "exit" else o.price), o.kind, at)
                for i, o in enumerate(basket)]
    except ValueError:
        return _stamped(_exit_risk_answer("cannot_tell"), served)
    risk = exit_risk(_paper(booked), legs, terms, priced=len(prices) == exits)
    if risk.state != "yes":
        return _stamped(_exit_risk_answer(risk.state), served)
    return _stamped(_exit_warning(risk, names), served)


@router.get("/paper/strategies/{strategy_id}/leg-stop-risk", response_model=ExitRiskOut)
async def paper_leg_stop_risk(strategy_id: int, contract_id: Annotated[int, Query(gt=0, le=INTEGER_MAX)],  # noqa: PLR0913
                              level: Annotated[Decimal, Query(allow_inf_nan=False)],
                              db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                              now: Annotated[AnswerClock, Depends(get_answer_clock)]) -> ExitRiskOut:
    """ADR-330 (6), read only, nothing stored, never blocks a save: what the book becomes if a stop on ``contract_id``
    fires at ``level``. The one-leg exit (the whole open quantity, the opposite side) is priced AT THE LEVEL, a given
    price and never a live read, and judged by the same ``exit_risk`` as the exit confirmation. Answer states: stated
    (yes, with the line) / no (proven not wider) / cannot_tell (the engine could not judge: no figure); another user's
    or a missing strategy -> 404; a level that is not above 0 and a multiple of 0.05, or a contract not open -> the
    save's own refusals (paper_trigger_level_invalid, paper_trigger_leg_not_open)."""
    stored = await _load_strategy(db, user_ref, strategy_id)
    if not is_typed_price(level):
        raise StrategyRefused("paper_trigger_level_invalid")
    booked = await paper_store.load(db, strategy_id)
    held = {p.instrument_id: p.net_quantity for p in net_positions(_paper(booked), {}).positions} if booked else {}
    if held.get(str(contract_id), 0) == 0:
        raise StrategyRefused("paper_trigger_leg_not_open")
    names, terms = await names_and_terms(db, stored.saved.definition.underlying, booked)
    net = held[str(contract_id)]  # the open quantity (signed); a key, not reply text
    return leg_stop_answer(booked, net, contract_id, level, names, terms, now(), stored.saved.definition.underlying)


async def names_and_terms(db: Any, underlying: str, booked: Sequence[Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The shown name and engine terms of every contract the book holds (one reader for the routes and the monitor)."""
    found = {c.contract_id: c for c in await tracked_contracts.resolve(
        db, sorted({o.order.contract_id for o in booked}))}
    names: dict[str, Any] = {}
    terms: dict[str, Any] = {}
    for cid, one in found.items():
        if one.stored is not None:
            _, instrument, strike, expiry = _identity(one)
            # REQ-151: the screens' form ("NIFTY 1 Dec 25750 PE"), the same text the fired-stop body uses
            # (paper_monitor._contract_text); never the ISO record form (Lane M: "2028-12-01" read on screen 27 Nov)
            names[str(cid)] = display_contract((underlying, instrument, strike, expiry))
            terms[str(cid)] = ContractTerms(instrument, strike, expiry, one.stored.listed.contract.lot_size)
    return names, terms


def leg_stop_answer(booked: Sequence[Any], net: int, contract_id: int, level: Decimal,  # noqa: PLR0913
                     names: Mapping[str, Any], terms: Mapping[str, Any], at: datetime.datetime,
                     underlying: str) -> ExitRiskOut:
    """THE ADR-330 (6) answer for one leg stop (the route and the monitor's fired-stop message both call this, so the
    figure is computed one way): the one-leg exit of the whole open quantity ``net`` at ``level``."""
    # the close's side and quantity from the exit door's own rule (G2: no side flipped outside it); no order is built
    close = open_legs_to_close({str(contract_id): net})[0]
    try:
        leg = PaperOrder(str(close.key), close.side, close.quantity, level, "exit", at)
    except ValueError:
        return _exit_risk_answer("cannot_tell")
    risk = exit_risk(_paper(booked), [leg], terms, priced=True)
    if risk.state == "cannot_tell":
        return _exit_risk_answer("cannot_tell")
    # ADR-330 (6) has no threshold: the line shows whenever the engine prices both figures (ADR-256's "more than double"
    # is the exit confirmation's rule, whose figures exit_risk hides below it), so read the same engine's figures here
    at_zero = None
    try:
        loss0 = book_extremes(net_positions(_paper(booked), {}), terms, {}).max_loss
        after_view = net_positions([*_paper(booked), leg], {})
        loss1 = book_extremes(after_view, terms, {}).max_loss
        at_zero = book_pnl_at_zero(after_view, terms)
    except (ValueError, KeyError):
        loss0 = loss1 = None
    if risk.state == "yes" and risk.exposed:
        # ADR-330 (55): a bare sold option gets three lines from the engine's own figures as they are: an unlimited
        # or absent figure is said as such, never replaced by the exit judge's hidden ones
        risk = ExitRisk("yes", loss0, loss1, risk.exposed, risk.bare)
    elif isinstance(loss0, Decimal) and (loss1 is UNLIMITED or isinstance(loss1, Decimal)):
        risk = ExitRisk("yes", loss0, loss1, risk.exposed, risk.bare)
    elif risk.state != "yes":
        return _exit_risk_answer(risk.state)
    return _exit_warning(risk, names, leg_stop=True, terms=terms, underlying=underlying,
                         at_zero=at_zero)


def index_exit_answer(booked: Sequence[Any], exits: Mapping[int, Decimal], terms: Mapping[str, Any],
                      names: Mapping[str, Any], at: datetime.datetime) -> ExitRiskOut:
    """The same exit_risk / _exit_warning the exit confirmation uses, for an index exit that closes every open leg
    (``exits``: contract id -> the fill price). The confirmation's own rule: a line only when the engine says yes."""
    held = {p.instrument_id: p.net_quantity for p in net_positions(_paper(booked), {}).positions}
    try:
        legs = [PaperOrder(str(c.key), c.side, c.quantity, exits[int(c.key)], "exit", at)
                for c in open_legs_to_close({str(c): held[str(c)] for c in sorted(exits)})]
    except (ValueError, KeyError):
        return _exit_risk_answer("cannot_tell")
    risk = exit_risk(_paper(booked), legs, terms, priced=True)
    if risk.state != "yes":
        return _exit_risk_answer(risk.state)
    return _exit_warning(risk, names, fired=True)  # only the monitor asks: this exit has fired (RA2 item 9)


def _leg_name(state: Mapping[int, Any], stored: Any, trigger: Any) -> str:
    """The name of a leg stop's contract as the book words it; the bare id only if the contract row is unknown."""
    found = state.get(trigger.contract_id)
    if found is None or found.stored is None:
        return f"contract {trigger.contract_id}"
    _, instrument, strike, expiry = _identity(found)
    return display_contract((stored.saved.definition.underlying, instrument, strike, expiry))


class ArmedExitsOut(ApiModel):
    lines: list[CatalogueText]  # one per armed index exit, in the order above, below
    server_time: datetime.datetime | None = None  # FD2 item 4: the server's own aware clock for this answer


@router.get("/paper/strategies/{strategy_id}/armed-exits", response_model=ArmedExitsOut)
async def paper_armed_exits(strategy_id: int, orders: Annotated[str, Query(max_length=8000)],
                            db: Annotated[Any, Depends(get_db)],
                            user_ref: Annotated[str, Depends(current_user_ref)],
                            now: Annotated[AnswerClock, Depends(get_answer_clock)]) -> ArmedExitsOut:
    """D-03 part B (ADR-317 (7)): read only, nothing stored. For the prepared basket in the paper confirm list: one
    line per armed index exit naming the short strike on its side AS IT WILL BE after the basket (the exit stays at
    its level). No line when nothing is armed or the basket closes every leg (the exits are then cancelled)."""
    served = now()  # FD2 item 4: one clock read, stamped on whichever answer is returned
    stored = await _load_strategy(db, user_ref, strategy_id)
    try:
        basket = PaperOrdersIn.model_validate_json('{"orders":' + orders + "}").orders
    except ValueError:
        refuse_request(("query", "orders"), "invalid_orders")
    rows = [r for r in await paper_trigger_store.list_for(db, strategy_id) if _state(r) == "armed"]
    armed = sorted((r.trigger for r in rows if r.trigger.kind == "conditional_exit"), key=lambda t: t.direction)
    leg_stops = [r.trigger for r in rows if r.trigger.kind == "leg_stop"]
    if not armed and not leg_stops:
        return _stamped(ArmedExitsOut(lines=[]), served)
    booked = await paper_store.load(db, strategy_id)
    state = {c.contract_id: c for c in await tracked_contracts.resolve(
        db, sorted({o.order.contract_id for o in booked} | {o.contract_id for o in basket}))}
    if any(state[o.contract_id].stored is None for o in basket):
        raise StrategyRefused("paper_contract_not_tradable")
    at = now()
    after = [*_paper(booked), *(PaperOrder(str(o.contract_id), o.side, o.quantity,
                                           _UNPRICED if o.kind == "exit" else o.price, o.kind, at) for o in basket)]
    positions = [p for p in net_positions(after, {}).positions if p.net_quantity]
    if not positions:
        return _stamped(ArmedExitsOut(lines=[]), served)
    gone = paper_leg_stops.leaving(leg_stops, {int(p.instrument_id) for p in positions})  # #774: what the route cancels
    shorts = [_identity(state[int(p.instrument_id)])[1:3] for p in positions if p.net_quantity < 0]
    calls = [k for kind, k in shorts if kind is Instrument.CE]
    puts = [k for kind, k in shorts if kind is Instrument.PE]
    lines = []
    for t in armed:
        side, strike = (("call", min(calls, default=None)) if t.direction == "above"
                        else ("put", max(puts, default=None)))
        lines.append(render_explanation(f"paper_exit_confirm_no_{side}", level=t.level) if strike is None else
                     render_explanation(f"paper_exit_confirm_{side}", level=t.level, strike=strike))
    # one line per leg stop that goes with its closed contract (ADR-330 (42); never silent)
    lines.extend(render_explanation("paper_leg_stop_removed_on_move", contract=_leg_name(state, stored, t))
                 for t in gone)
    return _stamped(ArmedExitsOut(lines=lines), served)


# --- stop triggers and alerts (GC-TP step 7a; REQ-109 AC-8; ADR-207 (5); screens 221-224) -----------------------------
TriggerKind = Literal["conditional_exit", "leg_stop"]
Direction = Literal["above", "below"]
TriggerState = Literal["armed", "fired", "cancelled", "not_applicable"]


class TriggerIn(BaseModel):
    """conditional_exit: ``above`` and / or ``below`` (an index level each, one trigger per direction); leg_stop:
    ``contract_id`` with ONE ``direction`` and ``level``."""
    model_config = ConfigDict(extra="forbid")
    kind: TriggerKind
    above: Decimal | None = Field(default=None, allow_inf_nan=False)
    below: Decimal | None = Field(default=None, allow_inf_nan=False)
    contract_id: int | None = Field(default=None, gt=0, le=INTEGER_MAX)
    direction: Direction | None = None
    level: Decimal | None = Field(default=None, allow_inf_nan=False)
    #: ADR-257: leg_stop only: also close the wing; absent = the server's default. Stored only when there is a wing
    close_wing: bool | None = None


class WingOut(ApiModel):
    """ADR-257: an open sold leg whose stop may also close a wing (paper positions only)."""
    contract_id: int
    label: CatalogueText  # the tick box's words, naming the wing
    default: bool


class TriggerOut(ApiModel):
    id: int
    strategy_id: int
    kind: TriggerKind
    direction: Direction
    level: Money
    level_text: CatalogueText
    contract_id: int | None
    contract_text: CatalogueText | None
    underlying: Underlying | None
    state: TriggerState
    created_at: datetime.datetime
    fired_at: datetime.datetime | None
    cancelled_at: datetime.datetime | None
    waiting: bool = False  # ADR-330 (70): reached (or disarmed by that fire) and waiting to be set again
    waiting_continued: bool = False  # its alert is answered: only the price is waited for
    waiting_minutes: int | None = None  # ADR-358: this user's wait while unanswered (waiting stops only)
    set_before_adjustment: bool = False  # D-03 (ADR-317 (7)): armed index exit older than the latest paper adjustment
    adjustment_note: CatalogueText | None = None  # the server's sentence naming the new short strike on that side
    #: R6 (ADR-330 (64)): an old armed paper stop on a REAL (or unreadable) position stays stored but is never live: its
    #: state is "not_applicable" and this carries the position-kind sentence ("Real position: exit and protect it ...")
    not_applicable_text: CatalogueText | None = None
    stored_not_sent: Literal[True] | None = None  # Lane R1: a REAL position's stop is stored here and nothing is sent
    record: RecordOut | None = None  # Lane R1: the stop's record (action stop, or stop_fired once it was reached)
    closes_text: CatalogueText | None = None  # ADR-257: what an armed stop on a sold leg will close


class TriggersOut(ApiModel):
    triggers: list[TriggerOut]  # newest first
    wings: list[WingOut] = Field(default_factory=list)  # ADR-257
    position_kind: Literal["paper", "real", "unknown", "none"] | None = None  # Lane R1: the frozen field contract
    position_kind_text: CatalogueText | None = None
    stored_not_sent: Literal[True] | None = None
    record: RecordOut | None = None  # the newest record among the rows
    already_set: bool = False  # D-05: true only on a save that stored NOTHING new (the identical trigger was armed)
    # D-05 r3: directions of the submitted levels NOT stored (an identical armed trigger existed)
    already_armed: list[Direction] = Field(default_factory=list)
    #: ADR-335: set only on a save made with the market closed, when the level is already past the last closing price
    last_close_warning_text: CatalogueText | None = None
    #: ADR-343: set only on a save of a leg stop whose direction is on the profit side of the leg's open quantity
    profit_side_warning_text: CatalogueText | None = None


class AlertOut(ApiModel):
    id: int
    strategy_id: int
    strategy_name: CatalogueText  # GC-TP step 4a: the strategy's saved name, the paper replies' quoted name slot
    trigger_id: int
    created_at: datetime.datetime
    title: CatalogueText
    body: CatalogueText
    read: bool


class AlertsOut(ApiModel):
    alerts: list[AlertOut]  # newest first
    unread: int


def _state(row: paper_trigger_store.TriggerRow) -> TriggerState:
    if row.fired_at is not None:
        return "fired"
    return "armed" if row.cancelled_at is None else "cancelled"


async def _adjustment_marks(db: Any, orders: Sequence[paper_store.StoredOrder],
                            rows: Sequence[paper_trigger_store.TriggerRow]) -> dict[int, Any]:
    """D-03 (ADR-317 (7)): trigger id -> the sentence for each ARMED index exit created before the latest change to the
    open legs: any ``adjust_history`` row that is not the entry and not the closing exit (an adjustment, a fired leg
    stop, a settlement, a partial exit) while a leg is still open. Nothing is moved or cancelled. The short strike is
    the nearest-the-money open short on that side (lowest call / highest put). A mark that cannot be worked out marks
    EVERY armed exit with a generic line (logged): the exits stay armed either way."""
    exits = [r for r in rows if _state(r) == "armed" and r.trigger.kind == "conditional_exit"]
    if not exits or not orders:
        return {}
    try:
        found = {c.contract_id: c for c in await tracked_contracts.resolve(
            db, sorted({o.order.contract_id for o in orders}))}
        who = {cid: _identity(c) for cid, c in found.items()}
        history = ah.adjustment_history(
            [ah.HistoryOrder(str(o.order.contract_id), o.order.side, o.order.quantity, o.order.price,  # type: ignore[arg-type]
                             o.order.kind, o.order.placed_at,  # type: ignore[arg-type]
                             is_option=who[o.order.contract_id][1] is not Instrument.FUT) for o in orders],
            {}, adjustments_max=None)
        times = [r.at for r in history.rows if r.step != "entry" and not r.is_exit]
        if not times:
            return {}
        latest = max(o.created_at for o in orders if o.order.placed_at == max(times))
        positions = [p for p in net_positions(_paper(orders), {}).positions if p.net_quantity]
        if not positions:  # every leg closed: the exits are cancelled, nothing to mark
            return {}
        shorts = [(who[int(p.instrument_id)][1], who[int(p.instrument_id)][2]) for p in positions if p.net_quantity < 0]
    except Exception:  # noqa: BLE001 - fail safe: every armed exit is marked, never silently unmarked
        _LOG.warning("trigger marks could not be read", exc_info=True)
        return {r.trigger.id: render_explanation("paper_exit_set_before_unchecked") for r in exits}
    calls = [k for kind, k in shorts if kind is Instrument.CE]
    puts = [k for kind, k in shorts if kind is Instrument.PE]
    out: dict[int, Any] = {}
    for r in exits:
        if r.created_at >= latest:
            continue
        up = r.trigger.direction == "above"
        strike = (min(calls) if calls else None) if up else (max(puts) if puts else None)
        if strike is None:
            out[r.trigger.id] = render_explanation(
                "paper_exit_set_before_no_call" if up else "paper_exit_set_before_no_put", level=r.trigger.level)
        else:
            out[r.trigger.id] = render_explanation(
                "paper_exit_set_before_call" if up else "paper_exit_set_before_put",
                level=r.trigger.level, strike=strike)
    return out


def _records_of_copies(records: Any, rows: Any, have: dict[int, Any]) -> dict[int, Any]:
    """A stop set again is a new row with no record of its own: it shows the "Stop stored" line of the newest earlier
    stop of the same definition that the user saved."""
    saved = {r.trigger_id: r for r in records if r.action == "stop"}
    found: dict[int, Any] = {}
    for r in rows:
        if r.trigger.id in have or r.cancelled_at is not None:
            continue
        same = [o.trigger.id for o in rows if o.trigger.id < r.trigger.id and o.trigger.id in saved
                and dataclasses.replace(o.trigger, id=r.trigger.id) == r.trigger]
        if same:
            found[r.trigger.id] = saved[max(same)]
    return found


async def _wings(db: Any, book: Sequence[paper_store.StoredOrder]
                 ) -> tuple[dict[int, int], dict[int, Any], set[int]]:
    """ADR-257: (open sold leg -> its wing, contract -> shown name, sold legs whose wing another sold leg needs) of
    the open book."""
    net = {int(p.instrument_id): p.net_quantity
           for p in net_positions(_paper(book), {}).positions if p.net_quantity} if book else {}
    legs: dict[int, tuple[str, Any, Any]] = {}
    names: dict[int, Any] = {}
    for c in await tracked_contracts.resolve(db, sorted({o.order.contract_id for o in book})):
        if c.stored is not None:
            name, instrument, strike, expiry = _identity(c)
            legs[c.contract_id] = (instrument, strike, expiry)
            names[c.contract_id] = display_contract((name, instrument, strike, expiry))
    pairs = {cid: paper_leg_stops.wing_of(cid, net, legs) for cid in net}
    kept = {cid for cid, wing in pairs.items()
            if wing is None and paper_leg_stops.nearest_wing(cid, net, legs) is not None}
    return {sold: wing for sold, wing in pairs.items() if wing is not None}, names, kept


def _closes_text(trigger: Any, wings: Mapping[int, int], names: Mapping[int, Any], kept: Collection[int]) -> Any:
    leg = names.get(trigger.contract_id)
    if trigger.kind != "leg_stop" or leg is None:
        return None
    wing = wings.get(trigger.contract_id)
    if trigger.close_wing:
        if trigger.contract_id in kept:
            return render_explanation("paper_stop_closes_wing_kept", leg=leg)
        return (render_explanation("paper_stop_closes_wing_gone", leg=leg) if wing is None
                else render_explanation("paper_stop_closes_wing", leg=leg, wing=names[wing]))
    return None if wing is None else render_explanation("paper_stop_closes_leg_only", leg=leg)


async def _close_wing_default(db: Any, user_ref: str) -> bool:
    """ADR-358: the user's own values, read the way the adjustment routes read them (``values_for``)."""
    return paper_leg_stops.close_wing_default(await user_preferences_store.values_for(db, user_ref))


async def _wing_boxes(db: Any, strategy_id: int, user_ref: str, book: Any,
                      kind: str) -> tuple[dict[int, int], dict[int, Any], set[int], bool]:
    """ADR-257: the hedge boxes of a paper position (a real one sends nothing, an unreadable one has no live stop):
    (wings, names, kept, ticked). A failed read gives no box and no closes line."""
    if position_kind.is_paper(kind):
        try:
            async with db.begin_nested():
                wings, names, kept = await _wings(db, book)
                ticked = bool(wings) and await _close_wing_default(db, user_ref)  # read only where a box is shown
                return wings, names, kept, ticked
        except SQLAlchemyError:  # fail closed: no box, no closes line; a committed stop is still answered
            _LOG.warning("wings of strategy %s could not be read", strategy_id, exc_info=True)
    return {}, {}, set(), False


async def _triggers_out(db: Any, strategy_id: int, user_ref: str, already_set: bool = False,  # noqa: PLR0913
                        already_armed: Sequence[Direction] = (), *, kind: str | None = None,
                        past_close: bool = False, profit_side: Any = None) -> TriggersOut:
    rows = list(reversed(await paper_trigger_store.list_for(db, strategy_id)))
    ids = sorted({r.trigger.contract_id for r in rows if r.trigger.contract_id is not None})
    found = {c.contract_id: c for c in await tracked_contracts.resolve(db, ids)}
    book = await paper_store.load(db, strategy_id)
    marks = await _adjustment_marks(db, book, rows)
    try:
        if kind is None:  # the list routes (no commit before them); the trigger routes pass the kind read before it
            kind = (await store.kinds_of(db, [strategy_id])).get(strategy_id, "unknown")  # Lane R1: always (the fields)
    except SQLAlchemyError:  # FD5 N7: this answer is built AFTER the commit; a stop that was stored or cancelled is
        _LOG.warning("triggers answer: the position kind could not be read; its lines read unknown", exc_info=True)
        kind = "unknown"  # answered as success, the lines fail closed (no live paper stop)
    off = kind in _NO_PAPER_ACTION_KINDS  # R6: an unreadable position has no live stop (a real one has: Lane R1)
    wings, names, kept, ticked = await _wing_boxes(db, strategy_id, user_ref, book, kind)
    recs: dict[int, Any] = {}
    again: dict[int, bool] = {}  # ADR-330 (70): reached stops waiting to be set again -> the alert is answered
    wait_minutes: dict[int, int] = {}
    if position_kind.takes_records(kind):  # Lane R1: the stop's record, by trigger (a failed read: none)
        try:
            async with db.begin_nested():
                stored_records = await real_action_store.load(db, strategy_id)
                recs = {r.trigger_id: r for r in stored_records if r.trigger_id is not None}
                recs |= _records_of_copies(stored_records, rows, recs)
                mine = [x for x in await real_action_store.waiting(db) if x.armed.trigger.strategy_id == strategy_id]
                again = {x.armed.trigger.id: x.continued for x in mine}
                if mine:
                    wait = await real_action_store.reset_wait(db, mine[0].armed.user_ref)
                    wait_minutes = dict.fromkeys(again, int(wait.total_seconds()) // 60)
        except SQLAlchemyError:
            _LOG.warning("records of strategy %s could not be read for the stops answer", strategy_id, exc_info=True)
    for r in rows:  # "Stop stored ... you get an alert" is not said of a cancelled stop
        if r.cancelled_at is not None and r.trigger.id in recs and recs[r.trigger.id].action == "stop":
            del recs[r.trigger.id]
    return TriggersOut.model_validate({
        "already_set": already_set, "already_armed": list(already_armed),
        "wings": [{"contract_id": sold, "label": render_explanation("paper_stop_wing_box", wing=names[wing]),
                   "default": ticked} for sold, wing in sorted(wings.items())],
        # ADR-335: a position whose stops send nothing gets the sentence that says so
        "last_close_warning_text": None if not past_close else render_explanation(
            "stop_past_last_close_real" if position_kind.takes_records(kind) else "stop_past_last_close"),
        "profit_side_warning_text": profit_side,
        "position_kind": kind, "position_kind_text": position_kind.line_of(kind),
        "stored_not_sent": position_kind.takes_records(kind) or None,
        "record": real_action_store.record_out(max(recs.values(), key=lambda x: x.id) if recs else None),
        "triggers": [{
        "id": r.trigger.id, "strategy_id": r.trigger.strategy_id, "kind": r.trigger.kind,
        "direction": r.trigger.direction, "level": r.trigger.level,
        "level_text": render_explanation("paper_trigger_level", level=r.trigger.level),
        "contract_id": r.trigger.contract_id,
        "contract_text": None if r.trigger.contract_id is None else describe_contract(
            _identity(found[r.trigger.contract_id])),
        "underlying": r.trigger.underlying,
        "state": "not_applicable" if off and _state(r) == "armed" else _state(r), "created_at": r.created_at,
        "fired_at": r.fired_at, "cancelled_at": r.cancelled_at, "waiting": r.trigger.id in again,
        "waiting_continued": again.get(r.trigger.id, False), "waiting_minutes": wait_minutes.get(r.trigger.id),
        "set_before_adjustment": r.trigger.id in marks, "adjustment_note": marks.get(r.trigger.id),
        "not_applicable_text": position_kind.line_of(kind) if off and _state(r) == "armed" else None,
        "stored_not_sent": position_kind.takes_records(kind) or None,
        "record": real_action_store.record_out(recs.get(r.trigger.id)),
        "closes_text": _closes_text(r.trigger, wings, names, kept) if _state(r) == "armed" else None}
        for r in rows if r.cancelled_at != r.created_at]})  # a row saved cancelled only ends a wait (ADR-333)


async def _answer_after_commit(db: Any, strategy_id: int, user_ref: str, **kwargs: Any) -> TriggersOut:
    """Lane RA2 (Opus F-3 of Lane RA): the answer of a trigger route is built AFTER its commit. A read that fails then
    (the list, the contracts, the book) must never report a stop that WAS stored as failed: the answer is built once
    more on a clean transaction. If that fails too the route says so truthfully: "Your stop was saved, but the list
    could
    not be read" (a refusal with that sentence), never an error that reads as "not saved" and never an empty list that
    reads "no stops" (Opus review). Nothing is stored twice either way: a repeat press is answered ``already_set``."""
    for attempt in (1, 2):
        try:
            return await _triggers_out(db, strategy_id, user_ref, **kwargs)
        except Exception:  # noqa: BLE001 - committed; only the reading failed (CancelledError is not caught)
            _LOG.error("triggers answer of strategy %s after the commit failed (try %s)", strategy_id, attempt,
                       exc_info=True)
            try:
                await db.rollback()
            except Exception:  # noqa: BLE001 - nothing is pending after the commit; a failed rollback changes nothing
                _LOG.error("rollback after a failed triggers answer failed", exc_info=True)
    raise StrategyRefused("paper_trigger_saved_list_unread", Failure.CONFLICT)


@router.get("/paper/strategies/{strategy_id}/triggers", response_model=TriggersOut)
async def list_paper_triggers(strategy_id: int, db: Annotated[Any, Depends(get_db)],
                              user_ref: Annotated[str, Depends(current_user_ref)]) -> TriggersOut:
    await _load_strategy(db, user_ref, strategy_id)
    return await _triggers_out(db, strategy_id, user_ref)


@router.get("/real/strategies/{strategy_id}/triggers", response_model=TriggersOut)
async def list_real_triggers(strategy_id: int, db: Annotated[Any, Depends(get_db)],
                             user_ref: Annotated[str, Depends(current_user_ref)]) -> TriggersOut:
    """FD2 item 4 (ADR-330 (58)): the armed and fired exits of a strategy read for a REAL trade, the same answer as
    ``GET /paper/strategies/{id}/triggers`` (one function, ``_triggers_out``), so a real trade's screen reads them the
    way a paper trade's does. Read only. Rows exist only where the trigger store holds them (the paper route refuses
    to set any for a real position, #877); a real strategy with none answers an empty list, never a made-up row."""
    await _load_strategy(db, user_ref, strategy_id)
    return await _triggers_out(db, strategy_id, user_ref)


def _new_triggers(body: TriggerIn, underlying: str, open_ids: Sequence[int]) -> list[paper_trigger_store.NewTrigger]:
    new: list[paper_trigger_store.NewTrigger] = []
    if body.kind == "conditional_exit":
        if (body.contract_id is not None or body.direction is not None or body.level is not None
                or body.close_wing is not None):
            raise StrategyRefused("user_input_request_invalid")
        new = [paper_trigger_store.NewTrigger("conditional_exit", d, lvl, underlying=underlying)
               for d, lvl in (("above", body.above), ("below", body.below)) if lvl is not None]
    elif (body.above is None and body.below is None and body.contract_id is not None and body.direction
          and body.level is not None):
        new = [paper_trigger_store.NewTrigger("leg_stop", body.direction, body.level, contract_id=body.contract_id)]
    if not new:
        raise StrategyRefused("user_input_request_invalid")
    for n in new:
        if not is_typed_price(n.level):
            raise StrategyRefused("paper_trigger_level_invalid")
        if n.contract_id is not None and n.contract_id not in open_ids:
            raise StrategyRefused("paper_trigger_leg_not_open")
    return new


async def check_trigger_levels(db: Any, ctx: MarketContext | None, feed: LiveFeed | None, underlying: str,  # noqa: PLR0913
                               new: Sequence[paper_trigger_store.NewTrigger], now: AnswerClock,
                               wait: market_read.Wait = market_read.DEFAULT_WAIT) -> str | None:
    """The refusal template id when a new level cannot be saved, else None (ADR-317 (1), ADR-327), judged on the ONE
    price door ``market_read.read_market`` (the same price the monitor compares with: ``stops.crossed``, at the level
    counts; a conditional exit on the index, a leg stop only on its own contract's price).
    Answer states: market closed (the calendar, ``market_state``; no context uses ``now()``) -> None, saved, arms at the
    next live tick (ADR-327 (3)); market open and no context, a leg with no feed key, a read that raises, or a price not
    live after asking the feed and waiting up to 3 s (stale, missing) -> ``paper_trigger_price_unreadable`` (ADR-327
    (2)); a live price at or beyond a level -> ``paper_trigger_already_crossed`` / ``paper_trigger_leg_already_crossed``
    (a crossed level is reported before an unreadable one: the trader can act on it)."""
    if not may_act.market_open(ctx, now() if ctx is None else ctx.clock()):
        return None
    if ctx is None:
        return _UNREADABLE
    keys = {c.contract_id: c.feed_key for c in await tracked_contracts.resolve(
        db, sorted({n.contract_id for n in new if n.contract_id is not None}))}
    leg_keys = [keys.get(n.contract_id) for n in new if n.contract_id is not None]
    if any(k is None for k in leg_keys):
        return _UNREADABLE  # no feed key = no live leg price to check against (never the index)
    await release_connection(db)  # read-only so far, and both callers run this before the strategy row lock
    try:
        read = await market_read.read_market(ctx, feed, underlying, sorted({k for k in leg_keys if k is not None}),
                                             any(n.contract_id is None for n in new), "trigger_check", wait=wait)
        return _judge_levels(new, read, keys)
    except Exception:  # noqa: BLE001 - a read that fails is "cannot be checked": refused in market hours (ADR-327)
        _LOG.exception("paper trigger price read failed")
        return _UNREADABLE


def _judge_levels(new: Sequence[paper_trigger_store.NewTrigger], read: market_read.MarketRead,
                  keys: Mapping[int, str | None]) -> str | None:
    if read.market_closed:
        return None
    states: list[str] = []
    for n in new:
        answer = read.index if n.contract_id is None else read.legs[keys[n.contract_id]]  # type: ignore[index]
        states.append(may_act.MISSING if answer is None else answer.state)
        if answer is not None and answer.state == paper.LIVE and stops.crossed(
                stops.Trigger(0, 0, n.kind, n.direction, n.level, n.contract_id, n.underlying),  # type: ignore[arg-type]
                market_read.live_price(answer)):
            return "paper_trigger_already_crossed" if n.contract_id is None else "paper_trigger_leg_already_crossed"
    decision = may_act.prices_ok("set_trigger", states)
    return decision.reason if isinstance(decision, may_act.Refused) else None


async def _past_last_close(db: Any, ctx: MarketContext | None, strategy_id: int, underlying: str,  # noqa: PLR0913
                           new: Sequence[paper_trigger_store.NewTrigger], real_legs: Sequence[int] = ()) -> bool:
    """ADR-335 (refines ADR-317 (2), ADR-327 (3)): with the market CLOSED, is any level already at or past the last
    closing price the book holds? It informs only, the save goes ahead. No context, market open, no price from the
    last session or a read that fails: False, so nothing is claimed about a price that was not read. Display only,
    nothing fires from it. An index exit on legs that have all expired has nothing left to close: False."""
    if ctx is None or market_calendar.market_status(ctx.clock()) is market_calendar.MarketStatus.NO_CALENDAR:
        return False
    closed_at = market_calendar.last_close(ctx.clock())
    if may_act.market_open(ctx, ctx.clock()) or closed_at is None:
        return False
    try:
        open_ids = _open_ids(await paper_store.load(db, strategy_id)) or list(real_legs)
        found = {c.contract_id: c for c in await tracked_contracts.resolve(
            db, sorted({*open_ids, *(n.contract_id for n in new if n.contract_id is not None)}))}
        if _all_expired(found.values(), closed_at.date()):
            return False
        keys = {cid: c.feed_key for cid, c in found.items()}
        await release_connection(db)  # read-only so far; both callers run this before the strategy row lock
        snapshot = await _snapshot(ctx, None, underlying, sorted(
            {keys[n.contract_id] for n in new if n.contract_id is not None and keys[n.contract_id] is not None}))
        return snapshot.market_closed and any(
            _past_close(snapshot, underlying, n, keys, closed_at.date()) for n in new)
    except Exception:  # noqa: BLE001 - a warning that cannot be worked out never blocks a save
        _LOG.exception("last close read for a stop warning failed")
        try:  # a failed statement leaves the transaction unusable; both callers have only read so far
            await db.rollback()
        except Exception:  # noqa: BLE001 - the save that follows reports its own failure
            _LOG.error("rollback after a failed last close read failed", exc_info=True)
    return False


def _all_expired(contracts: Iterable[Any], day: datetime.date) -> bool:
    expiries = [None if c.stored is None else c.stored.listed.contract.expiry for c in contracts]
    return all(x is not None and x <= day for x in expiries)


def _past_close(snapshot: Any, underlying: str, n: paper_trigger_store.NewTrigger,
                keys: Mapping[int, str | None], day: datetime.date) -> bool:
    """One level against its own figure, which must be from the session of ``day`` (the latest close)."""
    if n.contract_id is None:  # the panel shows the held index even after a session ended: judge that figure
        price = paper.closing_price(snapshot.spot, underlying) or paper.price_of(snapshot.spot, underlying)
    else:
        price = paper.display_price(snapshot, keys[n.contract_id] or "")
    if price.price is None or price.at is None or price.at.astimezone(IST).date() < day:
        return False
    return stops.crossed(stops.Trigger(0, 0, n.kind, n.direction, n.level, n.contract_id, n.underlying),  # type: ignore[arg-type]
                         paper.Price(price.instrument_id, paper.LIVE, price.price, price.at))


async def _profit_side_warning(db: Any, stored: Any,
                              new: Sequence[paper_trigger_store.NewTrigger],
                              still: Mapping[int, tuple[str, int]] | None, *, records: bool) -> Any:
    """ADR-343 (#840): the sentence for a leg stop on the profit side ("below" on a SOLD leg, "above" on a BOUGHT
    one), else None. The side is the contract's OPEN quantity by the one still-open rule (paper, held and real alike;
    ``still`` when the caller has read it). ``records``: a position whose stops send nothing gets the sentence that
    says "reached", not "exits". A leg with nothing open or a side that cannot be read: None. It informs only, the save
    goes ahead whatever happens here. Index exits have no leg side."""
    try:
        for n in new:
            if n.contract_id is None:
                continue
            if still is None:
                async with db.begin_nested():  # a failed read leaves the transaction and the row lock usable
                    still = await real_action_store.still_open(db, stored.id, stored.saved)
            side, units = still.get(n.contract_id, (None, 0))
            if units and (side, n.direction) == ("BUY", "below"):  # the closing side BUY = the leg is sold
                return render_explanation("stop_profit_side_sold_real" if records else "stop_profit_side_sold",
                                          level=n.level)
            if units and (side, n.direction) == ("SELL", "above"):
                return render_explanation("stop_profit_side_bought_real" if records else "stop_profit_side_bought",
                                          level=n.level)
    except Exception:  # noqa: BLE001 - a warning that cannot be worked out never blocks a save
        _LOG.warning("a profit side warning for strategy %s could not be worked out", stored.id, exc_info=True)
    return None


async def _validated_triggers(db: Any, strategy_id: int, body: TriggerIn, underlying: str,
                              real_legs: Sequence[int] = ()) -> list[paper_trigger_store.NewTrigger]:
    """``real_legs``: for a real position with no paper book (a sent basket) the legs of its stored plan, "as last
    read" (Lane R1, Q4 interim): the broker's own open legs are not read here."""
    open_ids = _open_ids(await paper_store.load(db, strategy_id)) or list(real_legs)
    if not open_ids:
        raise StrategyRefused("paper_trigger_nothing_open")
    return _new_triggers(body, underlying, open_ids)


@router.post("/paper/strategies/{strategy_id}/triggers", status_code=201, response_model=TriggersOut,
             dependencies=[Depends(guard_paper_order),  # IC e2e 5: scenario mode = own scenario only
                           Depends(guard_paper_outcome, scope="function")])
async def add_paper_triggers(strategy_id: int, body: TriggerIn, db: Annotated[Any, Depends(get_db)],  # noqa: PLR0913
                             user_ref: Annotated[str, Depends(current_user_ref)],
                             ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                             feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                             now: Annotated[AnswerClock, Depends(get_answer_clock)]) -> TriggersOut:
    stored = await _load_strategy(db, user_ref, strategy_id)
    kind = await _refuse_real_position(db, strategy_id)  # Lane R1: the ONE kind read; only an unreadable kind refuses
    underlying = stored.saved.definition.underlying
    records = position_kind.takes_records(kind)
    real_legs = list(await real_action_store.still_open(db, strategy_id, stored.saved)) if records else ()
    # ADR-327: the price read (up to 3 s) happens BEFORE the strategy row lock, so a slow feed never holds the lock the
    # monitor's fire waits behind; what the read decided is re-validated under the lock below (D-05: the open legs)
    if crossed := await check_trigger_levels(db, ctx, feed, underlying,
                                             await _validated_triggers(db, strategy_id, body, underlying, real_legs),
                                             now):
        raise StrategyRefused(crossed)
    past_close = await _past_last_close(db, ctx, strategy_id, underlying, await _validated_triggers(
        db, strategy_id, body, underlying, real_legs), real_legs)
    # D-05: two saves at one instant cannot both pass the read below
    await store.lock_strategy(db, user_ref, strategy_id)
    still = await real_action_store.still_open(db, strategy_id, stored.saved) if records else {}
    new = await _validated_triggers(db, strategy_id, body, underlying, list(still))
    # every submitted level, stored now or already set (ADR-343)
    profit_side = await _profit_side_warning(db, stored, new, still if records else None,
                                             records=records)
    # ADR-317 (3): the same armed trigger is not stored twice (read under the strategy's row lock taken above)
    armed = {(r.trigger.kind, r.trigger.direction, r.trigger.level, r.trigger.contract_id): r.trigger
             for r in await paper_trigger_store.list_for(db, strategy_id) if _state(r) == "armed"}
    if body.kind == "leg_stop" and position_kind.is_paper(kind):  # ADR-257: the tick is kept only where a wing is
        wings, *_ = await _wings(db, await paper_store.load(db, strategy_id))
        wanted = await _close_wing_default(db, user_ref) if body.close_wing is None else body.close_wing
        for i, n in enumerate(new):
            old = armed.get((n.kind, n.direction, n.level, n.contract_id))
            # the identical armed stop keeps its stored choice (its wing may be gone only for a moment)
            keep = old is not None and body.close_wing in (None, old.close_wing)
            new[i] = dataclasses.replace(
                n, close_wing=old.close_wing if keep else wanted and n.contract_id in wings)
    fresh = []
    replaced: list[int] = []  # the same stop saved with the other tick takes the old one's place
    for n in new:
        old = armed.get((n.kind, n.direction, n.level, n.contract_id))
        if old is None or old.close_wing != n.close_wing:
            fresh.append(n)
            replaced.extend(() if old is None else (old.id,))
    duplicate = [n.direction for n in new if n not in fresh]
    try:
        for old_id in replaced:
            await paper_trigger_store.cancel(db, strategy_id, old_id)
        for n in fresh:
            trigger_id = await paper_trigger_store.add(db, strategy_id, n)
            if position_kind.takes_records(kind):  # Lane R1: the stop is also a record (nothing is sent)
                await _record_stop(db, user_ref, stored, n, (trigger_id, now(), still))
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    paper_monitor.notify()
    return await _answer_after_commit(db, strategy_id, user_ref, already_set=not fresh, already_armed=duplicate,
                                      kind=kind, past_close=past_close, profit_side=profit_side)


async def _record_stop(db: Any, user_ref: str, stored: Any, new: paper_trigger_store.NewTrigger,
                       facts: tuple[int, datetime.datetime, Mapping[int, tuple[str, int]]]) -> None:
    """Lane R1 (ADR-330 (73)): a stop set on a REAL position is stored as a ``stop`` record: the closing side and the
    units STILL OPEN of the leg (a leg stop) or of every open leg (an index exit), by the one still-open rule, at the
    level. The level is a reminder, not a price anyone got. ``facts``: the trigger's id, the time, the open legs."""
    trigger_id, at, still = facts
    legs = [real_action_store.Leg(contract_id, side, units, new.level)
            for contract_id, (side, units) in still.items() if new.contract_id in (None, contract_id)]
    if not legs:
        raise StrategyRefused("paper_trigger_leg_not_open")  # fail closed: a leg the stored plan does not have
    await real_action_store.record(db, user_ref=user_ref, strategy_id=stored.id, action="stop", legs=legs,
                                   stored_at=at, reason=new.kind, trigger_id=trigger_id)


async def _is_waiting(db: Any, strategy_id: int, trigger_id: int) -> bool:
    return any(w.armed.trigger.id == trigger_id for w in await real_action_store.waiting(db, strategy_id))


@router.delete("/paper/strategies/{strategy_id}/triggers/{trigger_id}", response_model=TriggersOut,
             dependencies=[Depends(guard_paper_order),  # IC e2e 5: scenario mode = own scenario only
                           Depends(guard_paper_outcome, scope="function")])
async def cancel_paper_trigger(strategy_id: int, trigger_id: int, db: Annotated[Any, Depends(get_db)],
                               user_ref: Annotated[str, Depends(current_user_ref)]) -> TriggersOut:
    await _load_strategy(db, user_ref, strategy_id)
    await store.lock_strategy(db, user_ref, strategy_id)  # a fire and the monitor's set-again take the same lock
    rows = {r.trigger.id: r for r in await paper_trigger_store.list_for(db, strategy_id)}
    if trigger_id not in rows:
        raise StrategyRefused("user_input_request_not_available", Failure.NOT_FOUND)
    try:  # RA N7 (Opus F-2): the kind is read BEFORE the commit; a failed read refuses with nothing changed
        kind = (await store.kinds_of(db, [strategy_id])).get(strategy_id, "unknown")
    except SQLAlchemyError:
        raise StrategyRefused("user_input_request_not_available", Failure.UPSTREAM_BUSY) from None
    row = rows[trigger_id]
    copies = await real_action_store.set_again_copies(db, strategy_id, row, rows.values())  # an out-of-date panel
    if row.fired_at is not None and not copies and not await _is_waiting(db, strategy_id, trigger_id):
        raise StrategyRefused("paper_trigger_already_fired", Failure.CONFLICT)
    try:
        for target in (trigger_id, *copies):  # already cancelled or fired: nothing to change
            await paper_trigger_store.cancel(db, strategy_id, target)
        for target in (trigger_id, *copies):  # ADR-333 (proposed): what the user cancels is never set again
            if await _is_waiting(db, strategy_id, target):
                await paper_trigger_store.end_wait(db, rows[target].trigger)
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    paper_monitor.notify()
    return await _answer_after_commit(db, strategy_id, user_ref, kind=kind)


@router.post("/paper/strategies/{strategy_id}/triggers/{trigger_id}/keep", response_model=TriggersOut,
             dependencies=[Depends(guard_paper_order), Depends(guard_paper_outcome, scope="function")])
async def keep_paper_trigger(strategy_id: int, trigger_id: int, db: Annotated[Any, Depends(get_db)],  # noqa: PLR0913
                             user_ref: Annotated[str, Depends(current_user_ref)],
                             ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                             feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                             now: Annotated[AnswerClock, Depends(get_answer_clock)]) -> TriggersOut:
    """D-03 "Keep this level": the trader has read the mark and keeps the exit. The same exit is stored again as a new
    armed row (created after the adjustment, so it is no longer marked) and the old row is cancelled, in ONE
    transaction under the strategy lock. The level is the same: nothing is moved (no silent substitution).
    #733 (ADR-317 (1)): keeping stores the exit again, so the SAME crossed-level check as the save route
    (``check_trigger_levels``) runs first, before the lock (the price read may wait up to 3 s): a level the live price
    has already reached is refused and the old exit stays as it is."""
    stored = await _load_strategy(db, user_ref, strategy_id)
    kind = await _refuse_real_position(db, strategy_id)  # Lane R1: the ONE kind read; only an unreadable kind refuses
    current = {r.trigger.id: r for r in await paper_trigger_store.list_for(db, strategy_id)}.get(trigger_id)
    past_close = False
    if current is not None and current.trigger.kind == "conditional_exit" and _state(current) == "armed":
        again = paper_trigger_store.NewTrigger("conditional_exit", current.trigger.direction, current.trigger.level,
                                               underlying=current.trigger.underlying)
        if refusal := await check_trigger_levels(db, ctx, feed, stored.saved.definition.underlying, [again], now):
            raise StrategyRefused(refusal)
        past_close = await _past_last_close(db, ctx, strategy_id, stored.saved.definition.underlying, [again])
    try:
        await store.lock_strategy(db, user_ref, strategy_id)
        rows = {r.trigger.id: r for r in await paper_trigger_store.list_for(db, strategy_id)}
        if trigger_id not in rows or rows[trigger_id].trigger.kind != "conditional_exit":
            raise StrategyRefused("user_input_request_not_available", Failure.NOT_FOUND)
        if _state(rows[trigger_id]) != "armed":
            raise StrategyRefused("paper_trigger_already_fired", Failure.CONFLICT)
        old = rows[trigger_id].trigger
        marks = await _adjustment_marks(db, await paper_store.load(db, strategy_id), [rows[trigger_id]])
        if trigger_id in marks:  # an exit that is not marked has nothing to keep: no churn
            if not await paper_trigger_store.cancel(db, strategy_id, trigger_id):  # the monitor fired it first
                raise StrategyRefused("paper_trigger_already_fired", Failure.CONFLICT)
            await paper_trigger_store.add(db, strategy_id, paper_trigger_store.NewTrigger(
                "conditional_exit", old.direction, old.level, underlying=old.underlying))
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    paper_monitor.notify()
    return await _answer_after_commit(db, strategy_id, user_ref, kind=kind, past_close=past_close)


async def _alerts_out(db: Any, user_ref: str) -> AlertsOut:
    rows, unread = await paper_trigger_store.alerts(db, user_ref)
    titles = await alert_title.labels(db, [(a.strategy_id, a.strategy_name) for a in rows])  # ADR-330 (19)(b)
    shown: list[dict[str, Any]] = []
    for a in rows:
        try:  # one unreadable row is left out of the list (and logged), never a 500 for every alert
            restore_explanation("paper_alert_title", a.title)  # the stored title must still fit; it is worded afresh
            title = render_explanation("paper_alert_title", name=titles[a.strategy_id])
            body = restore_alert_body(a.body)
        except ValueError:
            _LOG.warning("paper alert %s left out: stored text fits no alert template", a.id)
            continue
        shown.append({"id": a.id, "strategy_id": a.strategy_id, "strategy_name": titles[a.strategy_id],
                      "trigger_id": a.trigger_id, "created_at": a.created_at, "title": title, "body": body,
                      "read": a.read_at is not None})
    return AlertsOut.model_validate({"unread": unread, "alerts": shown})


@router.get("/paper/alerts", response_model=AlertsOut)
async def list_paper_alerts(db: Annotated[Any, Depends(get_db)],
                            user_ref: Annotated[str, Depends(current_user_ref)]) -> AlertsOut:
    return await _alerts_out(db, user_ref)


class HistoryRecordOut(ApiModel):
    """D-22 / D-71: one record of Alerts > History: a fired stop or an expiry settlement, with time, what happened, the
    index value at that moment and the prices (all in the stored wording's text)."""
    kind: Literal["stop", "settled"]
    strategy_id: int
    strategy_name: CatalogueText
    at: datetime.datetime
    title: CatalogueText
    body: CatalogueText


class HistoryOut(ApiModel):
    records: list[HistoryRecordOut]  # newest first


async def _settled_records(db: Any, user_ref: str) -> list[dict[str, Any]]:
    """One record per (strategy, settle time, reason): the legs the settlement closed, with each price."""
    rows = await paper_store.settlements(db, user_ref)
    ids = sorted({o.order.contract_id for _, o in rows})
    found = {c.contract_id: c for c in await tracked_contracts.resolve(db, ids)}
    groups: dict[tuple[int, datetime.datetime, str | None], list[tuple[str | None, paper_store.StoredOrder]]] = {}
    for name, o in rows:
        groups.setdefault((o.strategy_id, o.order.placed_at, o.order.reason), []).append((name, o))
    out: list[dict[str, Any]] = []
    titles = await alert_title.labels(db, [(sid, items[0][0]) for (sid, _, _), items in groups.items()])
    for (sid, at, reason), items in groups.items():
        what = restore_order_reason(reason)
        if what is None:
            _LOG.warning("paper settlement of strategy %s left out of history: stored reason fits no wording", sid)
            continue
        name = items[0][0]
        legs = [(describe_contract(_identity(found[o.order.contract_id])), o.order.price) for _, o in items]
        out.append({"kind": "settled", "strategy_id": sid, "strategy_name": titles[sid], "at": at,
                    "title": render_explanation("paper_alert_title", name=titles[sid]),
                    "body": settle_history_body(what, legs)})
    return out


@router.get("/paper/alerts/records", response_model=HistoryOut)
async def paper_alerts_records(db: Annotated[Any, Depends(get_db)],
                               user_ref: Annotated[str, Depends(current_user_ref)]) -> HistoryOut:
    """D-22 / D-71 (owner decision): every fired stop (the alert rows, read or not) and every expiry settlement, newest
    first. No new table: the stop's alert and the settle orders are already stored with their text."""
    stops_ = (await _alerts_out(db, user_ref)).alerts
    records = [{"kind": "stop", "strategy_id": a.strategy_id, "strategy_name": a.strategy_name, "at": a.created_at,
                "title": a.title, "body": a.body} for a in stops_]
    records += await _settled_records(db, user_ref)
    records.sort(key=lambda r: r["at"], reverse=True)
    return HistoryOut.model_validate({"records": records})


@router.post("/paper/alerts/read", response_model=AlertsOut)
async def read_paper_alerts(db: Annotated[Any, Depends(get_db)],
                            user_ref: Annotated[str, Depends(current_user_ref)]) -> AlertsOut:
    await paper_trigger_store.mark_all_read(db, user_ref)
    await db.commit()
    return await _alerts_out(db, user_ref)


# GC-ADJ2 step 6: the book's own readers under public names for the adjustment-history route (one reader, no copy;
# no behaviour change)
identity = _identity
open_ids = _open_ids
connected = _connected
market_snapshot = _snapshot
stored_close_snapshot = _stored_close_snapshot
served = _served
open_prices = _prices
exact = _exact
engine_orders = _paper
signed = _signed

"""MessageTemplate catalogue + `render()`: the ONLY way to build a `UserFacingError` (W-024 round 3).

Core: user-facing error text comes only from this fixed, reviewed catalogue with typed slots, so the
ADR-003 wording check runs over a finite set in CI (`tests/errors/test_error_catalogue.py`), never
over arbitrary runtime strings.

Each template's four parts are plain strings with `{slot_name}` placeholders (`str.format` syntax);
`render` fills them from typed, validated slot values (`ofo.errors.slots`) and returns a
`UserFacingError`. No caller ever supplies free text for a part — only slot values.

No real personal data in any template text below: no names, no account numbers, no PAN-shaped
identifiers.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from ofo.errors.classes import ErrorClass
from ofo.errors.gate_slots import (
    Clock,
    ClockTime,
    ContractName,
    ContractNames,
    ContractSymbol,
    DataHealthState,
    DataInputName,
    Date,
    DisplayRupees,
    ExecutionStatusName,
    LegContract,
    LegRef,
    OrderRef,
    PlainNumber,
    PlaybookField,
    PlaybookName,
    PlaybookTypeName,
    RiskRows,
    Rupees,
    ShapeFamilies,
    SideWord,
    Strikes,
    Symbol,
    UnitsByContract,
    VersionStateName,
    VersionStates,
    WorstCase,
)
from ofo.errors.model import UserFacingError, _build, _claim_render_token
from ofo.errors.slots import (
    Code,
    Count,
    Instrument,
    Int,
    Money,
    PnLMoney,
    SlotType,
    Time,
    Underlying,
)
from ofo.instruments.catalogue import SUPPORTED_UNDERLYINGS

_PART_NAMES: tuple[str, ...] = ("what_happened", "impact", "what_is_blocked", "next_action")


@dataclass(frozen=True)
class MessageTemplate:
    """One reviewed message: four part templates (`str.format` placeholders) plus the typed slots
    that fill them. `external_text_slot`, if set, names a slot (type `ExternalText`) shown verbatim
    in its own labelled field — never referenced inside `what_happened`/`impact`/`what_is_blocked`/
    `next_action`, so it can never be scanned as, or merged into, our own wording."""

    id: str
    error_class: ErrorClass
    code: str
    what_happened: str
    impact: str
    what_is_blocked: str
    next_action: str
    slots: Mapping[str, type[SlotType]] = field(default_factory=dict)
    external_text_slot: str | None = None

    def __post_init__(self) -> None:
        # Read-only slot map: a template's slot types cannot be swapped after it is defined.
        object.__setattr__(self, "slots", MappingProxyType(dict(self.slots)))


# REQ-055 AC-3 / ADR-094: the margin needed is OUR estimate (Zerodha's figure plus the BUY top-up), so the refusal
# states the condition only and never Zerodha's verdict. One home for the three margin texts.
MARGIN_SHORTFALL_IMPACT: str = (
    "Funds are below the margin this plan needs (our estimate, including the premium up to your limit prices), "
    "so the basket was not built."
)
MARGIN_SHORTFALL_EXECUTE_IMPACT: str = (
    "Funds are below the margin this plan needs (our estimate), so it is not executed."
)

_TEMPLATES: tuple[MessageTemplate, ...] = (
    MessageTemplate(
        id="user_input_lot_size",
        error_class=ErrorClass.USER_INPUT,
        code="USER_INPUT_001",
        what_happened="The lot size you entered ({entered}) is not a positive whole number.",
        impact="The strategy cannot be priced or saved with this quantity.",
        what_is_blocked="Saving and pricing of this strategy.",
        next_action="Enter a lot size of 1 or more and try again.",
        slots={"entered": Int},
    ),
    MessageTemplate(
        id="strategy_validation_duplicate_leg",
        error_class=ErrorClass.STRATEGY_VALIDATION,
        code="STRATEGY_VALIDATION_001",
        what_happened="This strategy has two {instrument} legs on the same strike and expiry in the same direction.",
        impact="The payoff and margin shown would not match what the exchange allows.",
        what_is_blocked="Saving this strategy version.",
        next_action="Remove or change one of the duplicate legs, then save again.",
        slots={"instrument": Instrument},
    ),
    MessageTemplate(
        id="market_data_stale",
        error_class=ErrorClass.MARKET_DATA,
        code="MARKET_DATA_001",
        what_happened="No option chain data has arrived for {symbol} in the last {minutes} minutes.",
        impact="Prices and Greeks on screen are stale and may not match the live market.",
        what_is_blocked="New order preparation for this instrument.",
        next_action="Wait for live market data to reconnect, or refresh the page in a few minutes.",
        slots={"symbol": Underlying, "minutes": Count},
    ),
    MessageTemplate(
        id="broker_authentication_session_expired",
        error_class=ErrorClass.BROKER_AUTHENTICATION,
        code="BROKER_AUTHENTICATION_001",
        what_happened="Your Zerodha session expired at {expired_at}.",
        impact="Orders, positions and margin cannot be read or sent to Zerodha right now.",
        what_is_blocked="Order preparation, submission and live position tracking.",
        next_action="Log in to Zerodha again from the account page to reconnect.",
        slots={"expired_at": Time},
    ),
    MessageTemplate(
        id="broker_eligibility_fo_segment",
        error_class=ErrorClass.BROKER_ELIGIBILITY,
        code="BROKER_ELIGIBILITY_001",
        what_happened="Your Zerodha account is not enabled for F&O segment trading.",
        impact="Options and futures orders placed here cannot be accepted by Zerodha.",
        what_is_blocked="Order submission for this strategy.",
        next_action="Enable the F&O segment in your Zerodha account, then retry.",
        slots={},
    ),
    MessageTemplate(
        id="margin_insufficient",
        error_class=ErrorClass.MARGIN,
        code="MARGIN_001",
        what_happened="Margin available {available} is below the {required} this strategy needs.",
        impact=MARGIN_SHORTFALL_EXECUTE_IMPACT,
        what_is_blocked="Execution of this strategy.",
        next_action="Add funds in Zerodha or reduce the quantity, then retry.",
        slots={"available": Money, "required": Money},
    ),
    MessageTemplate(
        id="order_rejection_leg",
        error_class=ErrorClass.ORDER_REJECTION,
        code="ORDER_REJECTION_001",
        # Round 3: the paraphrased broker reason ("price outside the circuit limit") is replaced by
        # the real Zerodha message, quoted verbatim in its own labelled field (external_text_slot
        # below) — never paraphrased or merged into this sentence.
        what_happened="Zerodha rejected one leg of this order.",
        impact="This leg was not placed, so the strategy is only partly submitted.",
        what_is_blocked="Further legs of this order until this one is resolved.",
        next_action="Review Zerodha's message below and resubmit this leg.",
        slots={},
        external_text_slot="broker_message",
    ),
    MessageTemplate(
        id="partial_execution_legs",
        error_class=ErrorClass.PARTIAL_EXECUTION,
        code="PARTIAL_EXECUTION_001",
        what_happened="{filled} of {total} legs filled; the remaining legs are still open at Zerodha.",
        impact="The strategy's current position does not match its intended shape yet.",
        what_is_blocked="Automatic adjustments and rule evaluation for this strategy.",
        next_action="Check the open legs in Zerodha and cancel or complete them manually.",
        slots={"filled": Count, "total": Count},
    ),
    MessageTemplate(
        id="reconciliation_mismatch_lots",
        error_class=ErrorClass.RECONCILIATION_MISMATCH,
        code="RECONCILIATION_MISMATCH_001",
        what_happened="Zerodha shows {broker_lots} lots on this leg; this platform's record shows {platform_lots} lots.",
        impact="P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved.",
        what_is_blocked="New orders and automatic rule triggers for this strategy.",
        next_action="Review the mismatch on the reconciliation screen and confirm which figure is correct.",
        slots={"broker_lots": Count, "platform_lots": Count},
    ),
    MessageTemplate(
        id="notification_delivery_failed",
        error_class=ErrorClass.NOTIFICATION,
        code="NOTIFICATION_001",
        what_happened="The WhatsApp alert for this rule trigger could not be delivered.",
        impact="You may not have seen that this rule was triggered.",
        what_is_blocked="Further WhatsApp alerts on this channel until delivery succeeds again.",
        next_action="Check the alert on this page directly, and confirm your WhatsApp number is correct.",
        slots={},
    ),
    MessageTemplate(
        id="entitlement_access_trial_ended",
        error_class=ErrorClass.ENTITLEMENT_ACCESS,
        code="ENTITLEMENT_ACCESS_001",
        what_happened="Your trial period for this feature ended on {ended_at}.",
        impact="This feature's screens and actions are read-only.",
        what_is_blocked="Creating or editing strategies that use this feature.",
        next_action="Upgrade your plan on the billing page to regain access.",
        slots={"ended_at": Time},
    ),
    MessageTemplate(
        id="internal_system_save_failed",
        error_class=ErrorClass.INTERNAL_SYSTEM,
        code="INTERNAL_SYSTEM_001",
        what_happened="An unexpected server error occurred while saving this strategy (reference {reference}).",
        impact="Your latest changes to this strategy were not saved.",
        what_is_blocked="Saving this strategy until the issue is resolved.",
        next_action="Try again in a few minutes; contact support if this keeps happening.",
        slots={"reference": Code},
    ),
)


# --- Round 9 (issue #30): the execution safety gate (REQ-059) and the disconnect status (REQ-049 AC-5) -----------
# Each `what_happened` keeps the sentence the gate showed before round 9 (W-014's reviewed reason text), except the
# expired-leg message, which uses the brief's wording; the other three parts are new and await the owner's read
# (tests/errors/template_pins.json, docs/process/w024-templates-for-owner.md).

_EXEC = "Execution of this strategy."
#: REQ-015 AC-2: the one contextual connection prompt, word for word.
CONNECT_PROMPT = ("Connect your Zerodha account to continue. We'll use your Zerodha account to verify availability, "
                  "check margin and prepare/execute your strategy.")
_RECONNECT = "Reconnect your Zerodha account from the account page, then try again."
#: REQ-118 AC-3: what a user sees when the Kite rate limiter refuses a request at once (its one home;
#: `ofo.broker.rate_limit.KiteBusy` raises it).
ZERODHA_BUSY_TEXT: str = "Zerodha is busy. Try again in a moment."
# REQ-055 AC-4: the ways forward when funds are below the margin; one home for the Execute gate and the Builder.
MARGIN_SHORTFALL_NEXT_ACTION: str = (
    "Reduce the quantity, review the strategy, or add funds in Zerodha, then check again."
)
_NO_ALTERNATIVE = " No nearby listed strike is available to offer."
_ALTERNATIVES = " Strikes you could consider instead: {strikes}. Your strategy has not been changed."
_PICK_OR_REMOVE = "Pick one of the strikes shown for this leg yourself, or remove the leg, then check again."
_REPLACE_OR_REMOVE = "Replace or remove this leg, then check again."
_NOT_TRADABLE = "This leg cannot be sent to Zerodha as it stands."
_PRO_IMPACT = "This action is not available on your current plan."
_PRO_BLOCKED = "This entry or adjustment."
_PRO_NEXT = "Upgrade to Pro to continue, or exit or reduce the strategy instead."


def _gate(id: str, error_class: ErrorClass, number: int, what: str, impact: str, blocked: str, next_: str,
          slots: Mapping[str, type[SlotType]] | None = None) -> MessageTemplate:
    return MessageTemplate(
        id=id, error_class=error_class, code=f"{error_class.name}_{number:03d}", what_happened=what, impact=impact,
        what_is_blocked=blocked, next_action=next_, slots=dict(slots or {}),
    )


def _contract_pair(id: str, error_class: ErrorClass, number: int, problem: str,
                   next_actions: tuple[str, str] = (_REPLACE_OR_REMOVE, _PICK_OR_REMOVE),
                   ) -> tuple[MessageTemplate, ...]:
    """A contract problem in its two forms: no alternative strike to offer, and one or two offered (never applied)."""
    return (
        _gate(id, error_class, number, "{leg} " + problem + _NO_ALTERNATIVE, _NOT_TRADABLE, _EXEC,
              next_actions[0], {"leg": LegRef}),
        _gate(id + "_alternatives", error_class, number + 1, "{leg} " + problem + _ALTERNATIVES, _NOT_TRADABLE, _EXEC,
              next_actions[1], {"leg": LegRef, "strikes": Strikes}),
    )


_SUPPORTED = ", ".join(SUPPORTED_UNDERLYINGS)
_UI, _SV, _MD = ErrorClass.USER_INPUT, ErrorClass.STRATEGY_VALIDATION, ErrorClass.MARKET_DATA
_BA, _BE, _MG = ErrorClass.BROKER_AUTHENTICATION, ErrorClass.BROKER_ELIGIBILITY, ErrorClass.MARGIN
_EA, _RM, _IS = ErrorClass.ENTITLEMENT_ACCESS, ErrorClass.RECONCILIATION_MISMATCH, ErrorClass.INTERNAL_SYSTEM
_PE = ErrorClass.PARTIAL_EXECUTION
_PARTIAL_BLOCKED = "Completing, retrying or closing this strategy."
_NOT_SAVED, _SAVING = "The draft was not saved or changed.", "Saving this strategy."
_PICK_AGAIN = "Remove that leg and add it again from the contract list."

_GATE_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("gate_underlying_unsupported", _UI, 101,
          "{symbol} is not supported. Supported underlyings: " + _SUPPORTED + ".",
          "None of this strategy's contracts can be checked or traded on this platform.", _EXEC,
          "Build the strategy on a supported underlying.", {"symbol": Symbol}),
    _gate("gate_lot_size_unconfirmed", _UI, 102, "{leg}: the lot size for this expiry could not be confirmed.",
          "The quantity of this leg cannot be checked against the exchange lot size.", _EXEC,
          "Refresh the instrument list, then check again.", {"leg": LegRef}),
    _gate("gate_quantity_not_lots", _UI, 103,
          "{leg}: quantity {quantity} is not a whole number of lots. The {underlying} lot size for this expiry is "
          "{lot} (for example {lot} or {two_lots}).",
          "The exchange accepts orders only in whole lots.", _EXEC,
          "Change this leg's quantity to a whole number of lots, then check again.",
          {"leg": LegRef, "quantity": Count, "underlying": Underlying, "lot": Count, "two_lots": Count}),
    _gate("gate_version_not_executable", _SV, 101,
          "This version of the strategy is {state}. This action executes only a version that is {allowed}.",
          "The orders would not match the strategy version this action is meant for.",
          "This action on this strategy version.", "Open the version this action applies to, then try again.",
          {"state": VersionStateName, "allowed": VersionStates}),
    _gate("gate_rules_unconfirmed", _SV, 102,
          "We could not confirm that this strategy's rules are valid. Review them to continue.",
          "Monitoring could act on rules that have not been checked.", _EXEC,
          "Open the strategy's rules and save them again."),
    _gate("gate_rules_invalid", _SV, 103, "This strategy's rules are not valid. Review them to continue.",
          "Monitoring cannot act on rules that are not valid.", _EXEC,
          "Correct the rules marked as not valid, then save the strategy."),
    _gate("gate_dependencies_unconfirmed", _SV, 104,
          "We could not confirm that the orders this execution depends on are in place.",
          "Orders could be placed without the orders they rely on.", _EXEC,
          "Check the strategy's open orders, then try again."),
    _gate("gate_dependencies_unsatisfied", _SV, 105,
          "An order this execution depends on is not in place yet (for example a bought option leg).",
          "Orders could be placed without the order they rely on.", _EXEC,
          "Place the order this execution depends on first, then try again."),
    _gate("gate_duplicate_leg", _SV, 106,
          "{leg} is the same contract as leg {other}. The legs have not been combined; edit the strategy to keep "
          "one or combine them yourself.",
          "Two legs on one contract would be sent as separate orders.", _EXEC,
          "Edit the strategy so each contract appears in one leg only.", {"leg": LegRef, "other": Count}),
    _gate("gate_exit_unverified", _SV, 107,
          "We could not compare this exit with the strategy's open positions. Execution is blocked and no order "
          "has been submitted.",
          "An exit could open a position instead of closing one.", "This exit.",
          "Refresh the strategy's positions from Zerodha, then try the exit again."),
    _gate("gate_exit_adds_position", _SV, 108,
          "This exit includes an order that would open or add to a position instead of closing one. An exit can "
          "only close or reduce positions this strategy holds.",
          "Sending it would add risk instead of removing it.", "This exit.",
          "Remove the order that opens or adds to a position, then try the exit again."),
    _gate("gate_exit_product_mismatch", _SV, 109,
          "{leg} is an exit whose product differs from the product of the position it closes, or the position's "
          "product could not be read. Execution is blocked and no order has been submitted.",
          "Zerodha would treat an order in another product as a new position, not as closing this one.",
          "This exit.",
          "Refresh the strategy's positions from Zerodha, then try the exit again.", {"leg": LegRef}),
    _gate("gate_price_band_unknown", _MD, 121,
          "We could not read today's price band for {leg}, so its price cannot be checked. Execution is blocked and "
          "no order has been submitted.",
          "An order priced outside the band would be rejected by Zerodha.", "This leg.",
          "Refresh market data, then try again.", {"leg": LegRef}),
    _gate("gate_price_not_known", _MD, 122,
          "The price for {leg} is not known yet, so it cannot be checked against today's price band. Execution is "
          "blocked and no order has been submitted.",
          "An order priced outside the band would be rejected by Zerodha.", "This leg.",
          "Set the order price for this leg, then try again.", {"leg": LegRef}),
    _gate("gate_price_outside_circuit", _MD, 123,
          "The price {limit} for {leg} is outside today's price band for this contract ({lower} to {upper}). The "
          "price has not been changed.",
          "Zerodha would reject an order priced outside the band.", "This leg.",
          "Choose a price inside the band, or remove the leg, then try again.",
          {"leg": LegRef, "limit": Money, "lower": Money, "upper": Money}),
    _gate("gate_market_unconfirmed", _MD, 101,
          "We could not confirm that the market is open. Execution is paused until it is confirmed.",
          "No order can be placed while the market's status is unknown.", _EXEC,
          "Try again once the market status is shown."),
    _gate("gate_market_closed", _MD, 102, "The market is closed. Orders can be placed once it opens.",
          "No order can be placed while the market is closed.", _EXEC,
          "Return during market hours and execute again."),
    _gate("gate_data_unhealthy", _MD, 103,
          "Market data needed for execution ({data_input}) {state}. Execution is paused until it is current.",
          "Prices, margin and checks could rest on data that does not match the market.", _EXEC,
          "Wait for the data to update, then try again.", {"data_input": DataInputName, "state": DataHealthState}),
    _gate("gate_expiry_passed", _MD, 104, "Leg {leg} ({contract}) expired on {date}.",
          "This strategy cannot be executed as planned.", "Execution of this strategy.", "Replace or remove this leg.",
          {"leg": Count, "contract": LegContract, "date": Date}),
    _gate("gate_contract_ambiguous", _MD, 105, "{leg} matches more than one contract in the instrument list.",
          _NOT_TRADABLE, _EXEC, "Refresh the instrument list, then check again.", {"leg": LegRef}),
    *_contract_pair("gate_contract_not_found", _MD, 106, "does not exist in Zerodha's instrument list."),
    *_contract_pair("gate_contract_no_zerodha_record", _MD, 108,
                    "has no Zerodha instrument record, so it cannot be traded at Zerodha."),
    *_contract_pair("gate_contract_not_listed", _MD, 110, "is no longer listed by Zerodha."),
    *_contract_pair("gate_contract_unconfirmed", _BE, 101,
                    "has not been confirmed as available on Zerodha yet. Refresh availability to continue.",
                    ("Refresh availability, then check again. If it still cannot be confirmed, replace or remove "
                     "this leg.",
                     "Refresh availability, then check again. If it still cannot be confirmed, pick one of the "
                     "strikes shown for this leg yourself, or remove the leg.")),
    *_contract_pair("gate_contract_unavailable", _BE, 103,
                    "is currently unavailable on Zerodha. Zerodha is not accepting new orders for this contract "
                    "right now."),
    _gate("gate_broker_unconfirmed", _BA, 101, "We could not confirm your Zerodha connection. Reconnect to continue.",
          "Orders cannot be sent to Zerodha.", _EXEC, _RECONNECT),
    _gate("gate_zerodha_busy", _BA, 105, ZERODHA_BUSY_TEXT, "Orders cannot be confirmed with Zerodha right now.",
          _EXEC, "Wait a moment, then try again."),
    _gate("gate_broker_not_connected", _BA, 102, CONNECT_PROMPT,
          "Orders cannot be sent to Zerodha.", _EXEC, "Connect your Zerodha account from the account page."),
    _gate("gate_session_unconfirmed", _BA, 103, "We could not confirm your Zerodha session. Reconnect to continue.",
          "Orders cannot be sent to Zerodha.", _EXEC, _RECONNECT),
    _gate("gate_session_expired", _BA, 104, "Your Zerodha session has expired. Reconnect to continue.",
          "Orders cannot be sent to Zerodha.", _EXEC, _RECONNECT),
    _gate("gate_margin_unconfirmed", _MG, 101,
          "We could not confirm your available margin with Zerodha. Execution is paused.",
          "The orders could be rejected for insufficient margin.", _EXEC,
          "Check your margin in Zerodha, then try again."),
    _gate("gate_margin_insufficient", _MG, 102,
          "Available margin {available} is less than the estimated {required} this strategy needs. "
          "No order has been submitted.",
          MARGIN_SHORTFALL_EXECUTE_IMPACT, _EXEC,
          "Add funds in Zerodha or reduce the quantity, then try again.",
          {"available": Rupees, "required": Rupees}),
    _gate("gate_entitlement_unconfirmed", _EA, 101,
          "We could not confirm your plan. New entries and adjustments that add or change positions need Pro.",
          "This action cannot run until your plan is confirmed.", _PRO_BLOCKED,
          "Reload the page to confirm your plan, or exit or reduce the strategy instead."),
    _gate("gate_entitlement_pro", _EA, 102,
          "New entries and adjustments that add or change positions need Pro. Exiting, or closing or reducing legs "
          "of an active strategy, stays available on every plan.",
          _PRO_IMPACT, _PRO_BLOCKED, _PRO_NEXT),
    _gate("gate_entitlement_worse_worst_case", _EA, 103,
          "This adjustment raises the maximum loss at expiry from {before} to {after} (option premiums "
          "excluded). Adjustments that add risk need Pro. Exiting or reducing legs stays available on every plan.",
          _PRO_IMPACT, _PRO_BLOCKED, _PRO_NEXT, {"before": WorstCase, "after": WorstCase}),
    _gate("gate_entitlement_futures_entry_unknown", _EA, 104,
          "Entry price of a futures leg is not known yet — adjustment needs Pro until it is.",
          _PRO_IMPACT, _PRO_BLOCKED, _PRO_NEXT),
    _gate("gate_entitlement_multi_expiry", _EA, 105,
          "This strategy has legs on more than one expiry. Without Pro you can exit, reduce every leg by the "
          "same share, or close only the sold options. Other adjustments may add risk and need Pro.",
          _PRO_IMPACT, _PRO_BLOCKED, _PRO_NEXT),
    _gate("gate_reconciliation_unknown", _RM, 101,
          "Reconciliation status unknown. Execution is blocked until your Zerodha positions have been reconciled.",
          "The platform cannot tell whether its record matches your Zerodha positions.", _EXEC,
          "Run reconciliation for your account, then try again."),
    _gate("gate_reconciliation_mismatch", _RM, 102,
          "Your Zerodha positions for this strategy do not match what we recorded. Resolve the mismatch to "
          "continue.",
          "P&L, checks and new orders for this strategy would rest on the wrong positions.", _EXEC,
          "Open the reconciliation screen and resolve the mismatch."),
    _gate("gate_active_legs_unverified", _RM, 103,
          "This strategy's open positions could not be verified against its stored active version. Execution is "
          "blocked and no order has been submitted.",
          "Orders could be prepared from positions this strategy does not hold.", _EXEC,
          "Reload the strategy so its positions are read again, then try again."),
    _gate("gate_strategy_mismatch", _RM, 104,
          "This check was prepared for a different strategy. Execution is blocked; reopen the strategy to continue.",
          "The checks shown do not belong to this strategy.", _EXEC, "Reopen this strategy and check again."),
    _gate("gate_internal_error", _IS, 101,
          "An internal error stopped the safety checks. Execution is blocked and no order has been submitted.",
          "The platform could not finish checking this strategy before execution.", _EXEC,
          "Try again in a few minutes; contact support if this keeps happening."),
    # Strategy template catalogue (ofo.strategy.loader): the user sees this; the developer detail stays on the error.
    _gate("strategy_catalogue_unreadable", _IS, 102, "The list of ready-made shapes could not be read.",
          "Strategy templates cannot be offered right now.", "Choosing a strategy from a template.",
          "Build the strategy leg by leg for now; contact support if this keeps happening."),
    _gate("strategy_catalogue_invalid", _IS, 103,
          "The list of ready-made shapes has {count} problem(s) and could not be loaded.",
          "Strategy templates cannot be offered right now.", "Choosing a strategy from a template.",
          "Build the strategy leg by leg for now; contact support if this keeps happening.", {"count": Count}),
    # Partial execution (ofo.execution.partial, REQ-058): each what-happened keeps the sentence shown before round 9,
    # minus any raw exception text (logged instead).
    _gate("partial_reread_failed", _PE, 101,
          "We could not re-read your Zerodha positions and orders. No order has been prepared.",
          "The platform does not know this strategy's current state at Zerodha.", _PARTIAL_BLOCKED,
          "Try again in a moment; check the positions in Zerodha if this keeps happening."),
    _gate("partial_nothing_prepared", _PE, 102, "No orders were prepared for this strategy.",
          "No order is waiting for your confirmation.",
          _PARTIAL_BLOCKED,
          "Open the strategy, read its status, then choose Complete Strategy, Retry Failed Leg or Exit "
          "Partial Strategy again."),
    _gate("partial_status_not_partial", _PE, 103, "Nothing prepared: the strategy is {status}.",
          "Completing, retrying or closing applies only to a partly executed strategy.", _PARTIAL_BLOCKED,
          "Check the strategy's state, then choose again.", {"status": ExecutionStatusName}),
    _gate("partial_waiting", _PE, 104,
          "Another preparation for this strategy is waiting for your confirmation. Confirm or discard it first. "
          "No order has been prepared.",
          "Only one set of orders can wait for your confirmation at a time.", "A new preparation for this strategy.",
          "Confirm or discard the waiting orders, then choose again."),
    _gate("partial_in_flight", _PE, 105,
          "Orders for this strategy are in flight and Zerodha has not confirmed them yet. No order has been "
          "prepared; check again once they are confirmed.",
          "New orders now could duplicate the ones Zerodha is still handling.", _PARTIAL_BLOCKED,
          "Wait for Zerodha to confirm the open orders, then check again."),
    _gate("partial_needs_fresh_read", _PE, 106,
          "You chose Exit Partial Strategy. Completing or retrying needs the latest positions from Zerodha, "
          "loaded after that choice. No order has been prepared.",
          "Orders based on the earlier read could add to positions you chose to close.", "Completing or retrying.",
          "Refresh the strategy's positions from Zerodha, then choose again."),
    _gate("partial_gate_blocked", _PE, 107, "The safety checks blocked this. No order has been prepared.",
          "The orders cannot be sent until every safety check passes.", _PARTIAL_BLOCKED,
          "Read the safety check results shown with this, resolve them, then try again."),
    _gate("partial_ready", _PE, 108, "{count} order(s) ready for your confirmation.",
          "Nothing is sent to Zerodha until you confirm.", "Sending these orders until you confirm them.",
          "Review the orders, then confirm or discard them.", {"count": Count}),
    _gate("partial_margin_reread_failed", _PE, 109,
          "We could not re-read your available margin. No order has been prepared.",
          "The orders could be rejected for insufficient margin.", _PARTIAL_BLOCKED,
          "Try again in a moment; check your margin in Zerodha if this keeps happening."),
    _gate("partial_already_complete", _PE, 110,
          "Zerodha now shows every leg filled. The strategy is complete; nothing was prepared.",
          "No further order is needed for this strategy.", "Completing or retrying this strategy.",
          "Review the filled strategy on its page."),
    _gate("partial_review_manually", _PE, 111,
          "Review the filled and failed legs below. No order has been prepared.",
          "The strategy stays partly executed until you choose an action.", "Automatic completion of this strategy.",
          "Choose Complete Strategy, Retry Failed Leg or Exit Partial Strategy when ready."),
    _gate("partial_no_price", _PE, 112,
          "Zerodha did not give a current price for every filled leg. No order has been prepared.",
          "Exit orders cannot be priced without a current price.", "Closing this strategy.",
          "Try again once Zerodha shows a price for every filled leg."),
    _gate("partial_exits_in_flight", _PE, 113,
          "Exit orders for every filled leg are already in flight. No order has been prepared.",
          "More exit orders could close more than the strategy holds.", "Closing this strategy.",
          "Wait for Zerodha to confirm the open exit orders, then check again."),
    # REQ-049 AC-5's exact sentence is the what-happened part (owner-cited); the other three are new.
    _gate("marketdata_disconnected", _MD, 120,
          "Live market data disconnected. Last updated: {time}. Live strategy monitoring is paused.",
          "Prices on screen may not match the live market, and rules are not checked while data is missing.",
          "Rule monitoring for this strategy.", "Wait for the feed to reconnect; monitoring resumes on its own.",
          {"time": Clock}),
    # REQ-114 AC-7: outside market hours silence is expected; the what-happened part is the owner-cited wording.
    _gate("marketdata_market_closed", _MD, 124,
          "Market closed. Prices are from {time}.",
          "Prices on screen are the last ones before the close; none are arriving, as expected.",
          "Live strategy monitoring until the market opens.", "Nothing to do; prices resume at the next open.",
          {"time": Clock}),
)


# Broker sink refusals (ofo.execution.send_guard, REQ-036): raised before anything is sent; each keeps the meaning of
# the message the sink raised before round 9 and adds the other three parts (pending owner read).
_SEND_IMPACT = "No order was sent to Zerodha."
_SEND_BLOCKED = "Sending these orders to Zerodha."
_SEND_REPREPARE = "Prepare the orders again from the strategy's current version, then confirm them."
_SEND_SUPPORT = "Try again in a few minutes; contact support if this keeps happening."
_VERSION_NOTE = "The orders would not match the version of the strategy this action is meant for."
_WRONG_SIDE = " A wrong side could add to a position instead of completing or closing it."

_SEND_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("send_request_not_from_sink", _IS, 201, "An order request was not created by the platform's normal "
                                                  "order step, so it was not sent.",
          _SEND_IMPACT, _SEND_BLOCKED, _SEND_SUPPORT),
    _gate("send_version_not_live", _SV, 201,
          "Version v{version} is neither the active nor the pending version of this strategy.",
          _SEND_IMPACT + " " + _VERSION_NOTE, _SEND_BLOCKED, _SEND_REPREPARE, {"version": Count}),
    _gate("send_choice_unknown", _IS, 202, "The chosen action sends no orders.", _SEND_IMPACT, _SEND_BLOCKED,
          "Choose Complete Strategy, Retry Failed Leg or Exit Partial Strategy, then try again."),
    _gate("send_order_wrong_version", _SV, 202, "An order does not belong to this strategy version.",
          _SEND_IMPACT + " " + _VERSION_NOTE, _SEND_BLOCKED, _SEND_REPREPARE),
    _gate("send_contract_not_a_leg", _SV, 203, "An order names a contract that is not a leg of version v{version}.",
          _SEND_IMPACT, _SEND_BLOCKED, _SEND_REPREPARE, {"version": Count}),
    _gate("send_side_not_allowed", _SV, 204, "An order's side is not the side this action sends for that leg.",
          _SEND_IMPACT + _WRONG_SIDE, _SEND_BLOCKED, _SEND_REPREPARE),
    _gate("send_quantity_exceeds", _SV, 205,
          "{units} units in an order exceed what the strategy allows ({room} units remain for that contract).",
          _SEND_IMPACT + " A larger quantity could take the position past the strategy's plan.", _SEND_BLOCKED,
          _SEND_REPREPARE, {"units": Count, "room": Count}),
    _gate("send_catalogue_not_one", _MD, 201,
          "We found {count} Zerodha instruments for this leg; exactly 1 is needed.",
          _SEND_IMPACT + " No trading symbol can be chosen for that leg.", _SEND_BLOCKED,
          "Refresh the instrument list, then prepare the orders again.", {"count": Count}),
    _gate("send_no_zerodha_record", _MD, 202,
          "A leg has no Zerodha instrument record, so no trading symbol can be derived for it.",
          _SEND_IMPACT + " No symbol is guessed.", _SEND_BLOCKED,
          "Refresh the instrument list, then replace or remove this leg."),
    _gate("send_catalogue_missing", _IS, 203,
          "The instrument list needed to find trading symbols is not available.",
          _SEND_IMPACT, _SEND_BLOCKED, _SEND_SUPPORT),
    _gate("send_order_other_strategy", _SV, 206, "An order does not belong to this strategy.",
          _SEND_IMPACT, _SEND_BLOCKED, _SEND_REPREPARE),
    _gate("send_version_unreadable", _SV, 207, "An order names a strategy version that cannot be read.",
          _SEND_IMPACT + " " + _VERSION_NOTE, _SEND_BLOCKED, _SEND_REPREPARE),
    _gate("send_leg_not_in_version", _SV, 208, "An order names a leg that is not part of version v{version}.",
          _SEND_IMPACT, _SEND_BLOCKED, _SEND_REPREPARE, {"version": Count}),
    _gate("send_symbol_mismatch", _SV, 209, "An order's contract does not match the Zerodha instrument for its leg.",
          _SEND_IMPACT + " The symbol is always taken from the instrument list, never from the order.", _SEND_BLOCKED,
          _SEND_REPREPARE),
    _gate("send_side_not_leg_side", _SV, 210, "An order's side is not the side of its leg.",
          _SEND_IMPACT + _WRONG_SIDE, _SEND_BLOCKED, _SEND_REPREPARE),
    _gate("send_client_tag_missing", _IS, 204, "An order is missing the identifying tag the platform adds, so it "
                                               "was not sent.",
          _SEND_IMPACT, _SEND_BLOCKED, _SEND_SUPPORT),
    _gate("send_request_not_resolved", _IS, 205,
          "This order request could not be matched to a Zerodha order, or it was already sent.",
          _SEND_IMPACT + " Each request is sent once at most.", _SEND_BLOCKED,
          "Check the strategy's orders in Zerodha before preparing anything again."),
    _gate("send_entry_product_not_nrml", _SV, 211,
          "An entry or adjustment order carries a product other than NRML.",
          _SEND_IMPACT + " Every entry and adjustment order is NRML; only an exit takes its position's product.",
          _SEND_BLOCKED, _SEND_REPREPARE),
)


# Reconciliation mismatches (ofo.reconciliation.compare, REQ-060 AC-3): one template per MismatchKind. Each
# `next_action` is the exact sentence the comparison recorded before round 9 (the audit record keeps it); the other
# three parts are new (pending owner read).
_REC_IMPACT = "P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved."
_REC_BLOCKED = "New orders and automatic rule triggers for the strategies this mismatch names."
_REC_NONE_BLOCKED = "Nothing: no strategy is blocked by this mismatch."
_REC_RECONCILE = (
    "Reconcile this strategy: accept Zerodha's position, prepare an order that closes or restores it, or flag "
    "the strategy for attention."
)
_REC_SLOT = {"contracts": Count}

_RECONCILIATION_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("recon_missing_platform_position", _RM, 201,
          "Zerodha shows none of the position this strategy holds on {contracts} contract(s).",
          _REC_IMPACT, _REC_BLOCKED,
          "Choose one: accept Zerodha's position, prepare an order that closes or restores it, flag the strategy "
          "for attention, or (if Zerodha shows no position) mark the strategy exited.", _REC_SLOT),
    _gate("recon_unexpected_broker_position", _RM, 202,
          "Zerodha shows a position on {contracts} contract(s) that no strategy or recorded standalone position holds.",
          "The platform's record does not include this position.", _REC_NONE_BLOCKED,
          "Choose how to group it: add to an existing strategy, create a new strategy, or leave it "
          "standalone.", _REC_SLOT),
    _gate("recon_quantity_mismatch", _RM, 203,
          "Zerodha's quantity on {contracts} contract(s) differs from the platform's record for this strategy.",
          _REC_IMPACT, _REC_BLOCKED, _REC_RECONCILE, _REC_SLOT),
    _gate("recon_strike_mismatch", _RM, 204,
          "Zerodha shows this strategy's quantity on a different strike from the one recorded ({contracts} "
          "contract(s) involved).", _REC_IMPACT, _REC_BLOCKED, _REC_RECONCILE, _REC_SLOT),
    _gate("recon_side_mismatch", _RM, 205,
          "Zerodha shows the opposite side (buy or sell) from the platform's record on {contracts} contract(s).",
          _REC_IMPACT, _REC_BLOCKED, _REC_RECONCILE, _REC_SLOT),
    _gate("recon_expiry_mismatch", _RM, 206,
          "Zerodha shows this strategy's quantity on a different expiry from the one recorded ({contracts} "
          "contract(s) involved).", _REC_IMPACT, _REC_BLOCKED, _REC_RECONCILE, _REC_SLOT),
    _gate("recon_external_modification", _RM, 207,
          "A change on {contracts} contract(s) was made outside the platform; no platform order or fill explains it.",
          _REC_IMPACT, _REC_BLOCKED,
          "Review the change made outside the platform, then reconcile: accept Zerodha's position, prepare an "
          "order that closes or restores it, or flag the strategy for attention.", _REC_SLOT),
    _gate("recon_partial_execution", _RM, 208,
          "This strategy is partly executed on {contracts} contract(s): Zerodha shows part of the planned quantity.",
          _REC_IMPACT, _REC_BLOCKED,
          "Choose Complete Strategy, Retry Failed Leg, Review Manually or Exit Partial Strategy.",
          _REC_SLOT),
    _gate("recon_standalone_changed", _RM, 209,
          "A recorded standalone position changed on {contracts} contract(s).",
          "The recorded standalone quantity no longer matches Zerodha.", _REC_NONE_BLOCKED,
          "Review the standalone position and update its recorded quantity.", _REC_SLOT),
    # W-083 (REQ-061, ADR-084): grouping the positions already open at Zerodha. All pending owner read.
    _gate("grouping_unknown_contract", _RM, 210,
          "Zerodha shows a position on {contracts} contract(s) that are not in this platform's instrument list.",
          "This position cannot be grouped or added to a strategy.", "Adding this position to a strategy.",
          "It stays visible here. Refresh the instrument list and connect again to try once more.", _REC_SLOT),
    _gate("grouping_not_lot_multiple", _RM, 211,
          "Zerodha shows a quantity on {contracts} contract(s) that is not a whole number of lots.",
          "This position cannot be added to a strategy, because a strategy leg is a whole number of lots.",
          "Adding this position to a strategy.", "It stays visible here. Check the quantity in Zerodha.", _REC_SLOT),
    _gate("grouping_move_refused", _RM, 212,
          "This position cannot be moved there: the group or strategy is on a different underlying.",
          "The position stays where it was.", "This move only.",
          "Choose a group or strategy on the same underlying, or leave the position standalone."),
    _gate("grouping_choice_unavailable", _RM, 213,
          "That choice is not available: the position, group or strategy is not in the list of open positions, "
          "or the group was already added to a strategy.",
          "Nothing was changed.", "This choice only.", "Reload your open positions and choose again."),
    _gate("grouping_entry_price_invalid", _RM, 214,
          "The entry price is not valid: it must be above zero with at most two decimal places.",
          "The leg keeps its previous entry price.", "Adopting this leg with that price.",
          "Enter a price above zero with at most two decimal places."),
    _gate("grouping_differs_from_strategy", _RM, 215,
          "Zerodha's quantity or side on {contracts} contract(s) differs from the strategy that holds it.",
          "This position is shown but not grouped, because it does not match the strategy.",
          "Adding this position to a new strategy.",
          "Check the position and the strategy against Zerodha, or use the reconciliation screen.", _REC_SLOT),
    _gate("grouping_entry_needed", _RM, 216,
          "Zerodha's average price on {contracts} leg(s) has more than two decimal places.",
          "A strategy leg holds an entry price of at most two decimal places, so it cannot hold that price as it is.",
          "Adopting this group until every leg has an entry price.",
          "Enter the entry price for each of those legs with at most two decimal places, then confirm again.",
          _REC_SLOT),
    _gate("grouping_unknown_product", _RM, 217,
          "Zerodha shows a product type on {contracts} position(s) that this platform does not recognise.",
          "This position cannot be added to a strategy.", "Adding this position to a strategy.",
          "It stays visible here. Check the product type in Zerodha.", _REC_SLOT),
    # ADR-096: adding a held position to an existing strategy (order-free). 218 retired with its "not available yet".
    _gate("grouping_strategy_not_adoptable", _RM, 224,
          "This strategy cannot take a position now: it has exited, has nothing executed yet, waits for a "
          "reconciliation, or has a change waiting to be executed.",
          "The position stays where it was and is still shown. No order was prepared.",
          "Adding positions to this strategy.",
          "Resolve the strategy first, or create a new strategy from the position, or leave it standalone."),
    _gate("grouping_strategy_holds_contract", _RM, 225,
          "The strategy would hold {contracts} contract(s) twice: it already has a leg on it, or two of the chosen "
          "positions are on it.",
          "The position stays where it was and is still shown, so no leg is counted twice. No order was prepared.",
          "Adding these positions to this strategy.",
          "Check the leg against Zerodha, or use the reconciliation screen.", _REC_SLOT),
    _gate("grouping_duplicate_row", _RM, 223,
          "Zerodha sent a second row for {contracts} contract(s) and product that it already showed.",
          "The second row is shown but not grouped, because Zerodha lists each contract and product once.",
          "Adding this position to a strategy.",
          "It stays visible here. Check the position in Zerodha, then connect again.", _REC_SLOT),
    # W-085 (ADR-083 part 1): expiry settlement notes (renumbered after W-083's 210-218).
    _gate("recon_awaiting_settlement", _RM, 219,
          "{contracts} expired contract(s) held here are not at Zerodha and have no settlement price yet.",
          "The strategy's P&L for the expired leg is not final until its settlement price arrives.",
          _REC_NONE_BLOCKED,
          "Wait for the exchange settlement price; the leg is then closed in the platform.",
          _REC_SLOT),
    _gate("recon_expired_still_at_broker", _RM, 220,
          "Zerodha still lists {contracts} expired contract(s) that the platform has already settled.",
          "None: the platform closed the expired leg at its settlement price.", _REC_NONE_BLOCKED,
          "Zerodha may remove the expired position the next morning; check again then.",
          _REC_SLOT),
    # Issue #279 items 2 and 3 (numbers follow W-085's 219-220).
    _gate("recon_expired_standalone_retired", _RM, 221,
          "{contracts} expired contract(s) recorded as standalone positions are no longer at Zerodha.",
          "None: no strategy holds them and no leg will close; the standalone record is retired.",
          _REC_NONE_BLOCKED,
          "Nothing to do. This note is shown once, then the standalone record is removed.", _REC_SLOT),
    _gate("recon_expired_quantity_differs", _RM, 222,
          "Zerodha still shows a quantity on {contracts} expired contract(s) that differs from the platform's record.",
          _REC_IMPACT, _REC_BLOCKED, _REC_RECONCILE, _REC_SLOT),
)


# Round 9 part 4: Strategy Guard refusals (ofo.strategy.guard) and the partial-execution flow's remaining texts
# (slicing refusals, a stale read, broker-versus-platform mismatches). All pending owner read.
_GUARD_NO_SEND = "No order was sent to Zerodha."
_GUARD_BLOCKED = "Sending these orders to Zerodha until you acknowledge the change."
_SLICE_NEXT = "Check the strategy's filled quantities and the contract in Zerodha, then choose again."
_MISMATCH_BLOCKED = "Completing, retrying or closing this strategy."
_MISMATCH_NEXT = "Check the order or position in Zerodha, then refresh this strategy from Zerodha and choose again."
_PORDER = {"order": OrderRef}
_PCONTRACT = {"contract": ContractSymbol}

_PART4_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("guard_risk_profile_changed", _SV, 301, "This action changes your strategy's risk profile",
          "The strategy's maximum profit, maximum loss, breakevens, premium, margin or position would differ from "
          "what it is now.", _GUARD_BLOCKED,
          "Read the before and after figures shown with this, then acknowledge the change or discard the action."),
    _gate("guard_not_checked", _SV, 302,
          "Strategy Guard has not checked this exact action for this strategy and version.",
          _GUARD_NO_SEND, "Sending these orders to Zerodha.", "Check the action again, then confirm it."),
    _gate("guard_acknowledgement_required", _SV, 303,
          "This action changes your strategy's risk profile: {rows}.", _GUARD_NO_SEND, _GUARD_BLOCKED,
          "Read the before and after figures, acknowledge the change, then confirm again.", {"rows": RiskRows}),
    _gate("partial_ready_risk_changed", _PE, 114,
          "This action changes your strategy's risk profile. {count} order(s) ready for your confirmation.",
          "Nothing is sent to Zerodha until you acknowledge the change and confirm.",
          "Sending these orders until you acknowledge the change and confirm them.",
          "Read the before and after figures, then acknowledge the change and confirm the orders, or discard them.",
          {"count": Count}),
    _gate("partial_slice_not_whole_lots", _PE, 115,
          "Nothing prepared: {units} units of {contract} is not a whole number of lots of {lot}.",
          "Zerodha accepts orders only in whole lots.", _PARTIAL_BLOCKED, _SLICE_NEXT,
          {"units": Count, "contract": ContractSymbol, "lot": Count}),
    _gate("partial_slice_freeze_below_lot", _PE, 116,
          "Nothing prepared: the freeze quantity for {contract} is below one lot of {lot}.",
          "Orders for this contract cannot be split into whole lots within the freeze quantity.",
          _PARTIAL_BLOCKED, _SLICE_NEXT, {"contract": ContractSymbol, "lot": Count}),
    _gate("partial_slice_too_many_orders", _PE, 117,
          "Nothing prepared: {units} units of {contract} at a freeze of {freeze} would need more than {limit} orders.",
          "The orders for this contract exceed the number this platform prepares at once.",
          _PARTIAL_BLOCKED, _SLICE_NEXT,
          {"units": Count, "contract": ContractSymbol, "freeze": Count, "limit": Count}),
    _gate("partial_slice_no_lot_size", _PE, 118,
          "Nothing prepared: the instrument list has {count} instruments with the symbol {contract}, so its lot "
          "size is unknown.", "Order sizes cannot be checked against the exchange lot size.", _PARTIAL_BLOCKED,
          "Refresh the instrument list, then choose again.", {"count": Count, "contract": ContractSymbol}),
    _gate("partial_slice_freeze_unusable", _PE, 120,
          "Nothing prepared: the freeze quantity for {contract} is missing or not a whole number above 0.",
          "Orders for this contract cannot be split without a usable freeze quantity.",
          _PARTIAL_BLOCKED, _SLICE_NEXT, {"contract": ContractSymbol}),
    _gate("partial_read_stale", _PE, 119,
          "Nothing prepared: the positions loaded from Zerodha became too old while the orders were being "
          "prepared.", "Orders based on an old read could add to positions that have since changed.",
          _PARTIAL_BLOCKED, "Refresh the strategy's positions from Zerodha, then choose again."),
    _gate("partial_mismatch_unknown_order", _RM, 301,
          "Zerodha shows order {order} that the platform has no record of.",
          "This strategy's positions may include orders the platform did not place.", _MISMATCH_BLOCKED,
          _MISMATCH_NEXT, _PORDER),
    _gate("partial_mismatch_other_strategy", _RM, 302, "Order {order} belongs to another strategy.",
          "The platform cannot count this order toward this strategy.", _MISMATCH_BLOCKED, _MISMATCH_NEXT, _PORDER),
    _gate("partial_mismatch_order_unmatched", _RM, 303,
          "Order {order} could not be matched with this strategy's record.",
          "The platform cannot confirm this order's state.", _MISMATCH_BLOCKED, _MISMATCH_NEXT, _PORDER),
    _gate("partial_mismatch_order_missing", _RM, 304,
          "Order {order} is not in Zerodha's order list {seconds}s after it was sent.",
          "The platform cannot tell whether this order was placed.", _MISMATCH_BLOCKED, _MISMATCH_NEXT,
          {"order": OrderRef, "seconds": Count}),
    _gate("partial_mismatch_outside_plan", _RM, 305,
          "{contract}: Zerodha shows a position outside this strategy's plan.",
          "The strategy's position does not match its plan.", _MISMATCH_BLOCKED, _MISMATCH_NEXT, _PCONTRACT),
    _gate("partial_mismatch_quantity", _RM, 306,
          "{contract}: Zerodha shows {units} units; the plan allows 0 to {limit}.",
          "The strategy's position does not match its plan.", _MISMATCH_BLOCKED, _MISMATCH_NEXT,
          {"contract": ContractSymbol, "units": Int, "limit": Int}),
    _gate("partial_mismatch_fills_differ", _RM, 307,
          "The fills the platform confirmed ({ledger}) differ from the positions Zerodha shows ({broker}).",
          "The strategy's position cannot be trusted until the difference is explained.", _MISMATCH_BLOCKED,
          _MISMATCH_NEXT, {"ledger": UnitsByContract, "broker": UnitsByContract}),
    _gate("partial_mismatch_unresolved", _RM, 308, "This strategy has an unresolved reconciliation mismatch.",
          "The strategy's position cannot be trusted until it is reconciled.", _MISMATCH_BLOCKED,
          "Reconcile this strategy first, then choose again."),
    _gate("partial_mismatch_product_ambiguous", _RM, 309,
          "{contract}: Zerodha shows this contract in more than one product and the platform's own orders do not "
          "say which one belongs to this strategy.",
          "The platform cannot tell which position this strategy would reduce.", _MISMATCH_BLOCKED,
          "Check in Zerodha which product holds this strategy's position, then refresh this strategy from "
          "Zerodha and choose again.",
          _PCONTRACT),
    _gate("partial_mismatch_other_product_only", _RM, 310,
          "{contract}: the strategy's own position (the product its fills carry) is not open at Zerodha; Zerodha "
          "shows a position in another product on this contract that the platform did not place.",
          "The platform cannot treat that other position as this strategy's.", _MISMATCH_BLOCKED,
          "Check the position in Zerodha; the platform will not close the other position for this strategy.",
          _PCONTRACT),
)

# --- Round 9 part 6: the API boundary (backend/ofo_app/errors.py). Any exception that is not `UserFacing` shows the
# first; a request the API cannot read, or an address it does not serve, shows the other two. The exception's own
# text is logged with the reference, never shown. New: awaiting the owner's read.
_BOUNDARY_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("internal_system_request_failed", _IS, 2,
          "An unexpected server error stopped this request (reference {reference}).",
          "The action you asked for was not completed.", "This request, until the issue is resolved.",
          "Try again in a few minutes; contact support with the reference if this keeps happening.",
          {"reference": Code}),
    _gate("user_input_request_invalid", _UI, 2,
          "Some of the values sent with this request are missing or not in the expected form.",
          "The request was not carried out.", "This request, until its values are corrected.",
          "Check the values you entered and try again."),
    _gate("user_input_request_not_available", _UI, 3,
          "The page or action you asked for is not available here.",
          "Nothing was changed.", "This request.",
          "Go back to the previous page and choose again."),
    # Fix round (review MINOR): a 401 is a sign-in problem, a 503 a service that is down for now, not a 500.
    _gate("entitlement_access_sign_in_required", _EA, 2,
          "You are not signed in, or your sign-in has ended.",
          "Your account's strategies and actions cannot be shown or changed.", "This request, until you sign in.",
          "Sign in again, then repeat the action."),
    _gate("internal_system_service_unavailable", _IS, 3,
          "This service is not available at the moment.",
          "The action you asked for was not carried out.", "This request, while the service is unavailable.",
          "Wait a few minutes and try again."),
)

# --- W-058 (REQ-015 AC-6/AC-9, REQ-063): the Zerodha login link and callback (backend/ofo_app/routes/broker.py).
# Each refusal keeps the meaning of the fixed message W-058 showed before the merge onto W-024 and adds the other
# three parts. Nothing is ever stored on a refusal. Owner read 2026-10-08 (kite_busy: awaiting the owner's read).
# Fix round 1: a busy or unreachable Zerodha, and our own login cap, are broker-authentication failures (the login did
# not complete), not internal-system bugs; their HTTP status comes from the failure's source (ofo_app.errors.Failure).
_LOGIN_IMPACT = "Your Zerodha account was not connected, and nothing was saved."
_LOGIN_BLOCKED = "Connecting your Zerodha account."
_LOGIN_AGAIN = "Start the Zerodha login again from the account page."

_BROKER_LOGIN_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("broker_login_not_completed", _BA, 301, "The Zerodha login was not completed on Zerodha's page.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, _LOGIN_AGAIN),
    _gate("broker_state_invalid", _BA, 302, "This Zerodha login link has expired or was already used.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, _LOGIN_AGAIN),
    _gate("broker_login_busy", _BA, 308, "Too many Zerodha logins are in progress at the moment.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, "Wait a few minutes, then start the Zerodha login again."),
    _gate("broker_user_mismatch", _BE, 301, "This Zerodha account is not the one connected to this platform.",
          "Nothing was changed; the connected Zerodha account stays as it was.", _LOGIN_BLOCKED,
          "Log in with the Zerodha account that is connected to this platform."),
    _gate("kite_no_user_id", _BA, 303, "Zerodha did not return a user for this login.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, _LOGIN_AGAIN),
    _gate("kite_no_access_token", _BA, 304, "Zerodha did not return a session for this login.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, _LOGIN_AGAIN),
    _gate("kite_token_exception", _BA, 305, "Zerodha did not accept this login: its login code expired or was used.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, _LOGIN_AGAIN),
    _gate("kite_input_exception", _BA, 306, "Zerodha did not accept the details sent for this login.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, _LOGIN_AGAIN),
    _gate("kite_refused", _BA, 307, "Zerodha did not accept this login.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, _LOGIN_AGAIN),
    _gate("kite_unavailable", _BA, 309, "Zerodha could not be reached to finish this login.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, "Wait a moment, then start the Zerodha login again."),
    _gate("kite_busy", _BA, 310, "Zerodha is handling too many requests to finish this login right now.",
          _LOGIN_IMPACT, _LOGIN_BLOCKED, "Wait a minute, then start the Zerodha login again."),
    _gate("broker_store_failed", _IS, 303, "The Zerodha session could not be saved.",
          "Your Zerodha account was not connected; no part of the session was kept.", _LOGIN_BLOCKED,
          _LOGIN_AGAIN),
)


# --- W-061 (REQ-038 AC-5): Save Draft refusals (backend/ofo_app/routes/strategies.py). New: awaiting the owner's read.
_STRATEGY_DRAFT_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("strategy_contract_not_in_catalogue", _SV, 401,
          "A contract in this strategy is not in the instrument list.",
          _NOT_SAVED, _SAVING, "Pick the contract again from the "
                                                                          "instrument list."),
    _gate("strategy_contract_terms_changed", _SV, 402,
          "The instrument list now describes one of this strategy's contracts differently from the strategy.",
          _NOT_SAVED, "Using this strategy until its contracts are chosen again.",
          "Pick the contracts again from the instrument list; nothing is replaced for you."),
    _gate("strategy_contract_not_live", _SV, 403,
          "A contract in this strategy is no longer live in the instrument list.",
          _NOT_SAVED, _SAVING, "Replace that leg with a live contract."),
    _gate("strategy_quantity_not_lot_multiple", _SV, 404,
          "A leg's quantity is not a whole number of lots.",
          _NOT_SAVED, _SAVING, "Enter a quantity that is a whole number of lots."),
    _gate("strategy_underlying_mismatch", _SV, 405,
          "A leg's contract belongs to a different underlying than the strategy.",
          _NOT_SAVED, _SAVING, "Pick a contract of the strategy's own underlying."),
    _gate("strategy_name_not_allowed", _SV, 406,
          "A risk limit or preference uses a name that is not on the allowed list.",
          _NOT_SAVED, _SAVING, "Use only the allowed risk-limit and preference names."),
    _gate("strategy_underlying_fixed", _SV, 407,
          "A saved strategy keeps the underlying it was created with.",
          _NOT_SAVED, "Changing the underlying of this strategy.", "Create a new strategy for the other underlying."),
    _gate("strategy_definition_invalid", _SV, 408,
          "This strategy definition cannot be saved as sent.",
          _NOT_SAVED, _SAVING, "Check the legs, risk limits and preferences and try again."),
    # 27 Nov 2026 live screen test, item 4 (wording pending owner read): the cause of "cannot be saved as sent"
    # when two legs are one contract; the legs are named as numbered on screen and the contract as the screens print it.
    _gate("strategy_duplicate_leg_same_side", _SV, 524,
          "Legs {first} and {second} are the same contract and side ({contract}, {side}).",
          _NOT_SAVED, _SAVING,
          "Join them into one leg with more lots, or change one of them.",
          {"first": Count, "second": Count, "contract": ContractName, "side": SideWord}),
    _gate("strategy_duplicate_leg_opposite_sides", _SV, 525,
          "Legs {first} and {second} are the same contract ({contract}), one {side} and one {other}.",
          _NOT_SAVED, _SAVING,
          "A strategy holds one leg per contract: remove one of them, or change one to a different contract.",
          {"first": Count, "second": Count, "contract": ContractName, "side": SideWord, "other": SideWord}),
    # Issue 805 (wording pending owner read): the other causes of "cannot be saved as sent", each with its own.
    _gate("strategy_no_legs", _SV, 528, "This strategy has no legs.", _NOT_SAVED, _SAVING,
          "Add at least one leg and save again."),
    _gate("strategy_too_many_legs", _SV, 529, "This strategy has {legs} legs. A strategy holds at most {limit}.",
          _NOT_SAVED, _SAVING, "Remove legs until there are {limit} or fewer, then save again.",
          {"legs": Count, "limit": Count}),
    _gate("strategy_leg_futures_strike", _SV, 530,
          "Leg {leg} is a futures leg with a strike price. A futures contract has no strike price.", _NOT_SAVED,
          _SAVING, _PICK_AGAIN, {"leg": Count}),
    _gate("strategy_leg_strike_invalid", _SV, 531, "Leg {leg} has a strike price that cannot be saved.", _NOT_SAVED,
          _SAVING, _PICK_AGAIN, {"leg": Count}),
    _gate("strategy_leg_quantity_invalid", _SV, 532, "Leg {leg} has a quantity outside 1 to {limit} units.",
          _NOT_SAVED, _SAVING, "Change the quantity on that leg and save again.", {"leg": Count, "limit": Count}),
    _gate("strategy_leg_unreadable", _SV, 533, "Leg {leg} has a side, instrument or expiry that cannot be saved.",
          _NOT_SAVED, _SAVING, _PICK_AGAIN, {"leg": Count}),
    _gate("strategy_two_legs_one_contract", _SV, 534, "Two legs are on the same contract.", _NOT_SAVED, _SAVING,
          "Keep one leg per contract, then save again."),
    _gate("strategy_underlying_not_supported", _SV, 535, "The underlying of this strategy is not supported.",
          _NOT_SAVED, _SAVING, "Create the strategy for one of: " + _SUPPORTED + "."),
    _gate("strategy_named_values_invalid", _SV, 536,
          "A risk limit or preference is listed twice, or there are more than can be saved.", _NOT_SAVED, _SAVING,
          "Enter each risk limit and preference once and save again."),
    _gate("strategy_revision_conflict", _SV, 409,
          "This strategy was changed by another action after you opened it.",
          _NOT_SAVED, "Applying your change to the newer version.", "Reload the strategy and make the change again."),
    _gate("strategy_stored_unreadable", _SV, 410,
          "The saved form of this strategy can no longer be read.",
          _NOT_SAVED, "Opening or restoring this strategy.", "Contact support; the saved strategy was left as it is."),
    # W-122 (REQ-109 AC-1, AC-5): starting paper tracking of a saved strategy.
    _gate("tracking_prices_not_live", _SV, 411,
          "Prices are not live for every leg of this strategy.",
          "Tracking did not start and nothing was stored; a tracking start never uses a guessed price.",
          "Starting tracking of this strategy.", "Try again when the prices update."),
    _gate("tracking_already_started", _SV, 412,
          "This strategy is already being tracked.",
          "Nothing was changed.", "Starting a second tracking of this strategy.",
          "Open this strategy's tracking panel."),
    _gate("tracking_not_connected", _SV, 413,
          "Live prices are not connected.",
          "Tracking did not start and nothing was stored.", "Starting tracking of this strategy.",
          "Connect your Zerodha account and try again."),
    # W-122 round 3: a leg's stored contract expired, was delisted, or its exchange token now belongs to another
    # contract (ofo_app.tracked_contracts); it is never priced, so tracking cannot start.
    _gate("tracking_contract_not_live", _SV, 414,
          "A leg of this strategy is no longer a live contract (expired, delisted, or its exchange token now belongs "
          "to another contract).",
          "Tracking did not start and nothing was stored; a leg is never priced from another contract.",
          "Starting tracking of this strategy.", "Rebuild the strategy on live contracts and save it again."),
    # Issue #500: the same states on Execute's entry legs (ofo_app.tracked_contracts); no order is built for them.
    _gate("gate_contract_not_live", _SV, 415,
          "A leg of this strategy is no longer a live contract (expired, delisted, or its exchange token now belongs "
          "to another contract).",
          "No order was prepared or sent; a leg is never priced or ordered as another contract.",
          "Executing this strategy.", "Rebuild the strategy on live contracts and save it again."),
    # W-144 (REQ-038 AC-2, AC-3; ADR-019): versions after the first execution.
    _gate("strategy_restore_after_execution", _SV, 416,
          "This strategy has executed, so an earlier draft cannot be restored over it.",
          "Nothing was changed; the active version stays as it was executed.", "Restoring a pre-execution draft.",
          "Edit the strategy to propose a new version instead."),
    _gate("strategy_version_pending", _SV, 417,
          "This strategy has an execution or a proposed version still waiting for its result.",
          "Nothing was changed; the active version stays as it is.", "Changing or confirming the strategy now.",
          "Wait for the result, or open Zerodha to see the outcome of the order, then try again."),
    _gate("strategy_reconciliation_required", _SV, 418,
          "Zerodha's position for this strategy differs from its active version, or the platform could not "
          "compare them.",
          "Nothing was changed; the strategy stays blocked until the difference is resolved.",
          "Changing or confirming the strategy.",
          "Open the strategy's reconciliation and record how the difference was resolved."),
    # W-151 (REQ-119 AC-5): Execute names the saved revision its review was built from; another saved version since.
    _gate("execute_plan_changed", _SV, 419,
          "Your plan changed after you reviewed it.",
          "No order was prepared and nothing was stored; orders are only prepared from the plan you reviewed.",
          "Preparing orders from an older version of this strategy.",
          "Review the current plan, then prepare the orders again."),
    # W-157 (REQ-134 AC-1): the name a user gives a saved strategy.
    _gate("strategy_name_empty", _SV, 430,
          "Give the strategy a name.",
          "The strategy was not saved or renamed.", "Saving or renaming this strategy.",
          "Type a name of 1 to 20 characters, then save again."),
    _gate("strategy_name_invalid", _SV, 431,
          "A strategy name is 1 to 20 characters on one line.",
          "The strategy was not saved or renamed.", "Saving or renaming this strategy.",
          "Shorten the name or remove line breaks and control characters, then save again."),
    # W-156 (REQ-070 AC-6, ADR-118): a strategy that sent a basket is never deleted.
    _gate("strategy_delete_after_basket", _SV, 432,
          "Orders were already sent for this strategy, so it cannot be deleted.",
          "The strategy and its history were not changed.", "Deleting this strategy.",
          "Its history stays readable."),
    # ADR-292 / ADR-330 (8) S-03: a strategy held at the user's broker is refused with its own sentence.
    _gate("strategy_delete_held_at_broker", _SV, 512,
          "This strategy is marked as held at your broker, so it cannot be deleted.",
          "The strategy and its history were not changed.", "Deleting this strategy.",
          "Its history stays readable."),
    # ADR-330 (8): one item of a bulk delete hit an unexpected error; the others were still deleted.
    _gate("strategy_bulk_delete_item_failed", _SV, 513,
          "This strategy could not be deleted because of an unexpected error, so it was left as it is.",
          "The strategy and its history were not changed.", "Deleting this strategy.",
          "Try deleting it again on its own."),
    _gate("strategy_bulk_delete_too_many", _SV, 514,
          "You can delete at most 200 strategies at once.",
          "No strategy was deleted.", "This bulk delete.",
          "Select fewer strategies and delete again."),
    # ADR-330 (8): the one line a bulk delete answers with; the kept sentence is the single delete's own.
    _gate("strategy_bulk_summary_none_kept", _SV, 515,
          "{deleted} deleted",
          "Every selected strategy was deleted; Undo brings them back.", "Nothing.",
          "Nothing more to do.", {"deleted": Count}),
    _gate("strategy_bulk_summary_each", _SV, 516,
          "{deleted} deleted, {kept} kept: see each row",
          "The kept strategies were not changed.", "Deleting the kept strategies.",
          "Read the reason on each kept row.", {"deleted": Count, "kept": Count}),
    _gate("strategy_bulk_summary_held_at_broker", _SV, 517,
          "{deleted} deleted, {kept} kept: This strategy is marked as held at your broker, so it cannot be deleted.",
          "The kept strategies were not changed.", "Deleting the kept strategies.",
          "Read the reason on each kept row.", {"deleted": Count, "kept": Count}),
    _gate("strategy_bulk_summary_orders_sent", _SV, 518,
          "{deleted} deleted, {kept} kept: Orders were already sent for this strategy, so it cannot be deleted.",
          "The kept strategies were not changed.", "Deleting the kept strategies.",
          "Read the reason on each kept row.", {"deleted": Count, "kept": Count}),
    _gate("strategy_bulk_summary_not_found", _SV, 519,
          "{deleted} deleted, {kept} kept: The page or action you asked for is not available here.",
          "The kept strategies were not changed.", "Deleting the kept strategies.",
          "Read the reason on each kept row.", {"deleted": Count, "kept": Count}),
    _gate("strategy_bulk_summary_changed", _SV, 520,
          "{deleted} deleted, {kept} kept: This strategy was changed by another action after you opened it.",
          "The kept strategies were not changed.", "Deleting the kept strategies.",
          "Read the reason on each kept row.", {"deleted": Count, "kept": Count}),
    _gate("strategy_bulk_summary_failed", _SV, 521,
          "{deleted} deleted, {kept} kept: "
          "This strategy could not be deleted because of an unexpected error, so it was left as it is.",
          "The kept strategies were not changed.", "Deleting the kept strategies.",
          "Read the reason on each kept row.", {"deleted": Count, "kept": Count}),
    # ADR-330 (8) busy store (S-02; new wording approved by the owner as written, ADR-330 (26), 26 Nov 2026).
    _gate("store_busy", _SV, 522,
          "This strategy is busy with another action, so nothing was changed.",
          "The strategy and its history were not changed.", "This action on this strategy.",
          "Wait a moment, then try again."),
    # NEW-T66 finish (ADR-330 (37), owner 26 Nov 2026): opening ?strategy=<id> for a strategy that does not exist.
    _gate("strategy_not_found", _SV, 523,
          "This strategy was not found. It may have been deleted.",
          "Nothing was opened or changed.", "Opening this strategy.",
          "Open My Strategies to choose another one."),
    # Hotfix plan-save-1127 (ADR-330 (5)): a plan save that needs a price (a rupee Target beside a percent,
    # a dated time exit) and did not get one in time. New wording, pending owner read (27 Nov 2026).
    _gate("plan_save_prices_not_read", _SV, 526,
          "Prices could not be read in time to check this plan.",
          "The plan was not saved; the plan you had is unchanged.", "Saving this plan.",
          "Try again when prices update, or save without the rupee Target or time-exit date."),
    # Hotfix plan-read-1127 (ADR-330 (5)): a PERCENT stop save whose expiry kind (weekly or monthly) is not known, so
    # the stop row to write is not known. New wording, pending owner read (27 Nov 2026).
    _gate("plan_save_percent_stop_not_read", _SV, 527,
          "The stop could not be saved: whether this trade expires weekly or monthly could not be read.",
          "The plan was not saved; the plan you had is unchanged.", "Saving a percent stop.",
          "Try again when prices update, or save the stop as a rupee amount."),
    # GC-BP step 5 (REQ-109 AC-4, AC-5): paper exit of tracked legs.
    _gate("tracking_exit_prices_not_live", _SV, 433,
          "Prices are not live; try again when they update.",
          "No leg was exited and nothing was stored; a paper exit never uses a guessed price.",
          "Exiting these paper legs.", "Try again when the prices update."),
    _gate("tracking_leg_already_exited", _SV, 434,
          "A leg you chose has already been exited on paper.",
          "No leg was exited and nothing was changed; a paper exit is recorded once per leg.",
          "Exiting these paper legs.", "Reload the tracking panel and choose only open legs."),
    _gate("tracking_exit_legs_invalid", _SV, 435,
          "A leg you chose is not a leg of this tracked strategy, or is listed twice.",
          "No leg was exited and nothing was stored.", "Exiting these paper legs.",
          "Reload the tracking panel and choose its open legs."),
    # GC-BP step 8 (Opus review M2): an exit of a leg whose contract is no longer live; retrying cannot help, so it is
    # not tracking_exit_prices_not_live, and Start tracking's own words ("Tracking did not start") would be false here.
    _gate("tracking_exit_contract_not_live", _SV, 436,
          "A leg you chose is no longer a live contract (expired, delisted, or its exchange token now belongs to "
          "another contract).",
          "No leg was exited and nothing was stored; a leg is never priced from another contract.",
          "Exiting these paper legs.", "Exit only the legs whose contracts are still live."),
    # GC-TP step 1b (REQ-109 AC-1, AC-4; ADR-207): typed paper orders on the paper order book.
    _gate("paper_price_invalid", _SV, 437,
          "A price must be above 0 and a multiple of 0.05.",
          "No order was stored; a paper order is never placed at a price the exchange would not take.",
          "Placing these paper orders.",
          "Type a price above 0 that is a multiple of 0.05, then place the orders again."),
    _gate("paper_exit_exceeds_open", _SV, 438,
          "An exit is larger than the quantity you have open in that contract.",
          "No order was stored; a paper exit only closes what is open on the same contract.",
          "Placing these paper orders.",
          "Choose an exit on the opposite side that is no larger than the open quantity."),
    # ADR-330 (71), new wording, pending owner read: a paper exit that would leave a sold option unprotected
    _gate("paper_exit_leaves_sold_bare", _SV, 592,
          "This exit would leave sold options without a bought option protecting them: {legs}.",
          "No order was stored; your position is unchanged.",
          "Placing these paper orders.",
          "Exit those sold lots in the same order, or keep the bought lots until they are closed.",
          {"legs": ContractNames}),
    # #731, new wording, pending owner read: an exit prepared from a screen that another tab or device has overtaken
    _gate("paper_exit_open_changed", _SV, 593,
          "{contract} now has {now} units open; the screen you exited from showed {seen}.",
          "No order was stored; your position is unchanged.",
          "Placing these paper orders.",
          "Check what is open now, then exit again.",
          {"contract": ContractName, "now": Int, "seen": Int}),
    _gate("paper_exit_open_flipped", _SV, 594,
          "{contract} is now open on the opposite side from the screen you exited from.",
          "No order was stored; your position is unchanged.",
          "Placing these paper orders.",
          "Check what is open now, then exit again.",
          {"contract": ContractName}),
    _gate("paper_contract_not_tradable", _SV, 439,
          "A contract you chose is not a live contract (missing, expired, delisted, or its exchange token now "
          "belongs to another contract).",
          "No order was stored; a paper order is never placed on a contract that is not live.",
          "Placing these paper orders.", "Choose a contract that is still live, then place the orders again."),
    # Lane FD2 (ADR-017; #869, #871): the order request key. All pending owner read.
    _gate("request_key_other_strategy", _SV, 580,
          "This request key was already used for another strategy.",
          "No order was stored; one request key belongs to one set of orders on one strategy.",
          "Placing these paper orders.", "Press Confirm again to place the orders with a new request key."),
    _gate("request_key_different_body", _SV, 581,
          "This request key was already used for a different order set.",
          "No order was stored; a repeat of a request must carry the same orders as the first.",
          "Placing these paper orders.",
          "Read the strategy's orders, then press Confirm again if you still want them."),
    _gate("request_key_in_progress", _SV, 582,
          "The first request with this key is still being placed.",
          "No order was stored by this repeat; the first request decides what is stored.",
          "Placing these paper orders again.", "Wait a moment and read the strategy's orders before you try again."),
    _gate("request_key_store_unavailable", _SV, 583,
          "The app could not check whether these orders were already placed.",
          "With the check down, a second copy of the same order could be stored.",
          "Placing these paper orders.", "Read the Orderbook before you try again."),  # ADR-330 (86)
    _gate("request_key_already_prepared", _SV, 585,
          "A basket was already prepared for this press.",
          "No new basket was prepared, so the same orders cannot be sent to Zerodha twice from one press.",
          "Preparing this basket again.", "Open this strategy's plan to see the basket that was prepared."),
    # Lane RA N5 (review of round 2): the server's own commit deadline (the page gives up at 10 s); it is NOT the busy
    # store. New wording, pending the owner's read.
    _gate("order_request_too_slow", _SV, 586,
          "This took too long, so no order was stored.",
          "Nothing was stored and the strategy was not changed; pressing again places the orders once.",
          "Placing these paper orders.", "Press Place again."),
    # Lane RA2 (Opus review of F-3), new wording, pending the owner's read: the stop WAS saved, only the list read after
    # the save failed twice. Never worded as a failure; never an empty list that reads "no stops".
    _gate("paper_trigger_saved_list_unread", _SV, 591,
          "Your stop was saved, but the list of stops could not be read just now.",
          "Nothing was lost and nothing needs to be set again.",
          "Showing the saved stops.", "Reload this page to see the list."),
    # Lane RA2 item 9 (FE3's Return-door sentence), new wording, pending the owner's read: the Return found that the
    # strategy's recorded plans changed while the user was at Kite (another press or tab). Nothing was recorded.
    _gate("execution_return_changed", _SV, 589,
          "Something changed on this strategy while you were away at Kite, so nothing was recorded.",
          "Nothing was recorded and nothing was sent; Zerodha was not asked to change anything.",
          "Recording the result of your Kite orders.", "Press Return again."),
    # Lane B2 (ADR-016 to ADR-019, ADR-330 (58)): while an earlier order request of the strategy has no known result,
    # every further order request is refused whatever its key or body (``ofo_app.order_outcome``). New wording,
    # pending the owner's read.
    _gate("order_outcome_unknown", _SV, 590,
          "An earlier order for this strategy has no known result yet.",
          "No order was stored by this request; another order now could double the position.",
          "Placing these orders.", "Read the strategy's orders, then try again in a couple of minutes."),
    # Lane R1 (ADR-330 (73), pending owner read): the paper store takes no order for a REAL position (its exit, add and
    # stop are stored as records from its own row). The three codes stay (the store's structural refusal).
    *(_gate(code, _SV, number,
            "This is a real position, so no paper order is placed for it.",
            "Your exit, add or stop for a real position is stored from its row; nothing is sent to Zerodha.",
            "Placing a paper order on a real position.", "Use the row's Exit or Stops, then place it in Kite.")
      for code, number in (("real_position_exit_refused", 584), ("real_position_open_refused", 587),
                           ("real_position_add_refused", 588))),
    # GC-ICGUIDE g10 (audit C9; ADR-255): the plan's most adjustments, enforced when the orders are saved.
    _gate("paper_adjustment_limit", _SV, 505,
          "These orders open or add to a leg, and there is no room left: plan maximum of {limit} reached.",
          # ADR-358 (wording pending owner read): true for either answer to adjustments.part_exit_counts
          "No order was stored; the entry is not an adjustment, and a partial exit is one unless your Preferences "
          "say it is not.",
          "Placing these paper orders.",
          "Close or reduce legs instead, exit the whole strategy, or raise the plan's most adjustments, then place "
          "the orders again.",
          {"limit": Count}),
    _gate("paper_adjustment_limit_unread", _SV, 506,
          "The plan's most adjustments could not be read, so these orders cannot be checked against it.",
          "No order was stored; an order that opens or adds to a leg is never saved unchecked against that limit.",
          "Placing these paper orders.", "Place the orders again in a moment."),
    _gate("paper_strategy_closed", _SV, 507,
          "This strategy is closed: every leg was exited, so it takes no new position.",
          "No order was stored; a closed strategy is never reopened.",
          "Placing these paper orders.", "Build a new strategy for a new position."),
    # GC-TRACK1 k07 (ADR-292 (2)): a strategy typed in as held at the user's own broker.
    _gate("held_entry_later_than_now", _SV, 508,
          "The time you entered this position is later than now.",
          "No order was stored; a position you already hold cannot have been entered in the future.",
          "Saving this position as held at your broker.",
          "Type the time you really entered it, which is now or earlier, then save again."),
    _gate("held_entry_after_expiry", _SV, 509,
          "The time you entered this position is after the expiry of one of its legs ({expiry}).",
          "No order was stored; a leg cannot be entered after its contract has expired.",
          "Saving this position as held at your broker.",
          "Type an entry time on or before {expiry}, then save again.", {"expiry": Date}),
    _gate("held_entry_not_a_first_open_basket", _SV, 510,
          "A position held at your broker can only be saved as the first orders of a strategy, all of them opening "
          "orders.",
          "No order was stored; a strategy that already has orders, or an exit, is not an entry.",
          "Saving this position as held at your broker.",
          "Save it on a new strategy with opening orders only, or save these orders without the held entry time."),
    # GC-TRACK1 k08 (ADR-283 (1)): a basket is saved only with its rule starting point, the index price at the fill.
    _gate("paper_index_price_unavailable", _SV, 511,
          "The live index price is not available, so these orders cannot be saved with their starting point.",
          "No order was stored; your rules start from the market at the moment you save, so a basket is never saved "
          "without it.",
          "Placing these paper orders.",
          "Check that the live price feed is connected during market hours, then place the orders again."),
    # GC-TP step 7a (REQ-109 AC-8; ADR-207 (5)): paper stop triggers.
    _gate("paper_trigger_level_invalid", _SV, 440,
          "A stop level must be above 0 and a multiple of 0.05.",
          "No stop was set; a paper stop is never armed at a level the exchange would not quote.",
          "Setting this paper stop.", "Type a level above 0 that is a multiple of 0.05, then set the stop again."),
    _gate("paper_trigger_leg_not_open", _SV, 441,
          "A stop-loss names a contract that is not open in this strategy.",
          "No stop was set; a stop-loss only exits a contract you hold.",
          "Setting this paper stop.", "Choose a contract that is open in this strategy, then set the stop again."),
    _gate("paper_trigger_nothing_open", _SV, 442,
          "This strategy has nothing open, so there is nothing for a stop to exit.",
          "No stop was set.",
          "Setting this paper stop.", "Place a paper order to open a position first, then set the stop."),
    _gate("paper_trigger_already_crossed", _SV, 444,
          "the live price is already at or beyond this level, so this exit would close the trade straight away. "
          "To close now, use Exit.",
          "No stop was set; nothing was exited.",
          "Setting this paper stop.",
          "Choose a level the price has not reached yet, or use Exit to close the trade now."),
    _gate("paper_trigger_leg_already_crossed", _SV, 445,
          "the live price is already at or beyond this level, so this stop would close the leg straight away. "
          "To close now, use Exit.",
          "No stop was set; nothing was exited.",
          "Setting this paper stop.",
          "Choose a level the price has not reached yet, or use Exit to close the leg now."),
    _gate("paper_trigger_price_unreadable", _SV, 446,  # ADR-327 (2): market open, the live price cannot be read
          "the live price could not be read, so this level cannot be checked. Try again in a moment.",
          "No stop was set; nothing was exited.",
          "Setting this paper stop.",
          "Press Save again once the live prices are showing."),
    _gate("paper_trigger_already_fired", _SV, 443,
          "This stop has already fired (or was already cancelled) and cannot be cancelled.",
          "Nothing was changed; a fired stop has already exited its legs.",
          "Cancelling this paper stop.", "Read the strategy's orderbook for the exit it made."),
)

# --- W-076 (ADR-081, REQ-054 AC-4): the freeze limit on the order review (ofo.execution.freeze). New: awaiting the
# owner's read. The review block never splits a leg; the warning is shown while no limit is stored.
_FREEZE_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("freeze_limit_exceeded", _SV, 501,
          "{contract}: {units} units ({lots} lots) is at or above the exchange freeze limit of {limit} units; "
          "the largest single order allowed is {max_units} units ({max_lots} lots).",
          "The exchange rejects an order at or above its freeze limit, so this leg cannot be sent as one order.",
          "Execution of this strategy, until this leg is within the limit.",
          "Reduce this leg to {max_lots} lots or fewer, then review the strategy again.",
          {"contract": ContractSymbol, "units": Count, "lots": Count, "limit": Count, "max_units": Count,
           "max_lots": Count}),
    _gate("freeze_limit_unknown", _SV, 502,
          "No exchange freeze limit is stored for {contract}, so Zerodha may reject a large order.",
          "The review cannot tell whether this leg's quantity is within the exchange limit.",
          "Nothing: this is a warning and the leg is not blocked.",
          "Check this leg's quantity against the exchange's freeze limit before sending a large order.",
          {"contract": ContractSymbol}),
    _gate("freeze_limit_stale", _SV, 503,
          "The freeze limit for {contract} was last read from the exchange file of {file_date}, {days} days ago. "
          "It may have changed; Zerodha may reject a large order.",
          "The stored limit is older than the weekly refresh, so the review cannot tell whether it is still current.",
          "Nothing: this is a warning, the stored limit is still applied and the leg is not blocked by its age.",
          "Refresh the freeze limits from the latest exchange file, then review again.",
          {"contract": ContractSymbol, "file_date": Date, "days": Count}),
)

# --- W-081 (REQ-055 AC-1/AC-4): the margin check before the Kite basket is built (ofo.execution.margin_gate). Both
# figures: `available` is Zerodha's (funds read), `required` is OURS (Zerodha's basket final total plus the ADR-094
# BUY top-up; REQ-055 AC-3: never worded as Zerodha's); amounts print with the engine's rupee formatter. New:
# awaiting the owner's read.
_MARGIN_GATE_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("margin_basket_insufficient", _MG, 201,
          "This strategy needs about {required} of margin, counting the premium at your limit prices; "
          "{available} is available in your account.",
          MARGIN_SHORTFALL_IMPACT,
          "Building the Zerodha basket for this strategy.",
          MARGIN_SHORTFALL_NEXT_ACTION,
          {"available": DisplayRupees, "required": DisplayRupees}),
)

# --- W-121 (REQ-073 AC-6, ADR-165): the order path is switched off by one server switch (ofo_app.order_path_switch);
# every route that prepares or checks an order at a broker refuses with this. New: awaiting the owner's read.
_ORDER_PATH_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("order_path_off", _UI, 4,
          "Placing orders from this app is switched off for now.",
          "No order was prepared and nothing was sent to Zerodha.", "Preparing and checking orders.",
          "You can still build, save and track strategies."),
    # GC-ADJ1 step 1b: dev/test scenario mode (ofo_app.scenario_mode) serves test data; every order route refuses.
    _gate("scenario_no_orders", _UI, 26,
          "Scenario mode: no orders. This app is showing scenario test data, not the market.",
          "No order was prepared or changed and nothing was sent to Zerodha.",
          "Placing, changing and cancelling orders, real or paper.",
          "Restart the app without the scenario setting to place orders."),
    # IC e2e paper contract decision 4: a scenario strategy is checked only under its own scenario, a real one only live.
    _gate("scenario_strategy_isolated", _UI, 193,
          "This strategy belongs to another mode: scenario test data and the market are kept apart.",
          "Nothing was checked and nothing was changed.",
          "Checking this strategy in the mode the app is running in.",
          "Open it in the app running its own scenario, or a real strategy in the app without the scenario setting."),
    # IC e2e paper contract decision 2: the dev/test frame route refuses a frame the path scenario does not have.
    _gate("scenario_frame_out_of_range", _UI, 194,
          "This scenario has no such frame.",
          "The test market did not move.",
          "Moving the scenario test market to that frame.",
          "Pick a frame from 0 to the scenario's last frame."),
)

# --- W-125 (REQ-079 AC-1, AC-6, AC-7, AC-8): ready-made shapes and quick picks, held for the Q211 legal answer.
# New: awaiting the owner's read. Nothing is placed or saved by any of these refusals.
_READY_MADE_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("ready_made_held", _UI, 5,
          "Ready-made shapes and quick picks are not available yet.",
          "No strikes were placed and nothing was saved.", "Loading a ready-made shape or a quick pick.",
          "Choose your strikes yourself in the builder."),
    _gate("ready_made_expiry_missing", _UI, 6,
          "This shape needs an expiry that {underlying} does not have in the instrument list.",
          "No strikes were placed and nothing was saved.", "Loading this shape for the chosen expiry.",
          "Pick another expiry or another shape.", {"underlying": Underlying}),
    _gate("ready_made_strike_not_listed", _UI, 7,
          "A strike this shape needs is not listed for {underlying} on the chosen expiry.",
          "No strikes were placed and nothing was saved.", "Loading this shape or quick pick.",
          "Pick another expiry, or choose your strikes yourself.", {"underlying": Underlying}),
    _gate("ready_made_future_not_listed", _UI, 178,
          "A future this shape needs is not listed for {underlying} on or after the chosen expiry.",
          "No future was placed and nothing was saved.", "Loading this shape.",
          "Pick another expiry, or add the future yourself in the builder.", {"underlying": Underlying}),
    _gate("ready_made_distance_invalid", _UI, 8,
          "That distance is not one of the distances offered for {underlying}.",
          "No strikes were placed and nothing was saved.", "Loading this quick pick.",
          "Pick one of the distances shown.", {"underlying": Underlying}),
    _gate("ready_made_sold_not_otm", _UI, 210,  # ADR-262; pending owner read
          "Your condor settings would sell a {underlying} strike at or in the money.",
          "No strikes were placed and nothing was saved.", "Loading this shape.",
          "Set the sold strikes further from the index in Preferences.", {"underlying": Underlying}),
    _gate("ready_made_sd_unavailable", _UI, 211,  # ADR-262; pending owner read
          "One standard deviation for {underlying} cannot be worked out from the option prices now.",
          "No strikes were placed and nothing was saved.", "Loading this shape by standard deviations.",
          "Wait for live option prices, or change the method in Preferences.", {"underlying": Underlying}),
    _gate("ready_made_spot_unavailable", _MD, 301,
          "The {underlying} index value is missing or out of date.",
          "Strikes are never placed from an old value, so none were placed.",
          "Loading a ready-made shape or a quick pick.",
          "Wait for live market data to return, then try again.", {"underlying": Underlying}),
    # GC-UI step 5 (REQ-091 AC-1, ADR-203): the Strategy Chart's data route while its held flag is off
    _gate("price_history_held", _UI, 104,
          "The strategy chart is not available.",
          "No price history was read.", "Opening the strategy chart.",
          "Use the payoff chart and the P&L table instead."),
)

# --- W-148 (REQ-076 AC-1, AC-2): a refused leg edit (strike step, typed price). The whole edit is refused and nothing
# changes; each text names the leg. Adapted from branch build/W-126-a1-leg-rows (REQ-076 texts only). New: awaiting the
# owner's read.
_LEG_EDIT_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("leg_edit_strike_not_listed", _UI, 9, "{leg} is not listed in the instrument list.",
          "The edit was refused and no leg changed.", "This edit.", "Pick a listed strike, or change a different leg.",
          {"leg": LegRef}),
    _gate("leg_edit_no_further_strike", _UI, 10, "{leg} has no further listed strike in that direction.",
          "The edit was refused and no leg changed.", "This edit.", "Step the other way, or pick a strike.",
          {"leg": LegRef}),
    _gate("leg_edit_futures_no_stepper", _UI, 11, "{leg} is a futures leg and has no strike to step.",
          "The edit was refused and no leg changed.", "This edit.", "Change the lots instead.", {"leg": LegRef}),
    _gate("leg_edit_unknown_contract", _UI, 12, "Leg {number} is not a contract in the instrument list.",
          "The edit was refused and no leg changed.", "This edit.", "Pick the leg again from the picker.",
          {"number": Count}),
    _gate("leg_edit_price_not_tick", _UI, 13, "{leg}: the price must be a positive multiple of {tick}.",
          "The typed price was refused and the previous price stays.", "This price.",
          "Type a price that is a multiple of the tick size.", {"leg": LegRef, "tick": Money}),
    # W-158 (REQ-078 AC-3..AC-6, AC-10; ADR-186): Shift / Width / Hedge. Each refusal changes nothing.
    _gate("leg_edit_landing_not_listed", _UI, 14,
          "No {strikes} {kind} is listed for {expiry}, so leg {number} cannot move there.",
          "The move was refused and no leg changed.", "This move.",
          "Use the stepper or the leg picker to choose a listed strike.",
          {"strikes": Strikes, "kind": Instrument, "expiry": Date, "number": Count}),
    _gate("leg_edit_landing_not_tradable", _UI, 15, "{leg} cannot be traded from Zerodha's current data.",
          "The move was refused and no leg changed.", "This move.",
          "Use the stepper or the leg picker to choose another strike.", {"leg": LegRef}),
    _gate("leg_edit_shift_needs_option_leg", _UI, 16, "Shift needs at least two legs, at least one of them an option.",
          "The move was refused and no leg changed.", "This move.", "Add an option leg first.", {}),
    _gate("leg_edit_width_not_applicable", _UI, 17,
          "Width applies to {shapes}.",
          "The move was refused and no leg changed.", "This move.",
          "Use Shift, or change the strikes yourself.", {"shapes": ShapeFamilies}),
    _gate("leg_edit_hedge_not_applicable", _UI, 18,
          "Hedge applies to {shapes}.",
          "The move was refused and no leg changed.", "This move.",
          "Use Shift, or change the strikes yourself.", {"shapes": ShapeFamilies}),
    _gate("leg_edit_width_below_zero", _UI, 19, "The width cannot go below 0.",
          "The move was refused and no leg changed.", "This move.", "Use Width + to widen, or Shift to move.", {}),
    _gate("leg_edit_hedge_below_minimum", _UI, 20, "{leg} cannot come closer than one strike step to its short leg.",
          "The move was refused and no leg changed.", "This move.", "Use Hedge + to move the hedge out.",
          {"leg": LegRef}),
    _gate("leg_edit_list_not_loaded_today", _UI, 21,
          "Today's instrument list is not loaded, so Shift, Width and Hedge are off.",
          "The move was refused and no leg changed.", "Shift, Width and Hedge.",
          "Wait for today's list to load, or change the strikes with the stepper.", {}),
    _gate("leg_edit_width_needs_two_legs", _UI, 22, "Width needs at least two legs.",
          "The move was refused and no leg changed.", "This move.", "Add the other legs first.", {}),
    _gate("leg_edit_hedge_needs_two_legs", _UI, 23, "Hedge needs at least two legs.",
          "The move was refused and no leg changed.", "This move.", "Add the other legs first.", {}),
    _gate("leg_edit_hedge_no_hedge_legs", _UI, 24, "This strategy has no Hedge legs, so Hedge has nothing to move.",
          "The move was refused and no leg changed.", "This move.",
          "Use Shift, or change the strikes yourself.", {}),
    # G-065 (REQ-148 AC-3): Width and Hedge move legs of one expiry's shape; Shift stays available
    _gate("leg_edit_width_hedge_one_expiry", _UI, 25, "Width and Hedge need one expiry.",
          "The move was refused and no leg changed.", "This move.",
          "Use Shift, or put every leg on one expiry.", {}),
    # D-48 (REQ-078 AC-11, AC-12): change the expiry of legs in the builder; a refusal changes nothing. Pending read.
    # (a leg already on a passed expiry is refused by the request check, leg_edit_strike_not_listed, before any edit)
    _gate("leg_edit_expiry_not_listed", _UI, 570,
          "No {strikes} {kind} is listed for {expiry}, so leg {number} cannot move there.",
          "The change was refused and no leg changed.", "This expiry change.",
          "Pick another expiry, or remove the leg and add it again at a listed strike.",
          {"strikes": Strikes, "kind": Instrument, "expiry": Date, "number": Count}),
    _gate("leg_edit_expiry_futures", _UI, 571, "Expiry change applies to option legs.",
          "The change was refused and no leg changed.", "This expiry change.",
          "Remove the futures leg and add it again on the expiry you want.", {}),
    # GC-SET lots (REQ-167 AC-5): a leg above the limits.max_lots setting in force. Pending owner read.
    _gate("leg_lots_above_limit", _UI, 175,
          "A leg can hold at most {max_lots} lots; this leg has {lots}.",
          "The strategy was not checked and nothing changed.", "This strategy, until the leg is within the limit.",
          "Reduce the lots on this leg to {max_lots} or fewer.", {"lots": Count, "max_lots": Count}),
    # Item 15 (T2-10, ADR-081 / ADR-092): a paper leg at or above the stored exchange freeze limit. Pending owner read.
    _gate("paper_leg_over_order_limit", _UI, 573,
          "{contract} asks for {lots} lots; the most one order can hold is {max_lots} lots.",
          "Nothing was added to paper.", "This basket, until the leg is within the limit.",
          "Reduce {contract} to {max_lots} lots or fewer.",
          {"contract": ContractName, "lots": Count, "max_lots": Count}),
    # Lane K (ADR-330 (50), (52); owner 27 Nov): the leg's TOTAL after the order, not the single order. Pending read.
    _gate("paper_leg_total_over_limit", _UI, 575,
          "{contract} would hold {total} lots after this order; a leg can hold at most {max_lots} lots "
          "({held} held, {added} added).",
          "Nothing was added to paper.", "This basket, until the leg is within the limit.",
          "Reduce {contract} to {room} more lots or fewer.",
          {"contract": ContractName, "total": Count, "max_lots": Count, "held": Count, "added": Count,
           "room": Count}),
    # Lane K (decision 51, ADR-092; coordinator ruling 27 Nov): an exit above the freeze quantity tells what to do.
    # Pending owner read.
    _gate("paper_exit_over_order_limit", _UI, 576,
          "An exit of {lots} lots on {contract} is above the most one order can carry ({max_lots} lots).",
          "Nothing was exited.", "This exit, until it is within the limit.",
          "Exit {max_lots} lots or fewer now, then exit the rest in further orders.",
          {"contract": ContractName, "lots": Count, "max_lots": Count}),
    # Lane K item 4 (PC check T3-13, 27 Nov): an entry price of 0 or below, named by leg. Pending owner read.
    _gate("paper_entry_price_not_above_zero", _UI, 577,
          "The entry price for {contract} must be above 0.",
          "Nothing was added to paper.", "This basket, until the price is above 0.",
          "Type a price above 0 for {contract}, then add it to paper again.", {"contract": ContractName}),
    # ADR-362 (proposed), pending owner read
    _gate("expired_leg_zero_whole_quantity", _UI, 718,
          "An expired leg is recorded at 0.00 for its whole open quantity.",
          "Nothing was stored.", "Recording {contract} at 0.00.",
          "Enter the whole open quantity of {contract}, then record it again.", {"contract": ContractName}),
    _gate("paper_leg_limit_below_one_lot", _UI, 574,
          "The exchange limit for {contract} is smaller than one lot ({limit} units, lot {lot}), "
          "so it cannot be ordered.",
          "Nothing was added to paper.", "This basket, until the contract is removed.",
          "Remove {contract} from the basket.", {"contract": ContractName, "limit": Count, "lot": Count}),
)

# W-196 (REQ-155 AC-1, AC-8; ADR-214): the adjustment approach builder. A refusal leaves that one approach out and every
# other approach still shows; the low-OI unknown text is a warning on the leg, never a refusal. Decision support only.
_ADJ_REFUSED = "This approach was not built; the other approaches still show."
_ADJ_BLOCKED = "This approach."
_ADJ_PICK_OTHER = "Compare the other approaches, or change the legs in the Builder."
_ADJUSTMENT_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("adjust_no_price", _UI, 105, "{leg} has no price, and this approach trades it.",
          _ADJ_REFUSED, _ADJ_BLOCKED, "Wait for a price for this contract, or compare the other approaches.",
          {"leg": LegRef}),
    _gate("adjust_low_oi_blocked", _UI, 106, "Zerodha blocks fresh orders in {leg} because its open interest is low.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef}),
    _gate("adjust_low_oi_unknown", _UI, 107,
          "Zerodha may refuse fresh orders in {leg} if its open interest is too low; this app could not check that.",
          "The approach is still shown.", "Nothing yet; Zerodha decides when the order is placed.",
          "Check the open interest of this contract before you place the order.", {"leg": LegRef}),
    _gate("adjust_no_strike_at_delta", _UI, 108, "No strike in the chain brings {leg} to the target delta.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef}),
    _gate("adjust_roll_entry_spot_unknown", _UI, 191,
          "{leg} cannot be rolled at its entry distance from spot: this strategy's spot at entry is not stored.",
          _ADJ_REFUSED, _ADJ_BLOCKED, "Choose Target delta as the roll basis for this strategy, or compare the "
          "other approaches.", {"leg": LegRef}),
    _gate("adjust_roll_basis_unreadable", _UI, 192,
          "{leg} cannot be rolled: the roll basis setting for this strategy could not be read.",
          _ADJ_REFUSED, _ADJ_BLOCKED, "Open your adjustment settings and save the roll basis again, or compare the "
          "other approaches.", {"leg": LegRef}),
    # ADR-331 (1), (2): every roll is measured from the market, never from the old strike
    _gate("adjust_roll_setting_not_beyond", _UI, 201,
          "{leg} is not rolled: your roll setting puts it at {strikes}, which is not farther from the market than "
          "where it is now.", _ADJ_REFUSED, _ADJ_BLOCKED,
          "Change your roll setting, or compare the other approaches.",
          {"leg": LegRef, "strikes": Strikes}),
    _gate("adjust_roll_setting_not_inside", _UI, 202,
          "{leg} is not rolled in: your roll setting puts it at {strikes}, which is not nearer the market than where "
          "it is now.", _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef, "strikes": Strikes}),
    _gate("adjust_no_strike_that_far", _UI, 203,
          "No listed strike is far enough from the market to roll {leg} to your setting.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef}),
    _gate("adjust_roll_cleared_alert", _UI, 204,
          "{leg} goes to {strikes}: a nearer strike would set off your alert for spot within {alert}% of a sold "
          "strike, so the first strike outside your alerts is used.", "The roll is built at this strike.",
          "Nothing is blocked.", "Change your alert or your roll setting if you want another strike.",
          {"leg": LegRef, "strikes": Strikes, "alert": PlainNumber}),
    _gate("adjust_roll_cleared_points_alert", _UI, 208,
          "{leg} goes to {strikes}: a nearer strike would set off your alert for spot within {alert} points of a sold "
          "strike, so the first strike outside your alerts is used.", "The roll is built at this strike.",
          "Nothing is blocked.", "Change your alert or your roll setting if you want another strike.",
          {"leg": LegRef, "strikes": Strikes, "alert": PlainNumber}),
    _gate("adjust_roll_cleared_delta_alert", _UI, 209,
          "{leg} goes to {strikes}: a nearer strike would set off your delta alert at {alert}, so the first strike "
          "outside your alerts is used.", "The roll is built at this strike.", "Nothing is blocked.",
          "Change your alert or your roll setting if you want another strike.",
          {"leg": LegRef, "strikes": Strikes, "alert": PlainNumber}),
    # ADR-331 (3): the same check when alerts are saved (a playbook or one trade's rules)
    _gate("playbook_alert_over_roll_distance", _UI, 205,
          "Counting any expiry-day tightening, this alert fires within {alert}% of a sold strike, so your roll "
          "distance of {value}% would set it off again at once.", "Nothing was saved.", "This save.",
          "Change the alert or the expiry-day tightening, or first widen your roll distance.",
          {"alert": PlainNumber, "value": PlainNumber}),
    _gate("playbook_alert_under_roll_delta", _UI, 206,
          "Counting any expiry-day tightening, this delta alert fires at {alert}, so your roll target delta of {value} would set it off again at once.",
          "Nothing was saved.", "This save.", "Change the alert or the expiry-day tightening, or first lower your target delta.",
          {"alert": PlainNumber, "value": PlainNumber}),
    _gate("playbook_points_alert_over_roll", _UI, 207,
          "Counting any expiry-day tightening, this alert fires within {points} points of a sold strike, {alert}% of NIFTY's last close, so your roll "
          "distance of {value}% would set it off again at once.", "Nothing was saved.", "This save.",
          "Change the alert or the expiry-day tightening, or first widen your roll distance.",
          {"points": PlainNumber, "alert": PlainNumber, "value": PlainNumber}),
    _gate("adjust_roll_would_cross", _UI, 109,
          "Moving {leg} to {strikes} would cross the other short leg at {other}.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef, "strikes": Strikes, "other": Strikes}),
    _gate("adjust_reduce_needs_two_lots", _UI, 110,
          "{leg} or its wing holds only one lot, so it cannot be halved into whole lots.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef}),
    _gate("adjust_reduce_below_one_lot", _UI, 195,  # GC-ICGUIDE g12 (audit C11): never a 0-lot trade
          "Dividing {leg} or its wing by {divisor} leaves less than one whole lot to close.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef, "divisor": Count}),
    _gate("adjust_recentre_days_left", _UI, 111,
          "This approach needs at least {need} days left; days left now: {days}.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"need": Count, "days": Count}),
    _gate("adjust_needs_two_spreads", _UI, 112,
          "This approach needs one call spread and one put spread with a short leg each, on one expiry.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    # ADR-361: closing just the expiring side of a condor with two expiries
    _gate("adjust_close_side_pair_unknown", _UI, 215,
          "A sold leg and the bought leg covering it do not share one expiry, so the pair to close cannot be told "
          "without guessing.", _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    _gate("adjust_close_side_far_is_nearer", _UI, 216,
          "The side expiring today is not the side in danger: the sold leg that expires later is nearer the index, or "
          "the index has already passed it.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    _gate("adjust_sides_equally_near", _UI, 217,
          "Both sides are equally near the index, so no side is picked for you.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    _gate("adjust_no_strike_both_types", _UI, 113, "No strike is listed for both a call and a put on {expiry}.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"expiry": Date}),
)

# GC-ADJ2 step 1B (REQ-159 AC-2, REQ-160 AC-3, F-71): why a playbook trigger was not checked, why no suggestion is
# made, and the already-true state. Wording reuses the scenario library's reason sentences. Decision support only.
_TRIG_NOT = "This rule is not checked now; it never counts as passed."
_TRIG_BLOCKED = "This rule."
_TRIG_NEXT = "Nothing to do; it is checked again at the next check."
_TRIG_NEXT_OFF = "Switch it on in the playbook to have it checked."
_TRIG_NEXT_NOT_FOR_THIS = "Nothing to do; this rule is not checked for this strategy."
_TRIG_WITHHELD = "No rule of this playbook is checked until the data is back."


def _trig(name: str, number: int, what: str, slots: Mapping[str, type[SlotType]] | None = None,
          next_: str = _TRIG_NEXT) -> MessageTemplate:
    return _gate(f"adjust_trigger_{name}", _UI, number, what, _TRIG_NOT, _TRIG_BLOCKED, next_, slots)


_TRIGGER_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("adjust_trigger_no_stage_value", _UI, 114, "No value is set for this rule in the {stage} stage.",
          "This rule is not checked in this stage.", _TRIG_BLOCKED,
          "To check it in this stage, enter a value in the playbook.", {"stage": PlaybookName}),
    _trig("no_stage", 115, "No stage covers {days} days left.", {"days": Int},
          "Add a stage that covers this point of the trade in the playbook."),
    _trig("no_expiry_values", 116, "This trigger has no values for this expiry type.", None,
          "Enter a value for expiry day in the playbook."),
    _trig("no_short_leg", 117, "No short leg."),
    _trig("stop_not_supplied", 511, "The stop lines in force were not supplied to this check, so the stop is not "
          "checked."),
    _trig("stop_no_credit", 512, "No net credit has been collected so far (zero or a net debit), so the 2x-credit "
          "stop is not checked. The max-loss stop is still checked."),
    _trig("stop_credit_unknown", 513, "The net credit collected so far could not be read, so the 2x-credit stop is "
          "not checked. The max-loss stop is still checked."),
    _trig("stop_value_unreadable", 514, "The stop value saved in the playbook cannot be read, so this stop is not "
          "checked."),
    _trig("missing_spot", 118, "Spot not available."),
    _trig("missing_short_delta", 119, "Delta of a short leg not available."),
    _trig("missing_short_price", 120, "Price of a short leg not available."),
    _trig("inconsistent_prices", 515, "The leg prices do not fit together: the loss they give is larger than the most "
          "this trade can lose, so this stop is not checked."),
    _trig("missing_pnl", 121, "P&L not available (a leg unpriced)."),
    # ADR-362 (proposed), pending owner read
    _trig("waiting_settlement", 717, "Paused: a leg has expired and its settlement price is not available, so this "
          "trade's P&L is not known."),
    _trig("missing_expiry_pnl", 122, "Expiry P&L at spot not available (multi-expiry: no exact breakeven)."),
    _trig("missing_max_loss", 123, "Max loss not available."),
    _trig("missing_max_profit", 124, "Max profit not available."),
    _trig("max_loss_not_finite", 125, "Max loss not finite (unlimited or multi-expiry)."),
    _trig("max_profit_not_finite", 126, "Max profit not finite (unlimited or multi-expiry)."),
    # ADR-350 (proposed): zero is not "unlimited", and it has its own reason
    _trig("max_loss_zero", 713, "Max loss is zero, so % of max loss cannot be computed."),
    _trig("max_profit_zero", 714, "Max profit is zero, so % of max profit cannot be computed."),
    _trig("max_loss_negative", 715, "Max loss is below zero, so % of max loss cannot be computed."),
    _trig("max_profit_negative", 716, "Max profit is below zero, so % of max profit cannot be computed."),
    _trig("missing_margin", 127, "Margin not available."),
    _trig("margin_not_positive", 128, "Margin not positive."),
    _trig("missing_premium_left", 129, "Premium left not available (a leg unpriced)."),
    _trig("net_long_premium", 130, "No premium to earn (net long premium)."),
    _trig("missing_adjustment_cost", 131, "Adjustment cost not available."),
    _trig("cost_not_positive", 132, "Adjustment cost not positive."),
    _trig("missing_atm_iv", 133, "ATM IV not available."),
    _trig("missing_entry_atm_iv", 134, "Entry ATM IV not available."),
    _trig("missing_prev_close", 135, "Previous close not available."),
    _trig("prev_close_not_positive", 136, "Previous close not positive."),
    _trig("missing_day_open", 137, "Day open not available."),
    _trig("gap_after_open", 138, "The gap at the open is checked only until {until}.", {"until": ClockTime}),
    _trig("missing_clock", 139, "Clock time not available."),
    _trig("missing_days_left", 140, "Days left not available."),
    _trig("missing_adjustments_used", 141, "Adjustments used not available."),
    _trig("missing_max_adjustments", 142, "Maximum adjustments not stated in the playbook.", None,
          "Set a maximum number of adjustments in the playbook to have this rule checked."),
    _trig("t14_pending", 143, "The loss-from-a-1%-move rule is not checked yet in this version."),
    _trig("switched_off", 144, "This trigger is switched off in this playbook.", None, _TRIG_NEXT_OFF),
    _trig("greyed", 145, "This trigger does not apply to this strategy type.", None, _TRIG_NEXT_NOT_FOR_THIS),
    # 28 Nov 2026, pending owner read: the percent stop on a trade whose expiry kind is not known
    _trig("expiry_kind_unknown", 712, "Not checked: this trade's expiry type (weekly or monthly) is not known, so the "
          "percent stop has no value."),
    _trig("data_unavailable", 146, "The data this trigger needs is not available."),
    _trig("unknown", 147, "Unknown trigger: it is not checked.", None, _TRIG_NEXT_NOT_FOR_THIS),
    _trig("not_evaluated", 148, "This trigger is not checked in this version.", None, _TRIG_NEXT_NOT_FOR_THIS),
    _gate("adjust_trigger_withheld_stale", _UI, 149,
          "No adjustment opportunity checked: prices stale or missing.", _TRIG_WITHHELD,
          "Every rule of this playbook.", "Wait for fresh prices.", {}),
    _gate("adjust_trigger_withheld_no_calendar", _UI, 197,
          "No adjustment opportunity checked: the market calendar has no dates for the day being checked.",
          _TRIG_WITHHELD, "Every rule of this playbook.",
          "Wait until the market calendar for that year is loaded.", {}),
    _gate("adjust_trigger_withheld_fresh_unknown", _UI, 150,
          "No adjustment opportunity checked: price freshness not available.",
          _TRIG_WITHHELD, "Every rule of this playbook.", "Wait for fresh prices.", {}),
    _gate("adjust_trigger_withheld_no_spot", _UI, 151,
          "No adjustment opportunity checked: spot not available.", _TRIG_WITHHELD,
          "Every rule of this playbook.", "Wait for the spot price to come back.", {}),
    # ADR-221: T-19 uses the cheapest approach the playbook offers; when none can be used it is not checked
    _trig("no_approach_offered", 173, "This playbook lists no adjustment we can price, so the premium left "
                                      "cannot be compared with an adjustment's cost."),
    _trig("no_approach_priced", 174, "No adjustment this playbook lists can be priced now. The cause may be a "
                                     "contract without a bid or an ask, charges not available, or no total cost "
                                     "for the whole trade."),
    # GC-IC1 1a: a switched-on expiry close day rule without a valid time, distance % or Rs limit is never checked
    _trig("day_rule_incomplete", 504, "This day rule is missing its time or its distance from spot, or has a value "
          "that is not a number.", None, "Fix this day rule in the playbook to have it checked."),
    # GC-IC1 1b: a carry check (before a weekend or a holiday) when the NSE holiday list has no year it needs
    _trig("holiday_list_unknown", 505, "The market holiday list is not known for these days, so it cannot be "
          "told whether tonight is before a weekend or a holiday.", None,
          "This rule is checked again once the holiday list for that year is added."),
    # GC-IC1 1b: the carry check's 2% gap figures need the spot and every option leg's implied volatility
    _trig("carry_gap_unknown", 506, "The profit or loss if the market opens higher or lower cannot be estimated: "
          "the spot or a leg's implied volatility is not available."),
    # GC-IC1 6a (ADR-240 (3)): S-02 needs every open leg's delta; S-12 needs the day the strategy was entered
    _trig("missing_leg_delta", 507, "A leg's delta is not available, so the position's net delta per lot cannot be "
          "worked out."),
    _trig("situation_setting_unavailable", 510, "A setting this situation needs could not be read, so the situation "
          "is not checked."),
    _trig("missing_entry_day", 508, "The day this strategy was entered is not known, so the big win on the first "
          "day cannot be checked."),
    # GC-IC1 step 10 fix (REQ-159 AC-4): a switched-on day rule whose kind and action the worker does not act on yet
    _trig("day_rule_not_checked", 509, "This day rule is saved and shown, but it is not checked yet: only the expiry "
          "day exit and tighten rules and the before-a-weekend and before-a-holiday carry checks are.", None,
          "Nothing to do; it has no effect on any check until it is supported."),
    # ic-e2e-paper B2 (design decision 8): T-14 reprices the position at spot +/- 1% with the engine; it needs the
    # spot and every option leg's implied volatility, and a margin that is a number
    _trig("gamma_unknown", 540, "The profit or loss from a 1% move in the market cannot be estimated: the spot or a "
          "leg's implied volatility is not available."),
    _trig("margin_unreadable", 541, "The margin blocked could not be read as a number."),
    # GC-ICTRACK (ADR-280): the 12 new iron condor triggers' inputs
    _trig("missing_open_legs", 542, "The open legs are not available."),
    _trig("missing_lot_size", 543, "Lot size not available."),
    _trig("missing_leg_price", 544, "Price of a leg not available."),
    _trig("side_value_not_positive", 545, "The call side or the put side is worth nothing or less, so the two sides "
          "cannot be compared."),
    _trig("missing_leg_entry", 546, "Entry price of a leg not available."),
    _trig("no_credit", 547, "No credit was received for the open legs (a debit or nothing), so the loss cannot be "
          "compared with it."),
    _trig("entry_not_positive", 548, "A short leg's entry price is zero or less, so its price change cannot "
          "be compared."),
    _trig("missing_vix", 549, "India VIX not available."),
    _trig("missing_vix_prev_close", 550, "India VIX previous close not available."),
    _trig("vix_prev_close_not_positive", 551, "India VIX's previous close is zero or less, so today's change cannot "
          "be worked out."),
    _trig("missing_underlying", 552, "The index of this strategy is not known."),
    _trig("sensex_no_vix", 553, "There is no volatility index for SENSEX, so the volatility percentile cannot be "
          "worked out.", None, _TRIG_NEXT_NOT_FOR_THIS),
    _trig("missing_vix_percentile", 554, "India VIX percentile not available (needs the last 250 days)."),
    _trig("vix_percentile_unusable", 555, "India VIX percentile is not between 0 and 100."),
    _trig("missing_entry_spot", 556, "Spot at entry not available."),
    _trig("missing_expiry", 557, "Expiry date not available."),
    _trig("expected_move_unusable", 558, "The expected move since entry cannot be worked out from the entry IV, "
          "spot and days to expiry."),
    _trig("missing_leg_greeks", 559, "A leg's Greeks are not available."),
    _trig("no_premium_left", 560, "No premium left to earn."),
    _trig("missing_available_margin", 561, "Zerodha did not state the available margin."),
    _trig("margin_room_not_positive", 562, "The margin blocked plus the available margin is zero or less, so the "
          "share in use cannot be worked out."),
    _trig("no_level_watch", 563, "No level is set to watch.", None, "Set a level to watch on this strategy."),
    # ADR-310: a clock-time rule acts on expiry day only; before it, it waits and raises no alert (pending owner read)
    _gate("adjust_trigger_waits_expiry_day", _UI, 566, "Waiting: this rule acts on expiry day only ({day}).",
          "It raises no alert before then.", _TRIG_BLOCKED, "Nothing to do; it is checked again at the next check.",
          {"day": Date}),
    # ADR-362 (6) (proposed), pending owner read: why a time exit cannot run today
    _trig("time_exit_day_passed", 719, "Its day, {day}, has passed, so it will not run.", {"day": Date}),
    _trig("time_exit_waits_day", 720, "It runs on {day}, not today.", {"day": Date}),
    _trig("time_exit_no_rule", 721, "No rule of this trade's plan reads it, so it will not run."),
    _trig("time_exit_after_close", 722, "Its time, {time}, is not before the market closes at {close}, so it will not "
          "run.", {"time": ClockTime, "close": ClockTime}),
    _trig("missing_today", 567, "Today's date not available."),
    _trig("missing_adx", 564, "Trend strength (ADX) not available."),
    _trig("adx_unusable", 565, "Trend strength (ADX) is not between 0 and 100."),
    _gate("adjust_trigger_already_true", _UI, 152, "Already true when tracking started.",
          "It is shown, not flagged, until a check finds it false.", "Nothing.",
          "Watch it: it flags if it clears and then comes back.", {}),
    # ADR-258 / ADR-283: true at the fill of adjustment basket N (pending owner read)
    _gate("adjust_trigger_already_true_after", _UI, 196, "Already true after adjustment {n}.",
          "It is shown, not flagged, until a check finds it false.", "Nothing.",
          "Watch it: it flags if it clears and then comes back.", {"n": Count}),
)

# GC-ADJ2 step 1A (REQ-158 AC-3, AC-6): the playbook store's refusals. Nothing is written on any of them.
_PB_NOT_SAVED = "Nothing was saved; your playbooks are as they were."
_PB_BLOCKED = "Saving this playbook."
_PLAYBOOK_TEMPLATES: tuple[MessageTemplate, ...] = (
    _gate("playbook_name_taken", _UI, 153, "A playbook named {name} already exists for {type}.",
          _PB_NOT_SAVED, _PB_BLOCKED, "Type another name for this playbook.",
          {"name": PlaybookName, "type": PlaybookTypeName}),
    _gate("system_playbook_save_in_place", _UI, 154, "A system playbook can only be saved as a new playbook.",
          _PB_NOT_SAVED, _PB_BLOCKED, "Save it as a new playbook with its own name."),
    _gate("playbook_version_conflict", _UI, 155, "This playbook was changed since you opened it.",
          _PB_NOT_SAVED, _PB_BLOCKED, "Open the playbook again, then make your change."),
    _gate("playbook_not_found", _UI, 156, "This playbook was not found.",
          "Nothing was changed.", "Opening or changing this playbook.", "Pick a playbook from your list."),
    _gate("playbook_body_invalid", _UI, 157, "The playbook value {field} is not valid.",
          _PB_NOT_SAVED, _PB_BLOCKED, "Correct that value, then save again.", {"field": PlaybookField}),
    # 27 Nov 10:28 (pending owner read): a plan-sheet box is named as the sheet prints it, never by its code word. The
    # words are PLAN_SHEET_LABEL_TEXT's (a test holds them equal); the route picks the template by the box.
    *(_gate(f"plan_sheet_invalid_{key}", _UI, number, f"{label} is not valid.", _PB_NOT_SAVED, "Saving this plan.",
            "Correct that value, then save again.")
      for key, number, label in (("target", 702, "Target"), ("stop", 703, "Stop"),
                                 ("target_rupees", 704, "Target (Rs)"),
                                 ("stop_rupees", 705, "Stop (Rs)"), ("max_adjustments", 706, "Max adjustments"),
                                 ("time_exit", 707, "Time exit"), ("time_exit_on", 708, "Time exit date"))),
    # both of a level's boxes filled in, agreeing or not (TR-074, ADR-330 (5) "either ... or"; wording pending owner
    # read)
    *(_gate(f"plan_sheet_levels_differ_{key}", _UI, number, f"{label} and {label} (Rs) are both filled in.",
            "The plan was not saved; the plan you had is unchanged.", "Saving this plan.",
            "Keep one of the two boxes, clear the other, then save again.")
      for key, number, label in (("target", 710, "Target"), ("stop", 711, "Stop"))),
    _gate("plan_sheet_invalid_time_exit_on_past", _UI, 709, "Time exit date is in the past.", _PB_NOT_SAVED,
          "Saving this plan.", "Pick today or a later trading day, then save again."),
    # GC-ADJ2 step 2 (REQ-159 AC-1): the stages of one expiry kind leave a gap or overlap; the days and stage names
    _gate("playbook_stage_overlap", _UI, 158, "Days {from_day} to {to_day} are in both {first} and {second} "
          "({expiry} expiries).", _PB_NOT_SAVED, _PB_BLOCKED, "Change the days so each day is in one stage only.",
          {"from_day": Count, "to_day": Count, "first": PlaybookName, "second": PlaybookName,
           "expiry": PlaybookField}),
    _gate("playbook_stage_gap", _UI, 159, "Days {from_day} to {to_day} are in no stage ({expiry} expiries).",
          _PB_NOT_SAVED, _PB_BLOCKED, "Add a stage for those days, or stretch a stage over them.",
          {"from_day": Count, "to_day": Count, "expiry": PlaybookField}),
    # GC-ADJ2 step 4 (REQ-161 AC-4): a shape that maps to no playbook gets the generic triggers and approaches only
    _gate("adjust_plan_no_playbook", _UI, 160, "No playbook matches this strategy's shape, so only the generic "
          "triggers and approaches apply.", "No plan was saved for this strategy.", "Saving a plan.",
          "Close this sheet; the generic triggers and approaches stay on."),
    # GC-ADJ2 step 5 (REQ-112 AC-2/AC-4): a suggestion's outcome is written once; nothing is written on a refusal
    _gate("suggestion_not_found", _UI, 170, "This adjustment opportunity was not found.",
          "Nothing was changed.", "Recording what you did with it.", "Open Adjustment opportunities again."),
    # ADR-330 (3): an answer that is empty or not one of the alert's own answers is refused; nothing is written
    _gate("alert_answer_refused", _UI, 701, "That answer is not one this alert can take.",
          "Nothing was changed; the alert stays in the Active list.", "Recording that answer.",
          "Choose one of the answers shown with the alert."),
    _gate("suggestion_not_open", _UI, 171, "This adjustment opportunity already has its outcome.",
          "Nothing was changed; its outcome stays as it was.", "Recording another outcome for it.",
          "Open Adjustment opportunities to see its outcome."),
    # GC-ADJ2 step 3 (REQ-160 AC-3): a strategy of the tested type whose prices did not arrive within the read limit
    _gate("adjust_test_read_timed_out", _UI, 172, "Prices for this strategy did not arrive in time.",
          _TRIG_NOT, _TRIG_BLOCKED, "Test again in a moment."),
    # GC-MU A1 (ADR-230 (1), REQ-159 AC-6): a roll whose debit is above the playbook's limit, or whose limit
    # cannot be read
    _gate("adjust_roll_debit_over_limit", _UI, 176,
          "This roll costs {debit} net, which is more than the {limit} your playbook allows for one roll.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"debit": Money, "limit": Money}),
    _gate("adjust_roll_limit_unreadable", _UI, 177,
          "The roll limit saved in your playbook could not be read, so this roll costing {debit} net was not built.",
          _ADJ_REFUSED, _ADJ_BLOCKED, "Fix the roll limit in the playbook, or compare the other approaches.",
          {"debit": Money}),
    # ADR-238 (GC-IC1 step 2): the exit and reduce approaches' refusals (REQ-155 AC-8)
    _gate("adjust_partial_not_whole_lots", _UI, 179,
          "{leg} holds {lots} lots, and {percent}% of them is not a whole number of lots.",
          _ADJ_REFUSED, _ADJ_BLOCKED, "Change the partial close percent in your preferences, or compare the other "
          "approaches.", {"leg": LegRef, "lots": Count, "percent": Count}),
    _gate("adjust_untested_not_decayed", _UI, 180,
          "{leg} has fallen from {entry} to {now}; this approach waits until it has fallen by {percent}% or more.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef, "entry": Money, "now": Money,
                                                        "percent": Count}),
    _gate("adjust_untested_no_entry", _UI, 181,
          "{leg} has no entry price above zero, so how far its price has fallen cannot be worked out.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef}),
    _gate("adjust_buyback_no_limit", _UI, 182,
          "Your playbook sets no buy-back price for short legs at this stage, so this approach is not built.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    _gate("adjust_buyback_none_at_limit", _UI, 183,
          "No short leg is priced within the buy-back limit of {limit} your playbook sets for this stage.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"limit": Money}),
    _gate("adjust_time_exit_not_set", _UI, 184,
          "This approach is not built because your playbook sets no exit time.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    _gate("adjust_time_exit_not_yet", _UI, 185,
          "This approach opens on the expiry day, from {time}; it is not offered before then.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"time": ClockTime}),
    # ADR-239 (GC-IC1 step 3): the roll approaches A-02 and A-04
    _gate("adjust_roll_short_past_wing", _UI, 186,
          "Moving {leg} to {strikes} would put it at or beyond its wing at {wing}, so the wing would no longer "
          "protect it.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"leg": LegRef, "strikes": Strikes, "wing": Strikes}),
    _gate("adjust_roll_out_no_next_expiry", _UI, 187,
          "No expiry after {expiry} is listed in the chain read, so this approach is not built.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"expiry": Date}),
    _gate("adjust_roll_out_no_prices", _UI, 188,
          "The {expiry} expiry has no prices in the chain read, so this approach is not built.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"expiry": Date}),
    # ADR-238 (6): take profit only when the whole trade is in profit
    _gate("adjust_take_profit_not_in_profit", _UI, 189,
          "This approach is not built because the whole trade would not be in profit with every open leg closed at "
          "its planned price.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    _gate("adjust_take_profit_booked_unknown", _UI, 190,
          "The profit or loss booked so far is not known, so whether the whole trade is in profit cannot be worked "
          "out and this approach is not built.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    # ADR-326 (1) (D-25): take profit is also refused when the whole trade is a loss AFTER charges
    _gate("adjust_take_profit_not_in_profit_after_charges", _UI, 198,
          "Not in profit after charges: {after}", _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {"after": PnLMoney}),
    _gate("adjust_take_profit_two_expiries", _UI, 200,
          "The result after charges cannot be worked out for a trade that would be left with two expiries, so whether "
          "it is in profit after charges is not known and this approach is not built.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
    _gate("adjust_take_profit_charges_unknown", _UI, 199,
          "The charges of closing the whole trade cannot be worked out, so whether it is in profit after charges is "
          "not known and this approach is not built.",
          _ADJ_REFUSED, _ADJ_BLOCKED, _ADJ_PICK_OTHER, {}),
)

_TEMPLATES = (_TEMPLATES + _TRIGGER_TEMPLATES + _GATE_TEMPLATES
              + _SEND_TEMPLATES + _RECONCILIATION_TEMPLATES + _PART4_TEMPLATES
              + _BOUNDARY_TEMPLATES + _BROKER_LOGIN_TEMPLATES + _STRATEGY_DRAFT_TEMPLATES + _FREEZE_TEMPLATES
              + _MARGIN_GATE_TEMPLATES + _ORDER_PATH_TEMPLATES + _READY_MADE_TEMPLATES + _LEG_EDIT_TEMPLATES
              + _ADJUSTMENT_TEMPLATES + _PLAYBOOK_TEMPLATES)


#: Read-only public view of the catalogue (for the CI scan and for callers listing templates).
#: `render()` never reads it: it works from its own snapshot taken below, so neither adding a key
#: (refused: a mappingproxy has no __setitem__) nor forcing new text into a template object (with
#: `object.__setattr__`) changes what a user is shown.
CATALOGUE: Mapping[str, MessageTemplate] = MappingProxyType({t.id: t for t in _TEMPLATES})


def _make_render(token: object) -> Callable[..., UserFacingError]:
    """Snapshot the catalogue into immutable tuples and return `render`, which holds that snapshot,
    the token and the checks in its closure (none of them is a module attribute a caller can swap)."""
    snapshot: dict[str, tuple[ErrorClass, str, tuple[str, ...], tuple[tuple[str, type[SlotType]], ...], str | None]]
    snapshot = {
        t.id: (
            t.error_class,
            t.code,
            tuple(str(getattr(t, name)) for name in _PART_NAMES),
            tuple(t.slots.items()),
            t.external_text_slot,
        )
        for t in _TEMPLATES
    }
    build = _build

    def render(template_id: str, **slots: object) -> UserFacingError:
        """The only way to build a `UserFacingError`: fill `template_id`'s typed slots.

        Fails closed on: an unknown template id; a missing or extra slot; a slot value of the wrong
        type or outside its closed set/range; and (in the builder, round 6) FINISHED text that is
        blank, duplicated, has non-Latin/confusable characters, or contains ADR-003/Q226/Q230 wording.
        """
        if template_id not in snapshot:
            raise ValueError(f"unknown template id {template_id!r}")
        error_class, code, part_texts, slot_types, external_slot = snapshot[template_id]

        expected = {name for name, _ in slot_types}
        if external_slot is not None:
            expected.add(external_slot)
        missing = expected - set(slots)
        if missing:
            raise ValueError(f"template {template_id!r} missing slot(s): {sorted(missing)}")
        extra = set(slots) - expected
        if extra:
            raise ValueError(f"template {template_id!r} got unexpected slot(s): {sorted(extra)}")

        formatted: dict[str, str] = {}
        user_text: list[str] = []
        for name, slot_type in slot_types:
            value = slots[name]
            slot_type.validate(value)
            text = slot_type.format(value)
            if type(text) is not str:
                raise TypeError(f"slot {name!r} formatter returned {type(text).__name__}, not str")
            formatted[name] = text
            if getattr(slot_type, "user_text", False) is True:  # the user's own words: masked for the scan only
                user_text.append(value)  # type: ignore[arg-type] - validate() proved it a str

        parts = {name: text.format(**formatted) for name, text in zip(_PART_NAMES, part_texts)}

        # Zerodha's or the user's own words go to the builder as the ExternalText itself; the
        # builder validates it and shows it quoted with its label (Q226).
        external = None if external_slot is None else slots[external_slot]

        # The four-part, Latin-letter and ADR-003/Q226/Q230 wording checks run INSIDE the builder
        # (round 6, Q230), on the FINISHED text, so a slot value or formatter that combines with
        # fixed template text into advice wording is refused there, whatever route reached it.
        return build(token, error_class=error_class, code=code, external=external, user_text=tuple(user_text),
                     **parts)

    return render


render = _make_render(_claim_render_token())
del _make_render


def display_text(message: UserFacingError) -> str:
    """The text a user is shown for `message`: all four REQ-065 AC-2 parts, one per line, plus Zerodha's or the
    user's own words in their labelled field when present. Built only from a `render()` result."""
    if type(message) is not UserFacingError:
        raise TypeError(f"display_text needs a UserFacingError from render(), got {type(message).__name__}")
    lines = [
        message.what_happened,
        message.impact,
        "Blocked: " + message.what_is_blocked,
        "Next step: " + message.next_action,
    ]
    if message.external_text is not None:
        lines.append(message.external_text)
    return "\n".join(lines)


#: REQ-118 AC-4: the operator alert (Notifier, never shown to a user) when Kite answers 429 in a burst; its one home.
KITE_RATE_LIMIT_ALERT_TITLE: str = "Kite is rate-limiting the platform"
KITE_RATE_LIMIT_ALERT_BODY: str = "Three or more rate-limit answers (429) from Kite within one minute."

# W-024 templates for the owner to read once

Behaviour changes (W-066, outcome texts): the sentence shown when a strategy's maximum loss is zero changed from the old "cannot lose" promise, which the wording rules forbid, to the at-most-zero sentence ("At most ₹0.00 at expiry."). Round 3 (ADR-071, owner 2026-10-09): the maximum-loss and maximum-profit sentences now say they are before charges and taxes, until the charges model is decided. Changed lines: `summary_lose_at_most` and `summary_make_at_most`, both now "At most {amount} at expiry, before charges and taxes." (a zero amount reads "At most ₹0.00 at expiry, before charges and taxes."). The "no fixed limit", "cannot make money" and breakeven sentences are unchanged.

Every platform message template, as written. `{name}` is a typed slot filled at run time. Each template's pin in `tests/errors/template_pins.json` says `pending owner read` until you have read it; a changed word changes the pin and fails CI until re-pinned. Rows marked `(owner read 2026-10-08)` were approved as written by the owner on 2026-10-08 (the Zerodha connection and login messages); their pins say so.

## Error templates (`backend/ofo/errors/templates.py`, REQ-065 AC-2 four parts)

| Template | Code | What happened | Impact | What is blocked | Next action |
|---|---|---|---|---|---|
| `user_input_lot_size` | USER_INPUT_001 | The lot size you entered ({entered}) is not a positive whole number. | The strategy cannot be priced or saved with this quantity. | Saving and pricing of this strategy. | Enter a lot size of 1 or more and try again. |
| `strategy_validation_duplicate_leg` | STRATEGY_VALIDATION_001 | This strategy has two {instrument} legs on the same strike and expiry in the same direction. | The payoff and margin shown would not match what the exchange allows. | Saving this strategy version. | Remove or change one of the duplicate legs, then save again. |
| `market_data_stale` | MARKET_DATA_001 | No option chain data has arrived for {symbol} in the last {minutes} minutes. | Prices and Greeks on screen are stale and may not match the live market. | New order preparation for this instrument. | Wait for the data feed to reconnect, or refresh the page in a few minutes. |
| `broker_authentication_session_expired` | BROKER_AUTHENTICATION_001 | Your Zerodha session expired at {expired_at}. | Orders, positions and margin cannot be read or sent to Zerodha right now. | Order preparation, submission and live position tracking. | Log in to Zerodha again from the account page to reconnect. |
| `broker_eligibility_fo_segment` | BROKER_ELIGIBILITY_001 | Your Zerodha account is not enabled for F&O segment trading. | Options and futures orders placed here cannot be accepted by Zerodha. | Order submission for this strategy. | Enable the F&O segment in your Zerodha account, then retry. |
| `margin_insufficient` | MARGIN_001 | Margin available {available} is below the {required} this strategy needs. | Funds are below the margin this plan needs (our estimate), so it is not executed. | Execution of this strategy. | Add funds in Zerodha or reduce the quantity, then retry. |
| `order_rejection_leg` | ORDER_REJECTION_001 | Zerodha rejected one leg of this order. | This leg was not placed, so the strategy is only partly submitted. | Further legs of this order until this one is resolved. | Review Zerodha's message below and resubmit this leg. |
| `partial_execution_legs` | PARTIAL_EXECUTION_001 | {filled} of {total} legs filled; the remaining legs are still open at Zerodha. | The strategy's current position does not match its intended shape yet. | Automatic adjustments and rule evaluation for this strategy. | Check the open legs in Zerodha and cancel or complete them manually. |
| `reconciliation_mismatch_lots` | RECONCILIATION_MISMATCH_001 | Zerodha shows {broker_lots} lots on this leg; this platform's record shows {platform_lots} lots. | P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved. | New orders and automatic rule triggers for this strategy. | Review the mismatch on the reconciliation screen and confirm which figure is correct. |
| `notification_delivery_failed` | NOTIFICATION_001 | The WhatsApp alert for this rule trigger could not be delivered. | You may not have seen that this rule was triggered. | Further WhatsApp alerts on this channel until delivery succeeds again. | Check the alert on this page directly, and confirm your WhatsApp number is correct. |
| `entitlement_access_trial_ended` | ENTITLEMENT_ACCESS_001 | Your trial period for this feature ended on {ended_at}. | This feature's screens and actions are read-only. | Creating or editing strategies that use this feature. | Upgrade your plan on the billing page to regain access. |
| `internal_system_save_failed` | INTERNAL_SYSTEM_001 | An unexpected server error occurred while saving this strategy (reference {reference}). | Your latest changes to this strategy were not saved. | Saving this strategy until the issue is resolved. | Try again in a few minutes; contact support if this keeps happening. |
| `gate_underlying_unsupported` | USER_INPUT_101 | {symbol} is not supported. Supported underlyings: NIFTY, SENSEX. | None of this strategy's contracts can be checked or traded on this platform. | Execution of this strategy. | Build the strategy on a supported underlying. |
| `gate_lot_size_unconfirmed` | USER_INPUT_102 | {leg}: the lot size for this expiry could not be confirmed. | The quantity of this leg cannot be checked against the exchange lot size. | Execution of this strategy. | Refresh the instrument list, then check again. |
| `gate_quantity_not_lots` | USER_INPUT_103 | {leg}: quantity {quantity} is not a whole number of lots. The {underlying} lot size for this expiry is {lot} (for example {lot} or {two_lots}). | The exchange accepts orders only in whole lots. | Execution of this strategy. | Change this leg's quantity to a whole number of lots, then check again. |
| `gate_version_not_executable` | STRATEGY_VALIDATION_101 | This version of the strategy is {state}. This action executes only a version that is {allowed}. | The orders would not match the strategy version this action is meant for. | This action on this strategy version. | Open the version this action applies to, then try again. |
| `gate_rules_unconfirmed` | STRATEGY_VALIDATION_102 | We could not confirm that this strategy's rules are valid. Review them to continue. | Monitoring could act on rules that have not been checked. | Execution of this strategy. | Open the strategy's rules and save them again. |
| `gate_rules_invalid` | STRATEGY_VALIDATION_103 | This strategy's rules are not valid. Review them to continue. | Monitoring cannot act on rules that are not valid. | Execution of this strategy. | Correct the rules marked as not valid, then save the strategy. |
| `gate_dependencies_unconfirmed` | STRATEGY_VALIDATION_104 | We could not confirm that the orders this execution depends on are in place. | Orders could be placed without the orders they rely on. | Execution of this strategy. | Check the strategy's open orders, then try again. |
| `gate_dependencies_unsatisfied` | STRATEGY_VALIDATION_105 | An order this execution depends on is not in place yet (for example a protective leg). | Orders could be placed without the order they rely on. | Execution of this strategy. | Place the order this execution depends on first, then try again. |
| `gate_duplicate_leg` | STRATEGY_VALIDATION_106 | {leg} is the same contract as leg {other}. The legs have not been combined; edit the strategy to keep one or combine them yourself. | Two legs on one contract would be sent as separate orders. | Execution of this strategy. | Edit the strategy so each contract appears in one leg only. |
| `gate_exit_unverified` | STRATEGY_VALIDATION_107 | We could not compare this exit with the strategy's open positions. Execution is blocked and no order has been submitted. | An exit could open a position instead of closing one. | This exit. | Refresh the strategy's positions from Zerodha, then try the exit again. |
| `gate_exit_adds_position` | STRATEGY_VALIDATION_108 | This exit includes an order that would open or add to a position instead of closing one. An exit can only close or reduce positions this strategy holds. | Sending it would add risk instead of removing it. | This exit. | Remove the order that opens or adds to a position, then try the exit again. |
| `gate_market_unconfirmed` | MARKET_DATA_101 | We could not confirm that the market is open. Execution is paused until it is confirmed. | No order can be placed while the market's status is unknown. | Execution of this strategy. | Try again once the market status is shown. |
| `gate_market_closed` | MARKET_DATA_102 | The market is closed. Orders can be placed once it opens. | No order can be placed while the market is closed. | Execution of this strategy. | Return during market hours and execute again. |
| `gate_data_unhealthy` | MARKET_DATA_103 | Market data needed for execution ({data_input}) {state}. Execution is paused until it is current. | Prices, margin and checks could rest on data that does not match the market. | Execution of this strategy. | Wait for the data to update, then try again. |
| `gate_expiry_passed` | MARKET_DATA_104 | Leg {leg} ({contract}) expired on {date}. | This strategy cannot be executed as planned. | Execute | Replace or remove this leg. |
| `gate_contract_ambiguous` | MARKET_DATA_105 | {leg} matches more than one contract in the instrument list. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Refresh the instrument list, then check again. |
| `gate_contract_not_found` | MARKET_DATA_106 | {leg} does not exist in Zerodha's instrument list. No nearby listed strike is available to offer. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Replace or remove this leg, then check again. |
| `gate_contract_not_found_alternatives` | MARKET_DATA_107 | {leg} does not exist in Zerodha's instrument list. Strikes you could consider instead: {strikes}. Your strategy has not been changed. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Pick one of the strikes shown for this leg yourself, or remove the leg, then check again. |
| `gate_contract_no_zerodha_record` | MARKET_DATA_108 | {leg} has no Zerodha instrument record, so it cannot be traded at Zerodha. No nearby listed strike is available to offer. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Replace or remove this leg, then check again. |
| `gate_contract_no_zerodha_record_alternatives` | MARKET_DATA_109 | {leg} has no Zerodha instrument record, so it cannot be traded at Zerodha. Strikes you could consider instead: {strikes}. Your strategy has not been changed. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Pick one of the strikes shown for this leg yourself, or remove the leg, then check again. |
| `gate_contract_not_listed` | MARKET_DATA_110 | {leg} is no longer listed by Zerodha. No nearby listed strike is available to offer. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Replace or remove this leg, then check again. |
| `gate_contract_not_listed_alternatives` | MARKET_DATA_111 | {leg} is no longer listed by Zerodha. Strikes you could consider instead: {strikes}. Your strategy has not been changed. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Pick one of the strikes shown for this leg yourself, or remove the leg, then check again. |
| `gate_contract_unconfirmed` | BROKER_ELIGIBILITY_101 | {leg} has not been confirmed as available on Zerodha yet. Refresh availability to continue. No nearby listed strike is available to offer. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Replace or remove this leg, then check again. |
| `gate_contract_unconfirmed_alternatives` | BROKER_ELIGIBILITY_102 | {leg} has not been confirmed as available on Zerodha yet. Refresh availability to continue. Strikes you could consider instead: {strikes}. Your strategy has not been changed. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Pick one of the strikes shown for this leg yourself, or remove the leg, then check again. |
| `gate_contract_unavailable` | BROKER_ELIGIBILITY_103 | {leg} is currently unavailable on Zerodha. Zerodha isn't accepting fresh orders for this contract right now. No nearby listed strike is available to offer. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Replace or remove this leg, then check again. |
| `gate_contract_unavailable_alternatives` | BROKER_ELIGIBILITY_104 | {leg} is currently unavailable on Zerodha. Zerodha isn't accepting fresh orders for this contract right now. Strikes you could consider instead: {strikes}. Your strategy has not been changed. | This leg cannot be sent to Zerodha as it stands. | Execution of this strategy. | Pick one of the strikes shown for this leg yourself, or remove the leg, then check again. |
| `gate_broker_unconfirmed` (owner read 2026-10-08) | BROKER_AUTHENTICATION_101 | We could not confirm your Zerodha connection. Reconnect to continue. | Orders cannot be sent to Zerodha. | Execution of this strategy. | Reconnect your Zerodha account from the account page, then try again. |
| `gate_broker_not_connected` (pending owner read; text changed 2026-10-22, REQ-015 AC-2) | BROKER_AUTHENTICATION_102 | Connect your Zerodha account to continue. We'll use your Zerodha account to verify availability, check margin and prepare/execute your strategy. | Orders cannot be sent to Zerodha. | Execution of this strategy. | Connect your Zerodha account from the account page. |
| `gate_session_unconfirmed` (owner read 2026-10-08) | BROKER_AUTHENTICATION_103 | We could not confirm your Zerodha session. Reconnect to continue. | Orders cannot be sent to Zerodha. | Execution of this strategy. | Reconnect your Zerodha account from the account page, then try again. |
| `gate_session_expired` (owner read 2026-10-08) | BROKER_AUTHENTICATION_104 | Your Zerodha session has expired. Reconnect to continue. | Orders cannot be sent to Zerodha. | Execution of this strategy. | Reconnect your Zerodha account from the account page, then try again. |
| `gate_margin_unconfirmed` | MARGIN_101 | We could not confirm your available margin with Zerodha. Execution is paused. | The orders could be rejected for insufficient margin. | Execution of this strategy. | Check your margin in Zerodha, then try again. |
| `gate_margin_insufficient` | MARGIN_102 | Available margin {available} is less than the estimated {required} this strategy needs. No order has been submitted. | Funds are below the margin this plan needs (our estimate), so it is not executed. | Execution of this strategy. | Add funds in Zerodha or reduce the quantity, then try again. |
| `gate_entitlement_unconfirmed` | ENTITLEMENT_ACCESS_101 | We could not confirm your plan. New entries and adjustments that add or change positions need Pro. | This action cannot run until your plan is confirmed. | This entry or adjustment. | Reload the page to confirm your plan, or exit or reduce the strategy instead. |
| `gate_entitlement_pro` | ENTITLEMENT_ACCESS_102 | New entries and adjustments that add or change positions need Pro. Exiting, or closing or reducing legs of an active strategy, stays available on every plan. | This action is not available on your current plan. | This entry or adjustment. | Upgrade to Pro to continue, or exit or reduce the strategy instead. |
| `gate_entitlement_worse_worst_case` | ENTITLEMENT_ACCESS_103 | This adjustment makes the strategy's worst case at expiry larger (option premiums excluded): from {before} to {after}. Adjustments that add risk need Pro. Exiting, or closing or reducing legs without a larger worst case, stays available on every plan. | This action is not available on your current plan. | This entry or adjustment. | Upgrade to Pro to continue, or exit or reduce the strategy instead. |
| `gate_entitlement_futures_entry_unknown` | ENTITLEMENT_ACCESS_104 | Entry price of a futures leg is not known yet — adjustment needs Pro until it is. | This action is not available on your current plan. | This entry or adjustment. | Upgrade to Pro to continue, or exit or reduce the strategy instead. |
| `gate_entitlement_multi_expiry` | ENTITLEMENT_ACCESS_105 | This strategy has legs on more than one expiry. Without Pro it can be exited, reduced by the same share on every leg, or have only its sold options closed; other adjustments may add risk and need Pro. | This action is not available on your current plan. | This entry or adjustment. | Upgrade to Pro to continue, or exit or reduce the strategy instead. |
| `gate_reconciliation_unknown` | RECONCILIATION_MISMATCH_101 | Reconciliation status unknown. Execution is blocked until your Zerodha positions have been reconciled. | The platform cannot tell whether its record matches your Zerodha positions. | Execution of this strategy. | Run reconciliation for your account, then try again. |
| `gate_reconciliation_mismatch` | RECONCILIATION_MISMATCH_102 | Your Zerodha positions for this strategy do not match what we recorded. Resolve the mismatch to continue. | P&L, checks and new orders for this strategy would rest on the wrong positions. | Execution of this strategy. | Open the reconciliation screen and resolve the mismatch. |
| `gate_active_legs_unverified` | RECONCILIATION_MISMATCH_103 | This strategy's open positions could not be verified against its stored active version. Execution is blocked and no order has been submitted. | Orders could be prepared from positions this strategy does not hold. | Execution of this strategy. | Reload the strategy so its positions are read again, then try again. |
| `gate_strategy_mismatch` | RECONCILIATION_MISMATCH_104 | This check was prepared for a different strategy. Execution is blocked; reopen the strategy to continue. | The checks shown do not belong to this strategy. | Execution of this strategy. | Reopen this strategy and check again. |
| `gate_internal_error` | INTERNAL_SYSTEM_101 | An internal error stopped the safety checks. Execution is blocked and no order has been submitted. | The platform could not finish checking this strategy before execution. | Execution of this strategy. | Try again in a few minutes; contact support if this keeps happening. |
| `strategy_catalogue_unreadable` | INTERNAL_SYSTEM_102 | The strategy template list could not be read. | Strategy templates cannot be offered right now. | Choosing a strategy from a template. | Build the strategy leg by leg for now; contact support if this keeps happening. |
| `strategy_catalogue_invalid` | INTERNAL_SYSTEM_103 | The strategy template list has {count} problem(s) and could not be loaded. | Strategy templates cannot be offered right now. | Choosing a strategy from a template. | Build the strategy leg by leg for now; contact support if this keeps happening. |
| `partial_reread_failed` | PARTIAL_EXECUTION_101 | We could not re-read your Zerodha positions and orders. No order has been prepared. | The platform does not know this strategy's current state at Zerodha. | Completing, retrying or closing this strategy. | Try again in a moment; check the positions in Zerodha if this keeps happening. |
| `partial_nothing_prepared` | PARTIAL_EXECUTION_102 | Nothing prepared. | No order is waiting for your confirmation. | Completing, retrying or closing this strategy. | Check the strategy's state, then choose again. |
| `partial_status_not_partial` | PARTIAL_EXECUTION_103 | Nothing prepared: the strategy is {status}. | Completing, retrying or closing applies only to a partly executed strategy. | Completing, retrying or closing this strategy. | Check the strategy's state, then choose again. |
| `partial_waiting` | PARTIAL_EXECUTION_104 | Another preparation for this strategy is waiting for your confirmation. Confirm or discard it first. No order has been prepared. | Only one set of orders can wait for your confirmation at a time. | A new preparation for this strategy. | Confirm or discard the waiting orders, then choose again. |
| `partial_in_flight` | PARTIAL_EXECUTION_105 | Orders for this strategy are in flight and Zerodha has not confirmed them yet. No order has been prepared; check again once they are confirmed. | New orders now could duplicate the ones Zerodha is still handling. | Completing, retrying or closing this strategy. | Wait for Zerodha to confirm the open orders, then check again. |
| `partial_needs_fresh_read` | PARTIAL_EXECUTION_106 | You chose Close Partial Strategy. Completing or retrying needs a fresh read of your Zerodha positions taken after that choice. No order has been prepared. | Orders based on the earlier read could add to positions you chose to close. | Completing or retrying. | Refresh the strategy's positions from Zerodha, then choose again. |
| `partial_gate_blocked` | PARTIAL_EXECUTION_107 | The safety checks blocked this. No order has been prepared. | The orders cannot be sent until every safety check passes. | Completing, retrying or closing this strategy. | Read the safety check results shown with this, resolve them, then try again. |
| `partial_ready` | PARTIAL_EXECUTION_108 | {count} order(s) ready for your confirmation. | Nothing is sent to Zerodha until you confirm. | Sending these orders until you confirm them. | Review the orders, then confirm or discard them. |
| `partial_margin_reread_failed` | PARTIAL_EXECUTION_109 | We could not re-read your available margin. No order has been prepared. | The orders could be rejected for insufficient margin. | Completing, retrying or closing this strategy. | Try again in a moment; check your margin in Zerodha if this keeps happening. |
| `partial_already_complete` | PARTIAL_EXECUTION_110 | Zerodha now shows every leg filled. The strategy is complete; nothing was prepared. | No further order is needed for this strategy. | Completing or retrying this strategy. | Review the filled strategy on its page. |
| `partial_review_manually` | PARTIAL_EXECUTION_111 | Review the filled and failed legs below. No order has been prepared. | The strategy stays partly executed until you choose an action. | Automatic completion of this strategy. | Choose Complete Strategy, Retry Failed Leg or Close Partial Strategy when ready. |
| `partial_no_price` | PARTIAL_EXECUTION_112 | Zerodha did not give a current price for every filled leg. No order has been prepared. | Exit orders cannot be priced without a current price. | Closing this strategy. | Try again once Zerodha shows a price for every filled leg. |
| `partial_exits_in_flight` | PARTIAL_EXECUTION_113 | Exit orders for every filled leg are already in flight. No order has been prepared. | More exit orders could close more than the strategy holds. | Closing this strategy. | Wait for Zerodha to confirm the open exit orders, then check again. |
| `marketdata_disconnected` | MARKET_DATA_120 | Live market data disconnected. Last updated: {time}. Live strategy monitoring is paused. | Prices on screen may not match the live market, and rules are not checked while data is missing. | Rule monitoring for this strategy. | Wait for the feed to reconnect; monitoring resumes on its own. |
| `send_request_not_from_sink` | INTERNAL_SYSTEM_201 | A broker request was built outside the broker sink. | No order was sent to Zerodha. | Sending these orders to Zerodha. | Try again in a few minutes; contact support if this keeps happening. |
| `send_version_not_live` | STRATEGY_VALIDATION_201 | Version v{version} is neither the active nor the pending version of this strategy. | No order was sent to Zerodha. The orders would not match the version of the strategy this action is meant for. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_choice_unknown` | INTERNAL_SYSTEM_202 | The chosen action sends no orders. | No order was sent to Zerodha. | Sending these orders to Zerodha. | Choose Complete Strategy, Retry Failed Leg or Close Partial Strategy, then try again. |
| `send_order_wrong_version` | STRATEGY_VALIDATION_202 | An order does not belong to this strategy version. | No order was sent to Zerodha. The orders would not match the version of the strategy this action is meant for. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_contract_not_a_leg` | STRATEGY_VALIDATION_203 | An order names a contract that is not a leg of version v{version}. | No order was sent to Zerodha. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_side_not_allowed` | STRATEGY_VALIDATION_204 | An order's side is not the side this action sends for that leg. | No order was sent to Zerodha. A wrong side could add to a position instead of completing or closing it. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_quantity_exceeds` | STRATEGY_VALIDATION_205 | {units} units in an order exceed what the strategy allows ({room} units remain for that contract). | No order was sent to Zerodha. A larger quantity could take the position past the strategy's plan. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_catalogue_not_one` | MARKET_DATA_201 | The instrument catalogue has {count} instruments for a leg of this strategy; exactly one is needed. | No order was sent to Zerodha. No trading symbol can be chosen for that leg. | Sending these orders to Zerodha. | Refresh the instrument list, then prepare the orders again. |
| `send_no_zerodha_record` | MARKET_DATA_202 | A leg has no Zerodha instrument record, so no trading symbol can be derived for it. | No order was sent to Zerodha. No symbol is guessed. | Sending these orders to Zerodha. | Refresh the instrument list, then replace or remove this leg. |
| `send_catalogue_missing` | INTERNAL_SYSTEM_203 | The broker sink needs the instrument catalogue to derive trading symbols. | No order was sent to Zerodha. | Sending these orders to Zerodha. | Try again in a few minutes; contact support if this keeps happening. |
| `send_order_other_strategy` | STRATEGY_VALIDATION_206 | An order does not belong to this strategy. | No order was sent to Zerodha. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_version_unreadable` | STRATEGY_VALIDATION_207 | An order names a strategy version that cannot be read. | No order was sent to Zerodha. The orders would not match the version of the strategy this action is meant for. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_leg_not_in_version` | STRATEGY_VALIDATION_208 | An order names a leg that is not part of version v{version}. | No order was sent to Zerodha. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_symbol_mismatch` | STRATEGY_VALIDATION_209 | An order's contract is not the catalogue symbol of its leg. | No order was sent to Zerodha. The symbol is always taken from the catalogue, never from the order. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_side_not_leg_side` | STRATEGY_VALIDATION_210 | An order's side is not the side of its leg. | No order was sent to Zerodha. A wrong side could add to a position instead of completing or closing it. | Sending these orders to Zerodha. | Prepare the orders again from the strategy's current version, then confirm them. |
| `send_client_tag_missing` | INTERNAL_SYSTEM_204 | The platform's client tag is missing from an order. | No order was sent to Zerodha. | Sending these orders to Zerodha. | Try again in a few minutes; contact support if this keeps happening. |
| `send_request_not_resolved` | INTERNAL_SYSTEM_205 | The broker sink did not resolve this request, or it was already sent. | No order was sent to Zerodha. Each request is sent once at most. | Sending these orders to Zerodha. | Check the strategy's orders in Zerodha before preparing anything again. |
| `recon_missing_platform_position` | RECONCILIATION_MISMATCH_201 | Zerodha shows none of the position this strategy holds on {contracts} contract(s). | P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved. | New orders and automatic rule triggers for the strategies this mismatch names. | Reconcile this strategy: adopt the broker position, prepare a closing or restoring order, mark as requiring attention, or (if the broker is flat) mark the strategy exited. |
| `recon_unexpected_broker_position` | RECONCILIATION_MISMATCH_202 | Zerodha shows a position on {contracts} contract(s) that no strategy or recorded standalone position holds. | The platform's record does not include this position. | Nothing: no strategy is blocked by this mismatch. | Choose how to group it: add to an existing strategy, create a new strategy, or leave it standalone. No strategy is blocked. |
| `recon_quantity_mismatch` | RECONCILIATION_MISMATCH_203 | Zerodha's quantity on {contracts} contract(s) differs from the platform's record for this strategy. | P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved. | New orders and automatic rule triggers for the strategies this mismatch names. | Reconcile this strategy: adopt the broker position, prepare a closing or restoring order, or mark as requiring attention. |
| `recon_strike_mismatch` | RECONCILIATION_MISMATCH_204 | Zerodha shows this strategy's quantity on a different strike from the one recorded ({contracts} contract(s) involved). | P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved. | New orders and automatic rule triggers for the strategies this mismatch names. | Reconcile this strategy: adopt the broker position, prepare a closing or restoring order, or mark as requiring attention. |
| `recon_side_mismatch` | RECONCILIATION_MISMATCH_205 | Zerodha shows the opposite side (buy or sell) from the platform's record on {contracts} contract(s). | P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved. | New orders and automatic rule triggers for the strategies this mismatch names. | Reconcile this strategy: adopt the broker position, prepare a closing or restoring order, or mark as requiring attention. |
| `recon_expiry_mismatch` | RECONCILIATION_MISMATCH_206 | Zerodha shows this strategy's quantity on a different expiry from the one recorded ({contracts} contract(s) involved). | P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved. | New orders and automatic rule triggers for the strategies this mismatch names. | Reconcile this strategy: adopt the broker position, prepare a closing or restoring order, or mark as requiring attention. |
| `recon_external_modification` | RECONCILIATION_MISMATCH_207 | A change on {contracts} contract(s) was made outside the platform; no platform order or fill explains it. | P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved. | New orders and automatic rule triggers for the strategies this mismatch names. | Review the change made outside the platform, then reconcile: adopt the broker position, prepare a closing or restoring order, or mark as requiring attention. |
| `recon_partial_execution` | RECONCILIATION_MISMATCH_208 | This strategy is partly executed on {contracts} contract(s): Zerodha shows part of the planned quantity. | P&L, Greeks and rule checks for this strategy cannot be trusted until this is resolved. | New orders and automatic rule triggers for the strategies this mismatch names. | Partially executed: Complete Strategy, Retry Failed Leg, Review Manually or Close Partial Strategy. |
| `recon_standalone_changed` | RECONCILIATION_MISMATCH_209 | A recorded standalone position changed on {contracts} contract(s). | The recorded standalone quantity no longer matches Zerodha. | Nothing: no strategy is blocked by this mismatch. | Review the standalone position and update its recorded quantity. No strategy is blocked. |
| `guard_risk_profile_changed` | STRATEGY_VALIDATION_301 | This action changes your strategy's risk profile | The strategy's maximum profit, maximum loss, breakevens, premium, margin or position would differ from what it is now. | Sending these orders to Zerodha until you acknowledge the change. | Read the before and after figures shown with this, then acknowledge the change or discard the action. |
| `guard_not_checked` | STRATEGY_VALIDATION_302 | Strategy Guard has not checked this exact action for this strategy and version. | No order was sent to Zerodha. | Sending these orders to Zerodha. | Check the action again, then confirm it. |
| `guard_acknowledgement_required` | STRATEGY_VALIDATION_303 | This action changes your strategy's risk profile: {rows}. | No order was sent to Zerodha. | Sending these orders to Zerodha until you acknowledge the change. | Read the before and after figures, acknowledge the change, then confirm again. |
| `partial_ready_risk_changed` | PARTIAL_EXECUTION_114 | This action changes your strategy's risk profile. {count} order(s) ready for your confirmation. | Nothing is sent to Zerodha until you acknowledge the change and confirm. | Sending these orders until you acknowledge the change and confirm them. | Read the before and after figures, then acknowledge the change and confirm the orders, or discard them. |
| `partial_slice_not_whole_lots` | PARTIAL_EXECUTION_115 | Nothing prepared: {units} units of {contract} is not a whole number of lots of {lot}. | Zerodha accepts orders only in whole lots. | Completing, retrying or closing this strategy. | Check the strategy's filled quantities and the contract in Zerodha, then choose again. |
| `partial_slice_freeze_below_lot` | PARTIAL_EXECUTION_116 | Nothing prepared: the freeze quantity for {contract} is below one lot of {lot}. | Orders for this contract cannot be split into whole lots within the freeze quantity. | Completing, retrying or closing this strategy. | Check the strategy's filled quantities and the contract in Zerodha, then choose again. |
| `partial_slice_too_many_orders` | PARTIAL_EXECUTION_117 | Nothing prepared: {units} units of {contract} at a freeze of {freeze} would need more than {limit} orders. | The orders for this contract exceed the number this platform prepares at once. | Completing, retrying or closing this strategy. | Check the strategy's filled quantities and the contract in Zerodha, then choose again. |
| `partial_slice_no_lot_size` | PARTIAL_EXECUTION_118 | Nothing prepared: the instrument list has {count} instruments with the symbol {contract}, so its lot size is unknown. | Order sizes cannot be checked against the exchange lot size. | Completing, retrying or closing this strategy. | Refresh the instrument list, then choose again. |
| `partial_slice_freeze_unusable` | PARTIAL_EXECUTION_120 | Nothing prepared: the freeze quantity for {contract} is not a positive integer. | Orders for this contract cannot be split without a usable freeze quantity. | Completing, retrying or closing this strategy. | Check the strategy's filled quantities and the contract in Zerodha, then choose again. |
| `partial_read_stale` | PARTIAL_EXECUTION_119 | Nothing prepared: the stale broker read could not be used; it became too old while the orders were being prepared. | Orders based on an old read could add to positions that have since changed. | Completing, retrying or closing this strategy. | Refresh the strategy's positions from Zerodha, then choose again. |
| `partial_mismatch_unknown_order` | RECONCILIATION_MISMATCH_301 | Zerodha shows order {order} that the platform has no record of. | This strategy's positions may include orders the platform did not place. | Completing, retrying or closing this strategy. | Check the order or position in Zerodha, then refresh this strategy from Zerodha and choose again. |
| `partial_mismatch_other_strategy` | RECONCILIATION_MISMATCH_302 | Order {order} belongs to another strategy. | The platform cannot count this order toward this strategy. | Completing, retrying or closing this strategy. | Check the order or position in Zerodha, then refresh this strategy from Zerodha and choose again. |
| `partial_mismatch_order_unmatched` | RECONCILIATION_MISMATCH_303 | Order {order} could not be matched with this strategy's record. | The platform cannot confirm this order's state. | Completing, retrying or closing this strategy. | Check the order or position in Zerodha, then refresh this strategy from Zerodha and choose again. |
| `partial_mismatch_order_missing` | RECONCILIATION_MISMATCH_304 | Order {order} is not in Zerodha's order list {seconds}s after it was sent. | The platform cannot tell whether this order was placed. | Completing, retrying or closing this strategy. | Check the order or position in Zerodha, then refresh this strategy from Zerodha and choose again. |
| `partial_mismatch_outside_plan` | RECONCILIATION_MISMATCH_305 | {contract}: Zerodha shows a position outside this strategy's plan. | The strategy's position does not match its plan. | Completing, retrying or closing this strategy. | Check the order or position in Zerodha, then refresh this strategy from Zerodha and choose again. |
| `partial_mismatch_quantity` | RECONCILIATION_MISMATCH_306 | {contract}: Zerodha shows {units} units; the plan allows 0 to {limit}. | The strategy's position does not match its plan. | Completing, retrying or closing this strategy. | Check the order or position in Zerodha, then refresh this strategy from Zerodha and choose again. |
| `partial_mismatch_fills_differ` | RECONCILIATION_MISMATCH_307 | The fills the platform confirmed ({ledger}) differ from the positions Zerodha shows ({broker}). | The strategy's position cannot be trusted until the difference is explained. | Completing, retrying or closing this strategy. | Check the order or position in Zerodha, then refresh this strategy from Zerodha and choose again. |
| `partial_mismatch_unresolved` | RECONCILIATION_MISMATCH_308 | This strategy has an unresolved reconciliation mismatch. | The strategy's position cannot be trusted until it is reconciled. | Completing, retrying or closing this strategy. | Reconcile this strategy first, then choose again. |
| `internal_system_request_failed` | INTERNAL_SYSTEM_002 | An unexpected server error stopped this request (reference {reference}). | The action you asked for was not completed. | This request, until the issue is resolved. | Try again in a few minutes; contact support with the reference if this keeps happening. |
| `user_input_request_invalid` | USER_INPUT_002 | Some of the values sent with this request are missing or not in the expected form. | The request was not carried out. | This request, until its values are corrected. | Check the values you entered and try again. |
| `user_input_request_not_available` | USER_INPUT_003 | The page or action you asked for is not available here. | Nothing was changed. | This request. | Go back to the previous page and choose again. |
| `entitlement_access_sign_in_required` | ENTITLEMENT_ACCESS_002 | You are not signed in, or your sign-in has ended. | Your account's strategies and actions cannot be shown or changed. | This request, until you sign in. | Sign in again, then repeat the action. |
| `internal_system_service_unavailable` | INTERNAL_SYSTEM_003 | This service is not available at the moment. | The action you asked for was not carried out. | This request, while the service is unavailable. | Wait a few minutes and try again. |
| `broker_login_not_completed` (owner read 2026-10-08) | BROKER_AUTHENTICATION_301 | The Zerodha login was not completed on Zerodha's page. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Start the Zerodha login again from the account page. |
| `broker_state_invalid` (owner read 2026-10-08) | BROKER_AUTHENTICATION_302 | This Zerodha login link has expired or was already used. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Start the Zerodha login again from the account page. |
| `broker_login_busy` (owner read 2026-10-08) | BROKER_AUTHENTICATION_308 | Too many Zerodha logins are in progress at the moment. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Wait a few minutes, then start the Zerodha login again. |
| `broker_user_mismatch` (owner read 2026-10-08) | BROKER_ELIGIBILITY_301 | This Zerodha account is not the one connected to this platform. | Nothing was changed; the connected Zerodha account stays as it was. | Connecting your Zerodha account. | Log in with the Zerodha account that is connected to this platform. |
| `kite_no_user_id` (owner read 2026-10-08) | BROKER_AUTHENTICATION_303 | Zerodha did not return a user for this login. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Start the Zerodha login again from the account page. |
| `kite_no_access_token` (owner read 2026-10-08) | BROKER_AUTHENTICATION_304 | Zerodha did not return a session for this login. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Start the Zerodha login again from the account page. |
| `kite_token_exception` (owner read 2026-10-08) | BROKER_AUTHENTICATION_305 | Zerodha did not accept this login: its login code expired or was used. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Start the Zerodha login again from the account page. |
| `kite_input_exception` (owner read 2026-10-08) | BROKER_AUTHENTICATION_306 | Zerodha did not accept the details sent for this login. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Start the Zerodha login again from the account page. |
| `kite_refused` (owner read 2026-10-08) | BROKER_AUTHENTICATION_307 | Zerodha did not accept this login. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Start the Zerodha login again from the account page. |
| `kite_unavailable` (owner read 2026-10-08) | BROKER_AUTHENTICATION_309 | Zerodha could not be reached to finish this login. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Wait a moment, then start the Zerodha login again. |
| `leg_lots_above_limit` (pending owner read) | USER_INPUT_175 | A leg can hold at most {max_lots} lots; this leg has {lots}. | The strategy was not checked and nothing changed. | This strategy, until the leg is within the limit. | Reduce the lots on this leg to {max_lots} or fewer. |
| `kite_busy` (owner read 2026-10-08) | BROKER_AUTHENTICATION_310 | Zerodha is handling too many requests to finish this login right now. | Your Zerodha account was not connected, and nothing was saved. | Connecting your Zerodha account. | Wait a minute, then start the Zerodha login again. |
| `broker_store_failed` | INTERNAL_SYSTEM_303 | The Zerodha session could not be saved. | Your Zerodha account was not connected; no part of the session was kept. | Connecting your Zerodha account. | Start the Zerodha login again from the account page. |
| `adjust_trigger_waiting_settlement` (pending owner read) | USER_INPUT_717 | Paused: a leg has expired and its settlement price is not available, so this trade's P&L is not known. | This rule is not checked now; it never counts as passed. | This rule. | Nothing to do; it is checked again at the next check. |
| `expired_leg_zero_whole_quantity` (pending owner read) | USER_INPUT_718 | An expired leg is recorded at 0.00 for its whole open quantity. | Nothing was stored. | Recording {contract} at 0.00. | Enter the whole open quantity of {contract}, then record it again. |
| `adjust_trigger_time_exit_day_passed` (pending owner read) | USER_INPUT_719 | Its day, {day}, has passed, so it will not run. | This rule is not checked now; it never counts as passed. | This rule. | Nothing to do; it is checked again at the next check. |
| `adjust_trigger_time_exit_waits_day` (pending owner read) | USER_INPUT_720 | It runs on {day}, not today. | This rule is not checked now; it never counts as passed. | This rule. | Nothing to do; it is checked again at the next check. |
| `adjust_trigger_time_exit_no_rule` (pending owner read) | USER_INPUT_721 | No rule of this trade's plan reads it, so it will not run. | This rule is not checked now; it never counts as passed. | This rule. | Nothing to do; it is checked again at the next check. |

## Explanation templates (`backend/ofo/errors/explanations.py`, not errors: no four parts)

| Template | Field | Text |
|---|---|---|
| `why_triggered` | what_triggered | Your rule was triggered: {rule_text} ({kind} rule {rule_id}). |
| `why_condition_met` | values_seen | Condition met: {input} was {value}, {op} the threshold {threshold}. |
| `why_no_condition` | values_seen | Condition met: this rule has no market condition; it applies as soon as it is checked. |
| `why_not_available` | values_seen | Not available when checked: {inputs}. |
| `why_checked_at` | values_seen | Checked at: {time}. |
| `why_market_data` | values_seen | Market data: source {source}, health {health}. |
| `why_active_version` | rule | Active strategy version: {version}. |
| `why_planned_version` | rule | Active strategy version: none (not yet executed); evaluated against planned version {version}. |
| `why_action` | rule | The rule's chosen action: {action}. |
| `why_follow_up_missing` | rule | {follow_up}: not recorded. |
| `why_follow_up_yes_no` | rule | {follow_up}: {answer}. |
| `why_follow_up_answer` | rule | {follow_up}: {answer}. |
| `rule_label_enter_now` | rule | Enter now |
| `rule_label_underlying_level` | rule | Underlying {direction} {level} |
| `rule_label_underlying_range` | rule | Underlying between {low} and {high} |
| `rule_label_net_credit` | rule | Net credit at least Rs {target} |
| `rule_label_net_debit` | rule | Net debit at most Rs {target} |
| `rule_label_volatility_between` | rule | {measure} between {low} and {high} |
| `rule_label_volatility_at_or_above` | rule | {measure} at or above {low} |
| `rule_label_volatility_at_or_below` | rule | {measure} at or below {high} |
| `rule_label_time_window` | rule | Between {start} and {end} IST |
| `rule_label_profit_target` | rule | Profit target {amount} |
| `rule_label_max_loss` | rule | Max loss {amount} |
| `rule_label_days_to_expiry` | rule | {days} days to expiry or fewer |
| `rule_label_days_to_expiry_from` | rule | {days} days to expiry or fewer, from {time} IST |
| `margin_note_no_planner` | values_seen | margin impact unknown — not used (no margin planner) |
| `margin_note_planner_failed` | values_seen | margin impact unknown — not used (the margin planner failed) |
| `margin_note_used` | values_seen | margin impact used as the tie-break within each step; unverified against real Zerodha margin behaviour (ADR-017 Q26) |
| `margin_note_not_used` | values_seen | margin impact unknown — not used |
| `margin_note_not_needed` | values_seen | margin impact not needed: no step has two legs to order |
| `flag_unlimited_loss` | values_seen | This strategy's possible loss has no upper limit if the market moves far enough. |
| `flag_multi_expiry` | values_seen | This strategy has legs on more than one expiry; its exact at-expiry maximum loss cannot be computed. |
| `flag_charges_unavailable` | values_seen | A charges estimate is not available for this strategy. |
| `flag_stale_on_exit` | values_seen | Prices shown may be stale — confirm to continue. |
| `label_client_id` | values_seen | Client ID |
| `client_id_not_valid` | values_seen | {value} is not a Client ID (expected 6 characters: 2 letters + 4 digits or 3 letters + 3 digits, e.g. AB1234 or ABC123) |
| `import_row_ref` | values_seen | row {number} ({category}) |
| `import_refused` | values_seen | import of {file} refused; unresolved: {rows} |
| `import_row_duplicate` | values_seen | {client_id} also appears on row {row} |
| `import_row_inactive` | values_seen | {client_id} is on the list but INACTIVE; reactivate or exclude this row |
| `import_row_already` | values_seen | {client_id} is already on the list |
| `import_row_new` | values_seen | {client_id} will be added |
| `import_row_excluded` | values_seen | excluded by admin |
| `import_row_reactivated` | values_seen | {client_id} will be reactivated |
| `estimate_line` | values_seen | Estimated {label}: {value} (estimate; assumes {assumptions}) |
| `estimate_label_pnl_now` | values_seen | P&L now at {underlying} {level} |
| `estimate_ivs_none` | values_seen | none (futures only) |
| `estimate_assume_model` | values_seen | {model} model |
| `estimate_assume_iv` | values_seen | IV {ivs} |
| `estimate_assume_rate` | values_seen | rate {rate} |
| `estimate_assume_valued` | values_seen | valued {time} |
| `estimate_model_name` | values_seen | Black-Scholes (European, no dividends) |
| `alternative_choice_reason` | values_seen | User chose {chosen} {instrument} instead of unavailable {original} {instrument} ({code}) |
| `review_note_undetermined` | values_seen | {leg}: {reason} |
| `review_note_naked` | values_seen | {legs}: {units} sold units have no protective leg (naked) |
| `review_unknown_multi_expiry` | values_seen | legs expire on different dates; exact at-expiry values do not exist |
| `review_unknown_no_ltp` | values_seen | no current price (LTP) for every leg |
| `review_unknown_margin` | values_seen | the margin estimate is unavailable |
| `source_note_instrument_list` | values_seen | Kite Connect's public instrument dump (no login required); the source of every contract, lot size, tick size and strike in the catalogue. |
| `rule_alert` | what_triggered | Your rule was triggered: {rule} ({detail}). |
| `rule_no_condition_detail` | values_seen | no condition |
| `rule_cannot_decide` | values_seen | cannot be decided without: {inputs} |
| `rule_input_state` | values_seen | {input} ({state}) |
| `rule_observation` | values_seen | {input} {value} {op} {threshold} |
| `plan_no_exit_rule` | rule | No exit rule is defined. This strategy is still monitored, but no exit alert of yours will fire. You may want to consider defining an exit condition. |
| `plan_no_adjustment_rule` | rule | No adjustment rule is defined. This strategy is still monitored; the platform may point out an adjustment opportunity, but no rule of yours will trigger. |
| `plan_target_words_at_zero` | values_seen | {pct} % of max profit (if the index falls to 0) |
| `limit_target_at_zero` | values_seen | Target: profit of {pct} % of max profit (if the index falls to 0), before charges |
| `scenario_estimated_unavailable` | values_seen | Estimated Now is unavailable: no implied volatility for {legs} |
| `scenario_caption` | values_seen | {underlying} at expiry | You make/lose |
| `strike_none` | values_seen | '' |
| `strike_part` | values_seen | ' {strike}' |
| `contract_description` | values_seen | {underlying}{strike} {instrument} {expiry} |
| `leg_description` | values_seen | {action}{strike} {instrument} {expiry} x{quantity} |
| `change_underlying` | values_seen | underlying {old} -> {new} |
| `change_leg_removed` | values_seen | removed leg {leg} |
| `change_leg_added` | values_seen | added leg {leg} |
| `change_quantity` | values_seen | quantity of {leg} was {before} |
| `change_field` | values_seen | {map} {name}: {old} -> {new} |
| `change_rules_ref` | values_seen | rules reference: {old} -> {new} |
| `change_value_unset` | values_seen | not set |
| `change_legs_reordered` | values_seen | legs reordered |
| `change_replaced_unreadable` | values_seen | definition replaced, the previous one could not be compared |
| `change_summary_unreadable` | values_seen | this change could not be shown |
| `change_restored` | values_seen | restored entry {seq} |
| `scenario_caption_left` | values_seen | {underlying} at expiry |
| `scenario_caption_right` | values_seen | You make/lose |
| `outcome_not_connected` | values_seen | Draft — Live data not connected |
| `outcome_refused` | values_seen | Outcome refused |
| `outcome_reason_no_provider` | values_seen | no live market data provider is connected |
| `outcome_margin_pending` | values_seen | Margin from Zerodha is not shown yet; it needs your Kite login. |
| `outcome_feed_disconnected` | values_seen | Live market data disconnected. Last updated: {time}. Live strategy monitoring is paused. |
| `data_label_stale` | values_seen | stale since {time} IST |
| `data_label_delayed` | values_seen | delayed, as of {time} IST |
| `label_estimated_from_spot` | values_seen | estimated from spot |
| `leg_label_symbol` | values_seen | {symbol}: {label} |
| `leg_label_no_quote` | values_seen | no live quote |
| `leg_label_quote_unusable` | values_seen | quote {health}; not used |
| `leg_label_quote_no_price` | values_seen | quote has no last price |
| `leg_label_no_iv` | values_seen | no implied volatility for this price |
| `outcome_problem_leg` | values_seen | Instrument {leg} cannot be used: {why} |
| `outcome_why_not_in_snapshot` | values_seen | not in the snapshot |
| `outcome_why_unknown_instrument` | values_seen | unknown instrument |
| `outcome_why_expired` | values_seen | expired |
| `outcome_why_other_underlying` | values_seen | the contract is on {contract_on}, the strategy is on {underlying} |
| `outcome_why_leg_input` | values_seen | this leg cannot be valued from the data received |
| `outcome_why_forward` | values_seen | the forward price could not be derived from the option chain |
| `outcome_forward_error` | values_seen | forward for {expiry}: {why} |
| `outcome_spot_missing` | values_seen | the {underlying} index value is missing; the outcome is refused |
| `outcome_spot_unusable` | values_seen | the {underlying} spot is {health}; the calculation is refused |
| `outcome_forward_refused` | values_seen | a forward price is missing or was read on other inputs; the outcome is refused |
| `summary_lose_unlimited` | values_seen | Your loss has no fixed limit if {index} rises far enough by expiry. |
| `summary_lose_at_most` | values_seen | At most {amount} at expiry, before charges and taxes. |
| `summary_make_unlimited` | values_seen | Your profit has no fixed limit if {index} rises far enough by expiry. |
| `summary_make_none` | values_seen | This strategy cannot make money at expiry. |
| `summary_make_none_after_charges` | values_seen | If you exit before expiry, charges and taxes of about {charges} use up all of the {before} this strategy can make. (issue #713, ADR-346 proposed) - pending owner read |
| `summary_make_none_exit_now` | values_seen | If exited now, charges and taxes of about {charges} use up all of the {before} this strategy can make. (issue #713, ADR-346 proposed) - pending owner read |
| `summary_make_at_most_exit_now` | values_seen | At most {amount} if exited now, including about {charges} of charges and taxes. (issue #713, ADR-346 proposed) - pending owner read |
| `paper_leg_stop_bare_part` | values_seen | If this stop fires, the sold {leg} has {bare} of {sold} lots without protection. (issue #825, ADR-347 proposed) - pending owner read |
| `paper_leg_stop_less_cover_one` | values_seen | If this stop fires, the sold {leg} is left with less protection. (issue #825, ADR-347 proposed) - pending owner read |
| `summary_make_at_most` | values_seen | At most {amount} at expiry, before charges and taxes. |
| `summary_make_at_most_at_zero` | values_seen | At most {amount} at expiry, if {index} falls to 0, before charges and taxes. |
| `summary_make_at_most_at_zero_with_charges` | values_seen | At most {amount} at expiry, if {index} falls to 0, including about {charges} of charges and taxes. |
| `summary_make_at_most_at_zero_exit_now` | values_seen | At most {amount} if exited now, if {index} falls to 0, including about {charges} of charges and taxes. (issues #692 and #713 together, ADR-346 proposed) - pending owner read |
| `summary_start_regions` | values_seen | If {index} ends {regions} at expiry. (regions: "at X", "below X", "between X and Y", "above X", each followed by " (except exactly Z)" when single zero points split that region's loss, joined "a, b or c"; ADR-072, issue #172. Example: "If NIFTY ends between 22,000 and 22,800 (except exactly 22,400) at expiry.") |
| `summary_start_touch` | values_seen | At every level except exactly {levels} at expiry. ({levels}: "X", "X and Y", "X, Y and Z"; ADR-072, issue #172) |
| `labels:level_region` | label table | the region and list parts above: `at {lo}`, `below {hi}`, `above {lo}`, `between {lo} and {hi}`, `{region} (except exactly {levels})`, `{rest} and {last}`, `{rest} or {last}` - pending owner read (W-066 round 7) |
| `summary_start_never` | values_seen | At no level at expiry, before charges and taxes. (issue #951, ADR-337 proposed) - pending owner read |
| `summary_start_never_with_charges` | values_seen | At no level at expiry, before about {charges} of charges and taxes. (issue #951, ADR-337 proposed) - pending owner read |
| `summary_start_everywhere` | values_seen | At every level at expiry. (ADR-072: no claim about breakevens) |
| `whole_start_regions_with_charges` | values_seen | If {index} ends {regions} at expiry, including about {charges} of charges and taxes. (issue #957, ADR-338 proposed) - pending owner read |
| `whole_start_regions` | values_seen | If {index} ends {regions} at expiry, before charges and taxes. (issue #957, ADR-338 proposed) - pending owner read |
| `whole_start_touch_with_charges` | values_seen | At every level except exactly {levels} at expiry, including about {charges} of charges and taxes. (issue #957, ADR-338 proposed) - pending owner read |
| `whole_start_touch` | values_seen | At every level except exactly {levels} at expiry, before charges and taxes. (issue #957, ADR-338 proposed) - pending owner read |
| `whole_start_everywhere_with_charges` | values_seen | At every level at expiry, including about {charges} of charges and taxes. (issue #957, ADR-338 proposed) - pending owner read |
| `whole_start_everywhere` | values_seen | At every level at expiry, before charges and taxes. (issue #957, ADR-338 proposed) - pending owner read |
| `whole_start_never_with_charges` | values_seen | At no level at expiry, after about {charges} of charges and taxes. (issue #957, ADR-338 proposed) - pending owner read |
| `whole_trade_booked` | values_seen | Whole trade: the booked P&L of {amount} is included. (issue #957, ADR-338 proposed) - pending owner read |
| `placed_worst_result_with_charges` | values_seen | Worst result at expiry: {amount}, after about {charges} of charges and taxes. (issue #959, ADR-354 proposed) - pending owner read |
| `placed_worst_result` | values_seen | Worst result at expiry: {amount}, before charges and taxes. (issue #959, ADR-354 proposed) - pending owner read |
| `placed_reward_risk_worst_above_zero` | values_seen | the worst result at expiry is above zero (issue #959, ADR-354 proposed) - pending owner read |
| `scenario_view_label` | values_seen | {view} |
| `table_column_label` | values_seen | {column} |
| `scenario_header_plain` | values_seen | {level} |
| `scenario_header_current` | values_seen | CURRENT {level} |
| `scenario_header_zero_pnl` | values_seen | 0-P&L {level} |
| `scenario_header_current_zero_pnl` | values_seen | CURRENT 0-P&L {level} |
| `cell_dash` | values_seen | — |
| `cell_rupees` | values_seen | {amount} |
| `cell_rupees_cr` | values_seen | {amount} Cr |
| `cell_rupees_dr` | values_seen | {amount} Dr |
| `cell_points` | values_seen | {value} |
| `cell_percent` | values_seen | {value}% |
| `cell_percent_signed` | values_seen | {value}% |
| `cell_number` | values_seen | {value} |
| `cell_text` | values_seen | {value} |
| `cell_health` | values_seen | {health} |
| `table_reason_not_applicable` | values_seen | not applicable |
| `table_reason_not_available` | values_seen | not available |
| `table_reason_no_ltp` | values_seen | no LTP for this leg |
| `table_reason_entry_zero` | values_seen | entry value is zero |
| `table_reason_no_iv` | values_seen | no implied volatility for this leg |
| `table_reason_fut_no_strike` | values_seen | a futures leg has no strike |
| `table_reason_fut_no_iv` | values_seen | a futures leg has no implied volatility |
| `table_reason_no_scenario` | values_seen | no scenario view is available |
| `table_reason_no_status` | values_seen | no status was given for this leg |
| `table_reason_not_all_ltp` | values_seen | not every leg has an LTP |
| `table_reason_max_loss_multi_expiry` | values_seen | max loss is exact only for a single-expiry strategy |
| `table_reason_max_loss_unlimited` | values_seen | max loss is unlimited |
| `table_reason_max_loss_zero` | values_seen | max loss before charges is zero (issue #951, ADR-337 proposed) - pending owner read |
| `table_reason_not_all_iv` | values_seen | not every leg has an implied volatility |
| `table_reason_futures_notional` | values_seen | a premium and a futures notional cannot be added |
| `table_reason_no_lower_be` | values_seen | no lower breakeven |
| `table_reason_no_upper_be` | values_seen | no upper breakeven |
| `table_reason_no_health` | values_seen | no strategy health was given |
| `adjust_condition_line_plan_time_exit_live` (pending owner read) | values_seen | Time exit reached for the legs still trading: the plan's time exit is {threshold}. A leg of this trade has expired and stays open here: settlement price not available |
| `expired_leg_waiting` (pending owner read) | values_seen | {legs} has expired: settlement price not available. It stays open here until the official index close is read. |
| `expired_legs_waiting` (pending owner read) | values_seen | {legs} have expired: settlement price not available. They stay open here until the official index close is read. |
| `expired_leg_was_cover` (pending owner read) | values_seen | {waiting} An expired leg was cover for {sold}, which you sold; this exit closed that sold leg too. |
| `expired_leg_was_cover_many` (pending owner read) | values_seen | {waiting} An expired leg was cover for {sold}, which you sold; this exit closed those sold legs too. |
| `expired_leg_was_cover_real` (pending owner read) | values_seen | {waiting} An expired leg was cover for {sold}, which you sold; that sold leg now has units with no cover and is among the legs of this exit. |
| `expired_leg_was_cover_many_real` (pending owner read) | values_seen | {waiting} An expired leg was cover for {sold}, which you sold; those sold legs now have units with no cover and are among the legs of this exit. |
| `real_record_expired_zero` (pending owner read) | values_seen | Recorded at 0.00 in the app only. The contract has expired: nothing to place in Kite. |
| `exit_ran_on_live_legs` (pending owner read) | values_seen | Only the legs still trading were exited. {waiting} |
| `exit_reached_on_live_legs` (pending owner read) | values_seen | This exit covers only the legs still trading. {waiting} |
| `exit_not_run_expired` (pending owner read) | what_triggered | Your exit at {level} did not run: nothing it covers is still trading. {waiting} You can cancel the exit. |
| `paper_settle_reason_typed` (pending owner read) | values_seen | Expired worthless: recorded at 0.00 by you |
| `stop_fired_note_real_with_line` (pending owner read) | what_triggered | {body} {line} For a typed-in position you keep, the stop is set again once the price comes back across its level. |
| `monitoring_why_waiting_settlement` (pending owner read) | rule | The plan's exits are paused: a leg has expired and its settlement price is not available, so this trade's P&L is not known. |
| `monitoring_why_no_exit_can_run` (pending owner read) | rule | None of this trade's exits can run now. |
| `monitoring_exits_off` (pending owner read) | rule | Cannot run now. {exits} |
| `monitoring_exit_off` (pending owner read) | rule | {exit}: {reason} |
| `monitoring_exit_off_index_not_live` (pending owner read) | rule | {exit}: The index price is not live. |
| `monitoring_exit_off_leg_not_live` (pending owner read) | rule | {exit}: Its leg has no live price. |
| `monitoring_exit_off_exit_not_priced` (pending owner read) | rule | {exit}: A leg it would close has no live price. |
| `monitoring_exit_off_leg_expired` (pending owner read) | rule | {exit}: What it would close has expired. |
| `monitoring_exit_off_unknown` (pending owner read) | rule | {exit}: The reason is not known. |
| `no_cover_call` (pending owner read) | values_seen | {units} of the sold call units have no cover, so the loss on that side has no limit. |
| `no_cover_put` (pending owner read) | values_seen | {units} of the sold put units have no cover, so the loss on that side keeps growing until {index} is at zero. |
| `no_cover_call_side_future` (pending owner read) | values_seen | {units} of the sold futures units have no cover, so the loss on that side has no limit. |
| `no_cover_call_and_future` (pending owner read) | values_seen | {units} of the sold call and sold futures units have no cover, so the loss on that side has no limit. |
| `no_cover_put_side_future` (pending owner read) | values_seen | {units} of the bought futures units have no cover, so the loss on that side keeps growing until {index} is at zero. |
| `no_cover_put_and_future` (pending owner read) | values_seen | {units} of the sold put and bought futures units have no cover, so the loss on that side keeps growing until {index} is at zero. |
| screen text `EXPIRED_LEG_PRICE_NOTE` (pending owner read) | price box of a typed-in position's expired leg | This leg has expired. Enter 0.00 if it expired worthless. |
| screen text `REAL_EXPIRED_ZERO_DIALOG_TEXT` (pending owner read) | Exit dialog, only expired legs at 0.00 | This records the expired leg at 0.00 in the app only. The contract has expired: nothing to place in Kite. |
| screen text `REAL_EXPIRED_ZERO_STORED_TEXT` (pending owner read) | after Confirm, only expired legs at 0.00 | Recorded at 0.00 in the app only. The contract has expired: nothing to place in Kite. |
| screen text `REAL_MIXED_ZERO_DIALOG_TEXT` (pending owner read) | Exit dialog, an expired leg at 0.00 beside legs still trading | This stores your exit in the app as a record and a reminder. It does not place an order and does not change your Zerodha position. The leg at 0.00 has expired: nothing to place for it. Place the other legs in Kite. |
| screen text `REAL_MIXED_ZERO_STORED_TEXT` (pending owner read) | after Confirm, the same | Exit stored. Not sent to Zerodha. The leg at 0.00 has expired: nothing to place for it. Place the other legs in Kite. |
| `adjust_sug_title` (pending owner read) | values_seen | Suggested for you |
| `adjust_sug_intro` (pending owner read) | values_seen | Possible adjustments inside this trade's own limits, shown for you to compare. Any adjustment can increase your risk. You decide. |
| `adjust_sug_order_1` (pending owner read) | rule | Ordered as listed in the app's fixed list ({source}). |
| `adjust_sug_order_2` (pending owner read) | rule | Ordered by cost or credit, the most credit or the least debit first ({source}). |
| `adjust_sug_order_3` (pending owner read) | rule | Ordered by the maximum loss on the worse side, the smallest first ({source}). |
| `adjust_sug_order_4` (pending owner read) | rule | Ordered by the P&L if {index} moves {percent}% toward the {side} side, the side nearer the market, the highest first ({source}). |
| `adjust_sug_order_4_no_side` (pending owner read) | rule | Ordered by the P&L at your smaller Compare move toward the side nearer the market, the highest first ({source}). |
| `adjust_sug_order_5` (pending owner read) | rule | Ordered by maximum profit, the highest first ({source}). |
| `adjust_sug_more` (pending owner read) | values_seen | {count} more inside your limits: see the table below. |
| `adjust_sug_rest` (pending owner read) | values_seen | No change and the full exits are in the table below. |
| `adjust_sug_not_offered_title` (pending owner read) | values_seen | Not offered now |
| `adjust_sug_shaped_title` (pending owner read) | values_seen | Settings that shaped this |
| `adjust_sug_orders` (pending owner read) | values_seen | the order uses this |
| `adjust_sug_none_pass` (pending owner read) | values_seen | No adjustment is inside your limits now. The reasons are listed here. |
| `adjust_sug_no_plan` (pending owner read) | values_seen | No suggestions: this trade has no saved plan, so it has no limits to check against. |
| `adjust_sug_plan_unreadable` (pending owner read) | values_seen | No suggestions: this trade's plan could not be read, so its limits cannot be checked. |
| `adjust_sug_order_unreadable` (pending owner read) | values_seen | No suggestions: the setting for their order could not be read. |
| `adjust_sug_stale` (pending owner read) | values_seen | No suggestions while prices are not live. |
| `adjust_sug_no_spot` (pending owner read) | values_seen | No suggestions: the index price is not available. |
| `adjust_sug_row_credit` (pending owner read) | values_seen | Credit or debit, before charges |
| `adjust_sug_row_max_loss` (pending owner read) | values_seen | Max loss on the worse side |
| `adjust_sug_row_max_profit` (pending owner read) | values_seen | Max profit |
| `adjust_sug_row_loss_falls` (pending owner read) | values_seen | Max loss if {index} falls |
| `adjust_sug_row_loss_rises` (pending owner read) | values_seen | Max loss if {index} rises |
| `adjust_sug_row_down` (pending owner read) | values_seen | P&L if {index} is {percent}% lower at expiry |
| `adjust_sug_row_up` (pending owner read) | values_seen | P&L if {index} is {percent}% higher at expiry |
| `adjust_sug_row_pop` (pending owner read) | values_seen | Probability of profit (model estimate from today's prices, not a forecast) |
| `adjust_sug_now_after` (pending owner read) | values_seen | {before} now, {after} after |
| `adjust_sug_loss_smaller` (pending owner read) | values_seen | {before} now, {after} after: {change} smaller |
| `adjust_sug_loss_larger` (pending owner read) | values_seen | {before} now, {after} after: {change} larger |
| `adjust_sug_loss_same` (pending owner read) | values_seen | {after}, unchanged |
| `adjust_sug_refused` (pending owner read) | rule | {reason} |
| `adjust_sug_flagged` (pending owner read) | rule | A strike it opens is outside your limits: {flags}. |
| `adjust_sug_flags_join` (pending owner read) | values_seen | {first}, {second} |
| `adjust_sug_long_leg` (pending owner read) | rule | It moves a bought leg farther out while a distance or delta alert on this trade is open. |
| `adjust_sug_alerts_unread` (pending owner read) | rule | It moves a bought leg farther out, and it could not be read from this trade's open alerts whether one is a distance or delta alert. |
| `adjust_sug_unlimited` (pending owner read) | rule | Its maximum loss has no limit, so it cannot be ordered by the smallest maximum loss. |
| `adjust_sug_no_side` (pending owner read) | rule | The side nearer the market is not known for this position, so the order cannot be worked out. |
| `adjust_sug_shape_setting` (pending owner read) | rule | {label}: {value} ({whose}) |
| `adjust_sug_shape_debit` (pending owner read) | rule | Inside this trade's roll debit limit |
| `adjust_sug_shape_oi` (pending owner read) | rule | New strikes have open interest of {value} or more (your plan's limit) |
| `adjust_sug_shape_spread` (pending owner read) | rule | New strikes have a bid-ask gap of {value}% of the price or less (your plan's limit) |
| `adjust_sug_shape_buyback` (pending owner read) | rule | Picked by the buy-back price in this trade's plan |
| settings registry, choice words of `adjustments.suggestion_order` (pending owner read) | Preferences | As listed today; Cost or credit; Worse-side maximum loss; P&L at your smaller Compare move; Maximum profit |
| settings registry, `adjustments.suggestion_order` (pending owner read) | Preferences | Which figure orders the Suggested for you cards. As listed today: the app's fixed list. The table below the cards keeps its own order. |

## Explanation labels

| Table | Labels |
|---|---|
| input | underlying level; underlying move (points); underlying move (%); distance to the nearest short strike (points); distance to the nearest breakeven (points); net premium (Rs); live P&L (Rs); P&L as % of max profit; loss as % of max loss; days to expiry; time of day (minutes after midnight IST); implied volatility; IV percentile; delta; gamma; theta; vega |
| op | at or above; above; at or below; below |
| action | alert only; alert and prepare orders for your review |
| follow_up | Alert generated; Order prepared; Confirmation required; Executed; Broker reported; Reconciliation succeeded |
| direction | at or above; at or below |
| measure | implied volatility; IV percentile |
| choice | Complete Strategy; Retry Failed Leg; Review Manually; Close Partial Strategy |
| step | Establish protection; Establish short positions; Legs with no protection relation |
| builder | Original suggested setup; User modified strike; User changed quantity; User added leg; User removed leg; User changed expiry; Setup changed to alternative; User restored an earlier configuration; User undid the last change |
| scenario_view | At Expiry; Estimated Now (estimate) |
| health | Healthy; Watch; Adjustment opportunity; Exit condition reached |
| exit_name (pending owner read) | Stop loss (% of max loss); Stop loss (% of margin); Stop loss (times the credit); Stop loss in rupees; Profit target (%); Profit target in rupees; Time exit; Index exit; Leg stop; An exit of the plan |
| column | Leg; Action; Instrument; Expiry; Strike; Quantity; Entry Price; LTP; Entry Value; Current Value; Unrealized P&L; P&L %; IV; Delta; Gamma; Theta; Vega; Lower Breakeven; Upper Breakeven; Status |
| table_reason | not applicable; not available; no LTP for this leg; entry value is zero; no implied volatility for this leg; a futures leg has no strike; a futures leg has no implied volatility; no scenario view is available; no status was given for this leg; not every leg has an LTP; max loss is exact only for a single-expiry strategy; max loss is unlimited; max loss before charges is zero (issue #951, ADR-337 proposed, pending owner read); not every leg has an implied volatility; a premium and a futures notional cannot be added; no lower breakeven; no upper breakeven; no strategy health was given |

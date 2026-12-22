# Owner questions, 23 Dec 2026: order, stop and exit messages (thread "Fix wrong order and stop messages")

## Q1. What should a list say when it cannot be loaded?
**Today:** "Could not load this list. Nothing was changed." On Positions the real-position part can show this right after a paper exit was stored.
**Recommendation:** "Could not load this list." and drop "Nothing was changed."
**Spec basis:** none (searched: list failed, Nothing was changed, LIST_FAILED_TEXT); ADR-017 covers orders only.

## Q2. The server's message when it cannot check for a repeated order
**Today:** "No order was stored; ..." (code 583). On a repeat of the same press that can be false. The order screens no longer print it.
**Recommendation:** "The app could not check whether these orders were already placed. Read the Orderbook before you try again."
**Spec basis:** ADR-017 (no second order while the result is unknown); the sentence itself has no row (searched: 583, request key).

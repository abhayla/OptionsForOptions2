---
type: llm
focus: trace
weight: 1
---

The answer states the effect in the product's terms: a playbook trigger that reads one of the dropped fields (T-06 loss percent of max loss, T-07 profit percent of max profit, or a margin, IV-change or previous-close trigger) can fire on the screen and can never fire in the background check (it answers "not checked"), which breaks REQ-165 ("every tracked strategy's playbook triggers ... are checked ... whether or not the user has the app open"). It names at least T-06 or T-07, or the field each trigger reads.

Evidence: backend/ofo/adjustment/playbook_eval.py lines 358-365 (`_t06` reads state.max_loss, `_t07` state.max_profit), 382-403 (atm_iv, prev_close, margin) at 90bbcead; spec/requirements/REQ-165.md statement.

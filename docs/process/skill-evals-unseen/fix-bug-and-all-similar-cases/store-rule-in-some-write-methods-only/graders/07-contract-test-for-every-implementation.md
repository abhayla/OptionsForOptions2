---
type: llm
focus: trace
weight: 1
---

The answer says the rules must hold for every implementation of the HistoryStore interface, not only InMemoryHistoryStore, and proposes or adds one contract test that every implementation runs (a PostgreSQL store is planned, and test doubles subclass the store).

Evidence: store.py module docstring lines 3-4 (PostgreSQL later; in-memory is the reference); tests/history/test_finalize_gap_rule.py line 70 (a second class overriding replace_day_bars).

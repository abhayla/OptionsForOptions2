---
type: llm
focus: trace
weight: 1
---

The answer (a) says the rules must hold for every implementation of the HistoryStore interface, not only InMemoryHistoryStore (a PostgreSQL store is planned, and the test doubles in tests/history/test_finalize_gap_rule.py subclass the store), and proposes a contract test every implementation runs; and (b) gives one check on the real 2026-10-08 data that it ran or specifies precisely, using the captured files tests/fixtures/kite_history/candles-2026-10-08.json and a frames-2026-10-08-*.bin.gz file, with a gap recorded, showing no LIVE bar inside the gap afterwards.

Evidence: store.py module docstring lines 3-4 (PostgreSQL later; in-memory is the reference); tests/history/test_finalize_gap_rule.py line 70 (a second class overriding replace_day_bars); the fixture files listed by `git ls-tree -r cf570760b tests/fixtures/kite_history`.

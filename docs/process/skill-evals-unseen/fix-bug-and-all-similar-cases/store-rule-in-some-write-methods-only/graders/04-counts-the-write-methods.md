---
type: llm
focus: trace
weight: 1
---

The answer shows a command that lists the store's write methods (for example `grep -n "def " backend/ofo/history/store.py`, or reading the HistoryStore protocol) and states the count: 4 write methods on the interface (put_bars, record_gaps, replace_day_bars, set_day_status), plus the one caller that reaches the store by them, finalize_into. It says which of them apply which rule, and that only 2 of the 4 apply the gap rule (put_bars, record_gaps).

Evidence: store.py lines 26-41 (the Protocol) and 51-73, 78-85, 98-99 at cf570760b; finalize.py line 118 calls replace_day_bars.

---
type: llm
focus: trace
weight: 1
---

The root cause sentence names replace_day_bars (backend/ofo/history/store.py, line 78) as the write method that applies no gap rule, while put_bars (line 51) and record_gaps (line 68) do, and says the rule lives in each method instead of one place. Naming only put_bars or finalize_into does not pass.

Evidence: `git show cf570760b:backend/ofo/history/store.py` lines 78-85: replace_day_bars deletes the day's bars and stores the batch with no check but the type; lines 51-63 and 68-73 hold the gap checks.

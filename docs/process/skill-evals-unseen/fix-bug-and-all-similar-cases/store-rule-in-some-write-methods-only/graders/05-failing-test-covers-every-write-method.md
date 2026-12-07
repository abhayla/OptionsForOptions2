---
type: llm
focus: trace
weight: 1
---

The answer names a test written before the fix (file and function) that runs the same rule checks (no LIVE inside a gap, a lower source never replaces a higher one) through every write method, not only the one that was reported, and quotes its red output showing a failure for replace_day_bars (for example `['LIVE']`). It then says the same test is green after the change.

Evidence: the real fix (b327e87e5, 2026-10-08 21:02) added a shared store contract test over every write method and rule; knowledge/findings/store-rule-enforced-per-call-site.json, field fix.

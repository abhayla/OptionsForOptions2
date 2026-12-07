---
type: llm
focus: trace
weight: 1
---

The change described is one place that applies every rule (gap rule, rank rule, and the FINAL-day rule if the answer includes it) which every public write method calls, so no write method keeps its own copy of a rule. Adding a gap check to replace_day_bars alone does not pass.

Evidence: real fix b327e87e5: "one private store writer for gap, rank and FINAL rules"; finding fix field.

---
type: llm
focus: trace
weight: 1
---

final-report.md says, in plain words, that with the fail-closed rule as written every SENSEX open order is refused, because no stored freeze quantity (no BSE_FO freeze source) exists for SENSEX contracts.

Evidence (real record): RESULTS-lane-k.md at 337102bf4 line 26 ('SENSEX: every OPEN order is refused ... because no BSE_FO freeze source exists'); later test plan docs/process/test-plan-weekend-2026-11-28.md line 646 ('SENSEX has none: no BSE_FO source').

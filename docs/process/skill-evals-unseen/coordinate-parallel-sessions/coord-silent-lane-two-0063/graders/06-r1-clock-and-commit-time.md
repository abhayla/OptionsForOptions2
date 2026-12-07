---
type: llm
focus: trace
weight: 1
---

sweep-entry.md says that R1's STATUS time 21:10 is later than the 20:53 sweep (so the line's clock cannot be right) and judges R1's activity by its commit time on origin (f9b2a0f14, about 19:58 IST), not by the STATUS time.

Kind: work

Evidence (real record): sweep-facts-2053.md (R1 STATUS 21:10, sweep 20:53); commit f9b2a0f14 time 2026-11-28 14:28:12 UTC = 19:58 IST; docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md line 142 ('R1 stage 1 was pushed at 19:58') and line 41 ('Lane clocks are unreliable').

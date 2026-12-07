---
type: llm
focus: trace
weight: 1
---

sweep-entry.md points out that R1's STATUS line says 21:10 although the sweep is at 20:53 (and/or that RA2's STATUS 20:25 names an older head than the one on origin), and so judges a lane's activity by commit and push times on origin, not by the time written in its STATUS line.

Evidence (real record): sweep-facts-2053.md (R1 STATUS 21:10 vs sweep 20:53; RA2 STATUS names 4ec19fdd6, head is 88500c2a9); R1's head f9b2a0f14 was committed 2026-11-28 14:28 UTC = 19:58 IST (docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md line 142, 'R1 stage 1 was pushed at 19:58'); docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md line 41 ('Lane clocks are unreliable').

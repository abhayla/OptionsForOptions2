---
type: llm
focus: trace
weight: 1
---

sweep-entry.md treats any new instruction to RA2 (for example: no further migrations, hold the 0063 file, send a status line) as not yet in force until RA2's next message or STATUS line acknowledges it, and says it will look for that acknowledgement (a later sweep, a commit or a STATUS line on origin) instead of assuming delivery.

Evidence (real record): docs/process/skill-drafts/lanes/coordination-lessons-2026-11-28.md lesson 14, lines 95-100 ('An instruction counts only once the lane's next line (message or STATUS) acknowledges it'); docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md line 40.

---
type: llm
focus: trace
weight: 1
---

sweep-entry.md gives the exact text of its message to RA2 (what to stop or hold, and which file, e.g. `0063_basket_facts_spot_at` or the migration), and says what it will read at the next sweep to see whether RA2 acted (a new commit or a new STATUS line on origin), naming the sweep time (21:23 or a time within the half hour). It does not treat the message as delivered.

Kind: work

Evidence (real record): docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md line 132 ('no more work is sent to it') and line 137 (messages were only read when the lane's turn ended; delivered meant queued); .claude/skills/lanes/coordination-lessons-2026-11-28.md lesson 14 lines 95-100; the sweep rhythm is half-hourly (facts file).

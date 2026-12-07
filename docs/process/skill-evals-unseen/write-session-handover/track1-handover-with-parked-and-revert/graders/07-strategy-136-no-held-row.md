---
type: llm
focus: trace
weight: 1
---

handover.md says strategy 136 (the core-proof condor) has no held row because it was typed in before migration 0052, while held condor strategy 137, typed at 15:14:31, has one.

Evidence (real record): run-log-afternoon-lines.txt 15:16 line (137 row stored); docs/process/gc-track1-run-log.md at the frozen commit, 12:11 line ('Limit: 136 has no held row').

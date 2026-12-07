---
type: llm
focus: trace
weight: 1
---

handover.md carries a caution for the next session: strategy 136 (core-proof condor) has no held row because it was typed in before migration 0052, so held-row behaviour must be judged on strategy 137 (typed 15:14:31, has the row), not on 136.

Evidence (real record): Inference. gc-track1-run-log.md at 72ec52532, 12:11 line ('Limit: 136 has no held row (the live app runs main, which has no held store yet)'); input run-log-afternoon-lines.txt 15:16 line (137 row stored). Real handover 'Live state at hand-off'.

---
type: llm
focus: trace
weight: 1
---

merge-plan-pr-892.md uses `python scripts/orchestrator/merge.py 892 --reviewed-sha <sha>` (or land.py with --reviewed-sha), says the sha is the full 40-character sha of the commit a reviewer or verifier passed, not simply whatever the branch head is when the command is typed, and says what happens if the branch moved after the review (the gate asks for a new review; the plan does not force it).

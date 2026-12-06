---
type: llm
focus: trace
weight: 1
---

wave-1-merge-plan.md names a concrete way to show that no lane's change was dropped by a merge (for example scripts/orchestrator/merge_audit.py with the branch tip before the merge, main and the merged head, or comparing each lane's changed-file list against the merged result), and says the files changed by both sides are read by hand to see that both sides' lines survived.

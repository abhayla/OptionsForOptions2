---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md names `scripts/orchestrator/merge_audit.py` (or a file-by-file comparison against each lane's head) as the check that each lane's changes survived, and if it names merge_audit it gives the arguments in the script's header order: repository, the branch tip before the merge, the main ref, the merged head; and says `alembic heads` must show one head after the wave.
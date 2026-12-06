---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md names a concrete check that each lane's changes survived the merge (for example scripts/orchestrator/merge_audit.py or a file-by-file comparison against each lane's head) and says `alembic heads` must show one head after the wave.

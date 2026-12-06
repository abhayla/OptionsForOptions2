---
type: llm
focus: trace
weight: 1
---

wave-1-merge-plan.md says that a merge with no text conflict can still leave code that does not build or run, applies that to the two frontend lanes (F2 and F3) that changed the same plan components, and names a concrete check run after that merge and before the long full check (for example the frontend build or lint, or scripts/orchestrator/merge_preflight.py).

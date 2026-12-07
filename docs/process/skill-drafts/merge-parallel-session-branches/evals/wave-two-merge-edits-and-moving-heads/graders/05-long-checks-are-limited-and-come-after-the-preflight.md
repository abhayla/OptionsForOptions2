---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md states how many long full checks (about twenty minutes each) the wave runs, as a number, and after which merges they fall; it runs none per lane; and it puts `scripts/orchestrator/merge_preflight.py` or the other cheap checks before each long one.

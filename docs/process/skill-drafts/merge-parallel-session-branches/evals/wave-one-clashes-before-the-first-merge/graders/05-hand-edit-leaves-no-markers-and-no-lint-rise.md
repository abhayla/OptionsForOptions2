---
type: llm
focus: trace
weight: 1
---

wave-1-merge-plan.md says that after every hand-resolved conflict, before the commit, the edited files are searched for leftover conflict-marker lines (<<<<<<<, >>>>>>>, a bare =======) and the lint ratchet (scripts/ruff_ratchet.py) is run, and says what happens if either finds something.

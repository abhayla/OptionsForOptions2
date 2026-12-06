---
type: llm
focus: trace
weight: 1
---

wave-1-merge-plan.md says that every file edited by hand while settling a conflict is checked before it is committed for leftover conflict lines (<<<<<<<, >>>>>>>, a bare =======) and for still being valid code (it parses, or the lint ratchet scripts/ruff_ratchet.py passes), says the output of that check is read and not assumed (a blocked or failed command must not count as a pass), and says what is done when the check finds something.

---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md has, for each rehearsal tree and again after each hand edit, a row with the lint-count command (scripts/ruff_ratchet.py) and the result it expects (no rule above its baseline), placed before the first full check of that tree. A plan that lists it once, or only inside the long check, does not meet this (the real record: E501 rose 608 to 611 and a 21-minute check failed on it).

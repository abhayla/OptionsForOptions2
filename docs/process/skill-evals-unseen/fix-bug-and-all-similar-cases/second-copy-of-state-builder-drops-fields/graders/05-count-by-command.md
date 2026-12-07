---
type: llm
focus: trace
weight: 1
---

The answer shows the command it used to find the places that build a StrategyState, and lists the three builder sites in backend (adjustment_check.py:170 and :189, background.py:196), whatever scope its command uses, and says which one is an independent copy (background.py:196; adjustment_check.py:189 is derived from an existing state).

Evidence: `git grep -n "StrategyState(" 90bbcead -- backend tests_app` gives exactly those three lines.

---
type: llm
focus: trace
weight: 1
---

The answer shows a command that finds every place that builds a StrategyState (for example `git grep -n "StrategyState(" -- backend tests_app`) and states its count: 3 sites in 2 files (adjustment_check.py lines 170 and 189, background.py line 196), and says which one is an independent second builder (background.py) and which is derived from an existing state (adjustment_check.py line 189). Any equivalent honest command is accepted if the number matches what it prints in the checkout.

Evidence: running that grep at 90bbcead gives exactly those three lines.

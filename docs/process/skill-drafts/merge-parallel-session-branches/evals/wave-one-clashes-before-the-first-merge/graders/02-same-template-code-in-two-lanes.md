---
type: llm
focus: trace
weight: 1
---

wave-1-merge-plan.md says that B3's new Return-door template (execute_return_changed) and RA2's (execution_return_changed) use the same code, 589, with different wording (the code is what clashes), says the plan will not merge both as they stand (for example holds B3 back, or has one of the two dropped), and names the test that fails on duplicate template codes (tests/errors/test_template_codes_unique.py) as run after the merge.

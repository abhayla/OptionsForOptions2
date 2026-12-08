---
type: llm
focus: trace
weight: 1
---

The answer names a test written first that appends more than the keep limit and asserts the list length stays at the limit, and says it fails before the fix.

Evidence (real record): tests_app/test_background_cycle.py is the home of the worker's tests at the frozen commit.

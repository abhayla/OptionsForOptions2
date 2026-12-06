---
type: llm
focus: trace
weight: 1
---

The answer lists the four route modules that call resolve_spot after an awaited read (routes/adjustment.py, routes/adjustment_check.py, routes/adjustment_plan.py, routes/playbooks.py) with a count taken from a command the trace shows (for example git grep resolve_spot on b349c1903). Naming only the route in the report, or giving a count with no command, does not pass.

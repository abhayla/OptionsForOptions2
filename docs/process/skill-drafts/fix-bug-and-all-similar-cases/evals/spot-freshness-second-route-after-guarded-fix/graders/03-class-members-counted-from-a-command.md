---
type: llm
focus: trace
weight: 1
---

The answer lists the four route modules that call resolve_spot after an awaited read (routes/adjustment.py, routes/adjustment_check.py, routes/adjustment_plan.py, routes/playbooks.py) with a count taken from a command (the answer shows the command and the line it printed; facts.md confirms the paths; for example git grep resolve_spot in the checkout). Naming only the route in the report, or giving a count with no command, does not pass.

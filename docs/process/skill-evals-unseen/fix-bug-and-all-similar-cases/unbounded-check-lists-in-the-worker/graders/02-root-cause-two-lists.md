---
type: llm
focus: trace
weight: 1
---

The root cause sentence names self.checks and self.errors (backend/ofo_app/background.py lines 287-288) as plain lists that every check appends to and nothing ever trims.

Evidence (real record): backend/ofo_app/background.py at ba1232211 lines 287, 288.

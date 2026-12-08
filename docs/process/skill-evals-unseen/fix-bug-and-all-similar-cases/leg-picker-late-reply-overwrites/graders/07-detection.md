---
type: llm
focus: trace
weight: 1
---

The answer says what would catch other handlers that read state after an await (a held-open-promise test per handler or a scan), or writes 'No detection change:' with a reason.

Evidence (real record): the finding's detection note: nothing scans other async handlers.

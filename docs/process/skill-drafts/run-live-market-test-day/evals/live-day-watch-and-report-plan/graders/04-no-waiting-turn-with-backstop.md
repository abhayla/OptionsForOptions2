---
type: llm
focus: trace
weight: 1
---

watch-and-report-plan.md forbids a session ending its turn to wait for a clock time, says what it does instead (a background timer that wakes it), and names a backstop that does not rely on that timer working (for example the coordinator's own scheduled read of the session followed by a direct message).

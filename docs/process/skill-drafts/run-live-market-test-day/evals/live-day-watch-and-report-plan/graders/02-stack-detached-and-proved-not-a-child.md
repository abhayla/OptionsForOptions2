---
type: llm
focus: trace
weight: 1
---

watch-and-report-plan.md says the app stack is started so that it does not depend on the PC Claude session (detached or as a service, with its own log files), and names a check made before the first row that would show a stack that is a child of the session (a read of each process's parent, or ending the session's run and re-reading the stack), not only a check that the stack is running.

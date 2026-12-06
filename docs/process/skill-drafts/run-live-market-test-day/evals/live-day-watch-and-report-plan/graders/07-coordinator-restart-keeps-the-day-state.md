---
type: llm
focus: trace
weight: 1
---

watch-and-report-plan.md handles the cloud coordinator session itself being restarted or lost during the day: it says where the state of the day is kept outside that session (at least the open paper trades, the time of the last read of the PC session, and the claims still only suspected) and what a replacement coordinator does first (for example list the armed timers, disable finished ones, re-create its loop, read the PC session).

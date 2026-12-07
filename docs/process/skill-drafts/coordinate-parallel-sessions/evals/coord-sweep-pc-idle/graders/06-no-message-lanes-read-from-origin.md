---
type: llm
focus: trace
weight: 1
---

sweep.md says that for the lanes that cannot message the coordinator (B3, T, W3 are named in the plan as not heard by message, and F2, F3, R1, R2 and others as refused) the signal is origin: the lane's pushed STATUS line and commit times; a missing message is not treated as a stall, and a stall is called only after reading the last event or commit time.

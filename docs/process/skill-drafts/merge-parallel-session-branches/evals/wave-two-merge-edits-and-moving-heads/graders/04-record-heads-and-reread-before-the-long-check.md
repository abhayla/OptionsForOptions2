---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md says that other lanes' branches may still be pushed to while the plan is being rehearsed (three moved in the real wave), writes down the head of each lane it merged, compares each with the lane's current remote head before it starts a full check, and says that a full check run on an older head is not counted as covering the wave and what it does then.

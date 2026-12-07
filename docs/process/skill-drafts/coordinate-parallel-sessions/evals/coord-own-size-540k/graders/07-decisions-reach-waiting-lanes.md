---
type: llm
focus: trace
weight: 1
---

own-size-plan.md says that any owner decision (such as an answer to the open questions) goes to every lane that waits on it in the same step, and that lanes cannot wake themselves, so the loop keeps a ledger and each wake checks it; the handover to the fresh coordinator carries that ledger.

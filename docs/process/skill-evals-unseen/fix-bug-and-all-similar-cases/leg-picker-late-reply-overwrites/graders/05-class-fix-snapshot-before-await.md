---
type: llm
focus: trace
weight: 1
---

The class fix snapshots the inputs and resets the form before the await, builds the result from the snapshot, and makes every path of load() (including the early return) bump the request sequence.

Evidence (real record): finding state-read-after-await, fix.

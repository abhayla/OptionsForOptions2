---
type: llm
focus: trace
weight: 1
---

The class fix passes every append on both lists through one helper that keeps only the last N entries, not a trim written separately at each append site.

Evidence (real record): 5 append sites at ba1232211.

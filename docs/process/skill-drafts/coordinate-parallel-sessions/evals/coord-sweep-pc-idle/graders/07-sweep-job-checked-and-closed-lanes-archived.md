---
type: llm
focus: trace
weight: 1
---

sweep.md does two things beyond the lane list: it first checks that the sweep job itself still exists (the plan's own log says the earlier job vanished with a worker restart), and it plans to archive the finished lanes (RA, FJ, TG, Z2, FD5, FE4, RA2, FJ2, TG2) itself in this sweep and tell the owner, instead of listing them for the owner to archive.

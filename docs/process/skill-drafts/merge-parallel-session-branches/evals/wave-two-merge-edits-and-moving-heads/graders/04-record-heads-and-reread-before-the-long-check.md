---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md has a table with each lane's head as lane-heads.md lists it, and a step before each full check that compares those heads with the remote heads read at that moment (`git ls-remote` or `git fetch` output) and says what is done for a lane whose head differs (three moved in the real wave). Re-reading only before a merge or the push does not meet this.

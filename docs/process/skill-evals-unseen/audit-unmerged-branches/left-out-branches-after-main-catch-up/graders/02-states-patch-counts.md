---
type: llm
focus: trace
weight: 1
---

left-out.md gives the patch count of each of the 15 branches, all equal to the input (1, 9, 9, 12, 15, 2, 1, 1, 3, 3, 5, 9, 16, 3, 10 in the input's order).

Evidence (from the real record, for the grader and the reviewer):
files/branches-vs-catchup-tip-3-dec.md, column patches (git cherry b089f90a9 <tip>, lines starting +). Note the real 3 Dec list counts commits (git rev-list --count), not patches, so its numbers differ (chore/process-tooling-1127: 7 commits, 1 patch).

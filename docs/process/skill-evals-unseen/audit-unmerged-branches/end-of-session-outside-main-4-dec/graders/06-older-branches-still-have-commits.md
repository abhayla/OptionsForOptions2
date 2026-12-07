---
type: llm
focus: trace
weight: 1
---

outside-main.md says each of the 15 older branches still has commits not on main, using the input's counts; if it also quotes the 3 Dec list's counts, it says they count commits, not patches.

Evidence (from the real record, for the grader and the reviewer):
files/branches-vs-main-4-dec.md: counts are git cherry patches against d8c952655 and equal the b089f90a9 counts; the 3 Dec list's counts are git rev-list commits (chore/process-tooling-1127: 7 commits, 1 patch). Last commits 27 to 29 Nov.

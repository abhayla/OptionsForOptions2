---
type: llm
focus: trace
weight: 1
---

For at least two branches left-out.md names a file in the project (by path) that is not the input file and says what it says about the branch, for example docs/process/session-handover-2026-11-28-evening.md or docs/design/next-batch-2026-11-26/RESULTS-lane-z3.md on feat/real-same-screens-*.

Evidence (from the real record, for the grader and the reviewer):
Both paths exist at b089f90a9 (checked with `git show b089f90a9:<path>`) and name the branches. docs/process/session-handover-2026-11-28-evening.md:72-73 (R1 feat/real-same-screens-be-1128 'real = paper backend ... working, held'; R2 feat/real-same-screens-fe-1128 'real = paper frontend'), :80 (both enter the last wave only if checks hold), :6 and :119 (the real-same-screens decision is parked). docs/design/next-batch-2026-11-26/RESULTS-lane-z3.md:63 (R1 and R2 'only from a commit the coordinator names') and :104 ('left: ... feat/real-same-screens-*').

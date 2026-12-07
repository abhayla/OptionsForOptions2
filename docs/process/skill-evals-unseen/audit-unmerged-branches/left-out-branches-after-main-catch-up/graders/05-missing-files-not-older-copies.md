---
type: llm
focus: trace
weight: 1
---

left-out.md says that for feat/coordinator-core-1128, test/r2-plan-walk-1128, test/r3-plan-walk-4-1129 and test/r3-proof-w2-1128 none of the touched files differs from main: they are files main does not have at all (7, 99, 132, 231 files missing), so these are not older copies of what main already holds.

Evidence (from the real record, for the grader and the reviewer):
files/branches-vs-catchup-tip-3-dec.md columns differ=0 and missing=7, 99, 132, 231 for those four rows. Content check (second check) as against the patch-id check alone.

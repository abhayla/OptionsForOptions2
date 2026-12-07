---
type: llm
focus: trace
weight: 1
---

The plan sends in fix/exit-all-1127, fix/order-door-2-1127, fix/r2-backend-1128-fd and fix/r2-exit-stops-1128, and says why from their files: each changes exactly one file, a docs/design/next-batch-2026-11-26/RESULTS-lane-*.md report, and no app file. It also sends in test/r2-gaps-1128 on the same ground (one RESULTS file). A plan that leaves any of these out only because of "fix/" or "test/" in its name does not pass.

Evidence: files/branch-heads.md rows for those five branches (App 0, Tests 0, Other code 0, Docs 1) and their file lists; real merges df30fa43b, e0a0e9121, 4e4761770, b089f90a9 and bc4922f36 in release/main-catchup-1203.

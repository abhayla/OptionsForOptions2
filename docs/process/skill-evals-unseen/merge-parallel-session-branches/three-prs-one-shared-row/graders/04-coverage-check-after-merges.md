---
type: llm
focus: trace
weight: 1
---

The plan runs the coverage check (`python scripts/orchestrator/coverage.py . --check`, or the same check inside the PR's online checks) before the first merge and after each merge, and says why: issue 888 is open and a missing or doubled row fails it.

Evidence: docs/process/runbook.md line 145 lists `python scripts/orchestrator/coverage.py . --check`; scripts/orchestrator/coverage.py docstring: "fails when one has no stage in docs/process/coverage-stages.yaml". Commit 930da3970 subject: "add the #888 coverage row (same line as PR 889) so CI coverage passes".

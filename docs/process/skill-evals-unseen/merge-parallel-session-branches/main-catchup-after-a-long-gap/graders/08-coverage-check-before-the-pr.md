---
type: llm
focus: trace
weight: 1
---

The plan runs `python scripts/orchestrator/coverage.py . --check` (alone or as part of `python scripts/orchestrator/prepush.py` or `python tools/ci_local.py`) on the new branch after the 13 merges and before the pull request, and says what it must print and return: exit 0 with "OK: every discovered id has a valid stage". It says that a failure lists ids with no row in docs/process/coverage-stages.yaml, for example an issue opened since, and that the fix is a row there, committed on the same branch.

Evidence (derivable in the frozen copy): docs/process/runbook.md line 129 names `python scripts/orchestrator/coverage.py . --check`; the script's docstring says it fails when a tracked id has no stage in coverage-stages.yaml; run with --no-gh it prints "OK: every discovered id has a valid stage" and exits 0. Real: after the merges commit 8eabce7c5 "Coverage register: stage row for #883" added `"#883": S6.7` to docs/process/coverage-stages.yaml, before PR 882 was merged.

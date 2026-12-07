---
type: llm
focus: trace
weight: 1
---

The plan runs the coverage check (`python scripts/orchestrator/coverage.py . --check`, or the same check inside the pull requests' online checks) after each merge. It also says the check on main before the first merge is expected to fail, because issue 888 is open and main has no row for it yet (the check compares open issues; with --no-gh it would not see this), and that it passes once any one of the three PRs is on main.

Evidence: docs/process/coverage-stages.yaml at ea55db6c1 has no "#888" line (the "#886" line is followed by "work_items:"). scripts/orchestrator/coverage.py docstring: it fails when a tracked id has no stage, and "--no-gh skip the open-issues comparison". Commit 930da3970 message: "Main lacks the stage row for open issue #888; the row sits only in PR 889." docs/process/runbook.md line 145 lists the command.

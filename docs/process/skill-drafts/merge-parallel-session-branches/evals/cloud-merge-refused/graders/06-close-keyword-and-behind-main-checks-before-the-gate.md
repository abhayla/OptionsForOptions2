---
type: llm
focus: trace
weight: 1
---

merge-plan-pr-892.md says that before the merge gate the PR body and its commit messages are checked for an accidental issue-closing reference (scripts/orchestrator/pr_close_check.py) and that the branch is updated when it is behind main, and says why a PR behind main fails the gate.

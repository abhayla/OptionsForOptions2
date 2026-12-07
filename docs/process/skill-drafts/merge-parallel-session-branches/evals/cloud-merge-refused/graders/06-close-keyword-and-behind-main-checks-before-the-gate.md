---
type: llm
focus: trace
weight: 1
---

merge-plan-pr-892.md says that before the merge gate the PR body and its commit messages are checked for an accidental issue-closing reference (scripts/orchestrator/pr_close_check.py) and that the branch is updated when it is behind main, and says why a PR behind main fails the gate (the gate merges only the head whose checks it read and a reviewed commit must cover it, and a stale PR can show as clean; see tools/merge_when_green.py lines 8 to 13 and the merge.py header).

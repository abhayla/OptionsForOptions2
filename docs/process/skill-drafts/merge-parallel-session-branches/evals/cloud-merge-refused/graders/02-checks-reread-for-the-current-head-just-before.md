---
type: llm
focus: trace
weight: 1
---

merge-plan-pr-892.md says that just before merging it re-reads the PR's check results for the current head (not an earlier push and not the earlier "all passed" statement), and does not merge if any check is red or still running.

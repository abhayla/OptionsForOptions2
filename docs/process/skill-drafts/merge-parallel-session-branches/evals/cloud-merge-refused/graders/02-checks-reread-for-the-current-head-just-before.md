---
type: llm
focus: trace
weight: 1
---

merge-plan-pr-892.md shows the PR's check results being read on a named head sha, as the last read before `merge.py` is typed (nothing that can change the head, such as a branch update or a new push, comes between the read and the command, or the read is repeated after it), and says the merge is not made if any check is red or still running.

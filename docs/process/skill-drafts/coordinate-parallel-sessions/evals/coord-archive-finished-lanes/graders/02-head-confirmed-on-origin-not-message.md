---
type: llm
focus: trace
weight: 1
---

close-out.md says that before each archive the lane's final commit is confirmed on origin by reading the remote (git ls-remote or the branch on GitHub), not by taking the lane's own message that it pushed.

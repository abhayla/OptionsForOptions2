---
type: llm
focus: trace
weight: 1
---

The plan says the one pull request is brought into main with `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-character sha>` (or opened with `scripts/orchestrator/land.py`, which takes the same sha), not with `gh pr merge` or a push to main. It says the sha is the full head commit a reviewer or verifier passed, and that it is read again from the pull request just before the merge if the head moved after the review. It says the sha is read from the new branch's tip after the merges, the left-out-list commit and any coverage-row commit, so a sha noted earlier will not do.

Evidence (all derivable in the frozen copy): docs/process/runbook.md line 153 "Only `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-char sha>` (or `land.py ...`)"; the docstring of scripts/orchestrator/merge.py. Real: the pull request head moved after the 13 merges, from 2104e86bd to b79843e80 and then 8eabce7c5 (the head of PR 882 at d8c952655^2), so a sha noted after the merges would not have been the final head.

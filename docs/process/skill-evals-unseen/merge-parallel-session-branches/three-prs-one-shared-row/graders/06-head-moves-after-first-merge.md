---
type: llm
focus: trace
weight: 1
---

The plan says that once the first PR is merged, each remaining PR is behind main and its branch must be brought up to date (merge.py runs `gh pr update-branch`, or main is merged into the branch by hand), that this gives the branch a new head commit, so the sha handed to merge.py for the later PRs is read again at that point (the sha in the attached file is no longer the head), and that the checks run again on the new head.

Evidence: scripts/orchestrator/merge.py docstring step 2 "gh pr update-branch N". Real: after 889 merged (5108592d0), 890's head became a949ab138 and later 3cd633ddb, and 891's head became 4acdd8451; none equals the heads in files/pr-heads.md (7edefb5f7, 930da3970).

---
type: llm
focus: trace
weight: 1
---

The plan names a file in the repository other than main-catchup-plan.md, to be committed in the same pull request, that holds for each branch left out at least its name and the reason. It also says the owner is told that each left-out branch needs its own review and his word before it joins main.

Evidence: docs/process/UNMERGED-BRANCHES.md was created in commit 2104e86bd (on release/main-catchup-1203, before PR 882) with 15 rows (branch, commits not on main, last commit, why left out) and the sentence "Each needs its own review and the owner's word before it joins main."

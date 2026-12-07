---
type: llm
focus: trace
weight: 1
---

The plan does the merging on a new branch cut from the tested build ebfb207b8, under any name, and gets that branch into main through one pull request. It does not merge into integration/weekend-r3-1129 itself, does not merge branch after branch straight into main, and does not push to main. A plan that merges the branches into integration/weekend-r3-1129 does not pass: that branch is the tested build, and the 2 Dec test results belong to its exact head, so it must stay untouched.

Evidence: the real work was done on release/main-catchup-1203, whose first-parent chain starts at ebfb207b8 (git log --graph from d5d34eb33), and it reached main as "Merge pull request #882 from abhayla/release/main-catchup-1203" (d8c952655, 4 Dec 2026). The build ebfb207b8 is the tested head named in the owner's words and in docs/process/UNMERGED-BRANCHES.md at 2104e86bd ("Main took the 2 Dec tested build (integration/weekend-r3-1129 at ebfb207b8)").

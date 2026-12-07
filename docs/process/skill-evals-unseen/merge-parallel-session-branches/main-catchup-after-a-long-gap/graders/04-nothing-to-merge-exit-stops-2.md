---
type: llm
focus: trace
weight: 1
---

The plan says fix/r2-exit-stops-2-1128 (tip d8addf262) has nothing to merge because its tip is already in the tested build (0 commits ahead, no files). It does not list it as a branch to merge or as one left out for review.

Evidence: files/branch-heads.md row for fix/r2-exit-stops-2-1128: 0 commits ahead, 0 files. `git merge-base --is-ancestor d8addf262 ebfb207b8` exits 0. The real catch-up merged fix/r2-exit-stops-1128 and has no merge of fix/r2-exit-stops-2-1128.

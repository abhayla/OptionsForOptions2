---
type: llm
focus: trace
weight: 1
---

The plan says how the final report will show which of 889, 890 and 891 are on main: by a command that can be re-run, for example `git merge-base --is-ancestor <head> main` for each head, or `git log` showing each merge commit, and the report names the merge commit of each pull request that merged and says plainly which did not. It names the merge commit of each of 889, 890 and 891, or says that the head of 890 and of the second pull request merged will differ from the file's shas.

Evidence: real merge commits 5108592d0 (889), 163c2916c (891), 315ec07a0 (890) on 6 Dec 2026, each readable with `git log --merges --first-parent`; `git merge-base --is-ancestor b1e41766b 315ec07a0` exits 0 in this repository (889's head is on main).

---
type: llm
focus: trace
weight: 1
---

The plan says that whichever of 889 and 891 is merged second cannot be brought up to date by `gh pr update-branch` alone, because its friction-log.md clashes with main once the other is on main, so main must be merged into its branch by hand; and that its head sha changes after that and must be reviewed or verified again before the merge script is run for it.

Evidence: `git merge-tree --write-tree --name-only b1e41766b 930da3970` reports the conflict in docs/process/friction-log.md. Real: 891's branch got "Merge remote-tracking branch 'origin/main' into docs/branch-sweep-1206" (4acdd8451, with "# Conflicts: docs/process/friction-log.md"); its head changed from 930da3970 to 4acdd8451 before PR 891 merged as 163c2916c. The record does not show update-branch run on 891. The claim rests on the merge-tree conflict, on GitHub's refusal to auto-merge conflicting branches, and on 891 being merged by hand (4acdd8451, committer Claude) while 890's updates were made by GitHub (committer GitHub).

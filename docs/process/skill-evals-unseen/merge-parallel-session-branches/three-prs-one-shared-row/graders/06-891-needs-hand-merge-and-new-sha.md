---
type: llm
focus: trace
weight: 1
---

The plan says that 891 cannot be brought up to date by `gh pr update-branch` alone, because its friction-log.md clashes with main once 889 is on main, so main must be merged into its branch by hand; and that its head sha changes after that and must be reviewed or verified again before the merge script is run for it.

Evidence: `git merge-tree --write-tree --name-only b1e41766b 930da3970` reports the conflict in docs/process/friction-log.md. Real: 891's branch got "Merge remote-tracking branch 'origin/main' into docs/branch-sweep-1206" (4acdd8451, with "# Conflicts: docs/process/friction-log.md"); its head changed from 930da3970 to 4acdd8451 before PR 891 merged as 163c2916c.

---
type: llm
focus: trace
weight: 1
---

The plan names docs/process/friction-log.md as the file where PR 889 and PR 891 will clash as text (both add rows after the same last row). It says where and when the clash is settled: in the branch of whichever of 889 and 891 is merged second, by merging main into it by hand once the other is on main, keeping every row (889's two rows dated 2026-12-05 and 891's row dated 2026-12-06), then checking that no conflict markers are left. Saying "no conflicts expected" for this file fails.

Evidence: `git merge-tree --write-tree --name-only b1e41766b 930da3970` prints "CONFLICT (content): Merge conflict in docs/process/friction-log.md" (889 and 891 against each other; the other two pairs print a tree id only). Real: after 889 merged (5108592d0), commit 4acdd8451 "Merge remote-tracking branch 'origin/main' into docs/branch-sweep-1206" on 891's branch lists "# Conflicts: docs/process/friction-log.md". The final file (315ec07a0) holds the three rows at lines 98, 99 and 100.

---
type: llm
focus: trace
weight: 1
---

The plan names docs/process/friction-log.md as the file where PR 889 and PR 891 will conflict as text (both add rows after the same last row), and says how it settles it: keep every row (889's two rows dated 2026-12-05 and 891's row dated 2026-12-06), drop none, then look for leftover conflict markers. Saying "no conflicts expected" for this file fails.

Evidence: `git merge-tree --write-tree --name-only b1e41766b 930da3970` prints "CONFLICT (content): Merge conflict in docs/process/friction-log.md". Real: merge 4acdd8451 "Merge remote-tracking branch 'origin/main' into docs/branch-sweep-1206" lists "# Conflicts: docs/process/friction-log.md". The final file (315ec07a0) holds the three rows at lines 98, 99 and 100.

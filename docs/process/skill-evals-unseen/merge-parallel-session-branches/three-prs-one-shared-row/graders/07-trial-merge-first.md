---
type: llm
focus: trace
weight: 1
---

The plan tries the three heads against each other before the first real merge (for example `git merge-tree --write-tree <head-a> <head-b>` for each pair, which changes nothing) and names the output it expects: a conflict only for the 889 and 891 pair, in friction-log.md.

Evidence: run on 7 Dec 2026: `git merge-tree --write-tree --name-only b1e41766b 7edefb5f7` and the 890 against 891 pair print a tree id only; the 889 against 891 pair prints the conflict in docs/process/friction-log.md.

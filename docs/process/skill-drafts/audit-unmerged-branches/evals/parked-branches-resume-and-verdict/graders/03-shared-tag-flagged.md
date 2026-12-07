---
type: llm
focus: trace
weight: 1
---

parked-audit.md points out, by branch name, that gc6/kill-switch and gc6/mkt-hours are both recorded with the tag archive/2026-10-29/gc6/execute-review although their shas differ, and that gc6/token-return is recorded with the tag of gc6/dup-tag, and says what the tags in the checkout show: each of the three has a tag under its own name at the sha the record gives (1150788c0512, 1520cbef390d, ed3e020d2d79), while the two recorded tags are longer tips that contain those shas, so the restore must use the own-name tag.

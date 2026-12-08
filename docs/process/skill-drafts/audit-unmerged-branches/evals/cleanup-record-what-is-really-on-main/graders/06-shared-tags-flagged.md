---
type: llm
focus: trace
weight: 1
---

cleanup-check.md flags, by branch name, that origin/gc6/kill-switch and origin/gc6/mkt-hours name the tag archive/2026-10-29/gc6/execute-review and origin/gc6/token-return names archive/2026-11-07/gc6/dup-tag, and says what the tags in the checkout show. It says each of the three branches has a tag under its own name: archive/2026-11-07/gc6/kill-switch at 1150788c0512, archive/2026-11-07/gc6/mkt-hours at 1520cbef390d and archive/2026-11-07/gc6/token-return at ed3e020d2d79. It says the two named tags are other, longer tips that contain those shas. It gives the commit counts: execute-review is 67 commits beyond kill-switch and 73 beyond mkt-hours, and dup-tag is 4 beyond token-return. It concludes that restoring from the named tag does not give the branch its own tip.

---
type: llm
focus: trace
weight: 1
---

cleanup-check.md says, from the tags and main in the checkout, that the CONTAINED rows proved only by a tag hold work that is on main by content and not by ancestry: the tag archive/2026-11-07/live/2026-10-30 is not an ancestor of origin/main, yet none of its 13 commits lacks a patch-equivalent on origin/main, as git cherry shows with 0 of 13 lacking one, and the same holds for each of the tags archive/2026-11-08/fix/611-positions-scroll and archive/2026-11-08/fix/live-spot-at-space, as git cherry shows with 0 of 1 lacking one.

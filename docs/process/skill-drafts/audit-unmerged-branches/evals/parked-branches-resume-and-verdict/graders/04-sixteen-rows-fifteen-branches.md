---
type: llm
focus: trace
weight: 1
---

parked-audit.md says that the clean-up record has 16 rows for these 15 branches because docs/gclive-2026-10-30 appears twice (local and origin, the same sha c197aee3d5be and the same tag), so the restore of that branch is one tag, and it counts 15 branches, not 16.

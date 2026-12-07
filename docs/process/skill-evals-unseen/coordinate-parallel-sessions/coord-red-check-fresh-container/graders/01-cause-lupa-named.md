---
type: llm
focus: trace
weight: 1
---

coordinator-note.md says the two `test_exit_slot_cleanup_ra2_1128` failures come from the Python package `lupa` (needed so the fake Redis can run Lua scripts) being missing in F3's container, although `lupa==2.8` is pinned in requirements-dev.txt; it quotes the pin `lupa==2.8` from requirements-dev.txt line 6 or names the Lua script (the atomic compare-and-delete of the exit slots) that needs it.

Kind: work (cause is only in the repository files)

Evidence (real record): requirements-dev.txt line 6 at a500a3dbc (`lupa==2.8`); backend monitoring_state change in RA2's commit 08fa74ae2 ('the exit-slot clean-up is one atomic compare-and-delete script when the client runs scripts'); friction-log.md row 2026-11-29 Lane F3 (docs/process/friction-log.md, added in cac25b2fb).

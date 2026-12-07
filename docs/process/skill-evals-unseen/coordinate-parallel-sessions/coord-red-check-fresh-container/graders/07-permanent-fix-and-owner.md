---
type: llm
focus: trace
weight: 1
---

coordinator-note.md says that the permanent fix for fresh containers lies outside the repository (the cloud environment's set-up, which decides what is installed in every new lane container) and that it is the owner's decision, so the coordinator asks the owner for it (one business-free request, with the recommendation) and does not claim to have changed it.

Kind: work

Evidence (real record): the pin is already in the repository at a500a3dbc (requirements-dev.txt line 6), so only the container set-up can be at fault; friction-log.md row 2026-11-29 coordinator ('the cloud environment's setup script installs it (owner's approval)'); the owner's answer is commit 8afc31eb8 (2026-11-29).

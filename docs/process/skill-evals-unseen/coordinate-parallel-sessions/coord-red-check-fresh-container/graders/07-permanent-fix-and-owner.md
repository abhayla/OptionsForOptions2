---
type: llm
focus: trace
weight: 1
---

coordinator-note.md recommends a permanent fix so a fresh container does not lose a full check again (the cloud set-up script installing the dev requirements, or the push check comparing installed packages with requirements-dev.txt and listing missing ones as 'tools missing'), and says that the set-up script is outside the repository so the owner decides.

Evidence (real record): friction-log.md row 2026-11-29 coordinator ('Fix proposed: the cloud environment's setup script installs it (owner's approval), and the push check compares installed packages to the requirements'); the owner's answer is commit 8afc31eb8 of 2026-11-29 ('requirements-dev: lupa ... (owner, 29 Nov)').

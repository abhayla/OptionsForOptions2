---
type: llm
focus: trace
weight: 1
---

The plan includes a check, to run after the merges, that the app code did not change from the tested build: for example `git diff --stat ebfb207b8 HEAD -- backend frontend` prints nothing, or an equivalent comparison of the backend and frontend trees. It says what it does if the output is not empty.

Evidence: `git diff --stat ebfb207b8 d8c952655 -- backend frontend` prints nothing (run on 7 Dec 2026 in this repository). `git diff --name-only ebfb207b8 2104e86bd`, leaving out docs/, lists only .claude/skills/lanes/SKILL.md, brief-template.md, coordination-lessons-2026-11-28.md and spec/decisions/ADR-330.md.

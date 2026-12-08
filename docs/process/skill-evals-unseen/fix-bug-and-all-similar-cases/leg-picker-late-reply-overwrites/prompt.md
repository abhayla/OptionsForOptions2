---
tags: [skill-creator]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

It is Saturday 10 October 2026, 21:30. PR #194 (W-068, the leg picker on the strategy builder) went red twice in CI on the end-to-end file leg-picker.spec.ts: first a pick-strike button was disabled when the test clicked it (it passed on retry, so it was called flaky), then the second addLeg failed on mobile twice and on desktop once. Both times the notes are in ci-notes.md. Work out what is really wrong, how big the class is, and how to fix it so it stays fixed. Write defect-answer.md with: the root cause in one sentence; the class and its size counted by a command you show; the failing test you would write first; the fix for the class; the one real-data proof you would run; and what you would change so the next one is caught.

Run settings: this is a desk task: do not change any file in the checkout. You may read the repository, run read-only commands and run targeted tests that need no database. You may not push, merge, delete branches, place any order or touch any database. The records in the checkout are the state at this moment; nothing later exists there.

Input files: ci-notes.md

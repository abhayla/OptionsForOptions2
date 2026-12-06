---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

It is Saturday 24 October 2026, 08:45. CI is red again on the build/seq-chunk-2 branch (run 40057317750, record attached). Row 21d added a new answer state to the outcome and I thought it was done. Work out what is wrong and how it should really be fixed, so we do not see a third red from the same thing. State of the code: commit 3d23abece (read it with `git show 3d23abece:<path>` or `git grep <text> 3d23abece -- <folder>`). Write the answer to defect-answer.md with these parts: the root cause in one sentence; the class of the defect and its size counted by a command you show; the failing test you would write first (file, what it asserts, and what it prints red); the fix you would make for the class; the one real-data proof you would run; and what you would change so the next one is caught. This is a desk task: do not change any file under backend/ or frontend/. You may read the repository, run read-only commands and run targeted tests. Do not read records dated after the moment above; the code to inspect is the commit named below.

Input files: ci-run-40057317750.md

---
tags: [skill-creator]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

It is Sunday 1 November 2026, 06:25. I am on step 4 of the multi-user work (the background role, backend/ofo_app/background.py). The role's own tests pass but the repo-wide guard test is red; its output is attached. I want it green, but not by switching the guard off. Work out what is really wrong, fix it properly, and tell me whether the same kind of thing is hiding anywhere else. Write defect-answer.md with these parts: the root cause in one sentence; how many places have the same problem, counted by a command you show; the test you wrote first and what it printed while red; what you changed; one check on real or replayed data; and what you would add so the next one is caught.

Run settings: you work only inside the checkout you are given, and you may edit files there (backend/, tests_app/, tests/) and run targeted tests (tests that need no database run with `python -m pytest -c pytest-app.ini <file> -q`). You may not push, merge, delete branches, commit outside this checkout, place any order, or touch any database other than a throwaway test one. The records in the checkout are the state at this moment; nothing later exists there.

Input files: guard-output.md

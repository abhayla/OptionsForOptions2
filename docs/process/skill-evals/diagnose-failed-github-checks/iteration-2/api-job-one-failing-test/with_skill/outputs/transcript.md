1. Read run-rules.md, SKILL.md, task.txt.
2. group_failures.py on the log: 1 failing test, 1 file, 0 infra lines.
3. grep summary: line 1096 "1 failed, 8663 passed..."; read lines 940-1010 (assertion line 1000, test line 82).
4. Read the repo test file (newer version with _next_session_day); git log of the file; git show b79843e80 (RCA: fixed NEXT_DAY 2026-12-01).
5. Placed the FATAL lines (2745+) after the summary: not the failure.
6. Searches: grep list_status/pickable/database_now; git grep 2026-12-01; count of fixed dates (526).
7. Contains-check for b79843e80: no release branch visible.
Not done: prepush.py / ci_local.py not read; gh steps 1-3 skipped (log supplied).

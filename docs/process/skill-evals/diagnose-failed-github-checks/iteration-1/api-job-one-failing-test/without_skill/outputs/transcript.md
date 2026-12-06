# Steps
1. grep of the log for error/FAILED/passed: one failure at line 999, summary `1 failed, 8663 passed` (line 1096).
2. Read log lines 960-1009: failing test, `day = LOAD_DAY if today_loaded else NEXT_DAY`, `assert (True is False)`.
3. Read tests_app/test_catalogue_list_carries_over.py in the repo: local version uses `_next_session_day`, unlike the CI copy.
4. `git log` on that file: b79843e80 (4 Dec, refs #883) is the fix; fe4b6700e had `NEXT_DAY = 2026-12-01`.
5. grep of the log: checkout was `refs/remotes/pull/882/merge`.
6. `git branch -a --contains b79843e80 --list '*main*' '*catchup*'`: only remotes/origin/main.
Two compound shell commands were refused by the sandbox and rerun split. No repo file changed.

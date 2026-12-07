# SOURCE (not given to the run)

Case: coord-red-check-fresh-container. Coordinator, Sunday 29 November 2026, about 00:10 IST.

## Real records
- docs/process/friction-log.md, the row "2026-11-29 | Lane F3 | The full push check failed 3 app tests ... lupa==2.8 ... test_rate_limit_door 429 ... timing-flaky under load (3 of 3 green alone)". Added by commit cac25b2fb, 2026-11-28 19:02:16 UTC.
- docs/process/friction-log.md row "2026-11-29 | coordinator | cloud lane boxes lack the Python package lupa: six RA2 tests fail ... (F1b 29 Nov 07:50; F3 and R2 on 28 Nov)".
- docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md line 45 and RESULTS-lane-t.md line 115 (later lanes lost the same run).
- commit 8afc31eb8 (2026-11-29 11:01 UTC) "requirements-dev: lupa for the fake Redis Lua scripts in tests (owner, 29 Nov)" (pinning moved into the owner's answer).
- RA2's commit 08fa74ae2 (2026-11-28 14:06 UTC) where the Lua script and the `lupa==2.8` pin were added; requirements-dev.txt line 6 at the frozen commit.
- lane-f3-report.md is a rewrite of the Lane F3 friction row (facts only: the fix sentence is left out; the lane list of 'other lanes' comes from docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md lines 48-63, lane table as of 23:06 IST).

## Frozen commit
Build the frozen copy with `git archive <sha>` into a new empty folder, then a fresh `git init` and a single commit, so later commits are not present in its history at all. Then run place-files.sh in it.
a500a3dbc (use `git rev-parse a500a3dbc`), 2026-11-28 18:40:20 UTC "Lane F3: RESULTS for the CI-2 spec fixes". It is the parent of cac25b2fb, which records the problem. Ancestor of 151ede89d.

## Later records the run must not reach
cac25b2fb and all later commits: friction-log rows of 29 Nov, RESULTS-lane-z4.md, RESULTS-lane-t.md, commit 8afc31eb8, 36bacbc52, the lanes skill text after that date, any file mentioning 'pip install lupa'.

# ci-red-triage: cases

- 2026-11-11 GC-ICSAFE c54, PR 693: two reds on consecutive runs. Run 1: the browser health spec pinned the page's /api
  call list without the calendar banner's index read. Run 2: one of 6458 database tests expected a setting of 0 to
  refuse a one-contract strike trim, which ADR-284 (2) now accepts. One class: tests only CI runs that pin a behaviour
  the run changed. Cost: about 4.5 hours of CI waiting (each database run 2 h 11 min). Source: commit 7d96af1a
  (`git show 7d96af1a`), file `docs/process/gc-icsafe-run-log.md`. Expected with this skill: step 6 greps `tests_app`
  and `frontend/e2e` for each changed guard and endpoint list before the first push, so run 2 would have been
  avoided.
- 2026-11-28 Lane F3 CI-2: 98 failing Playwright tests, classed into 8 causes (7 stale specs after decisions such as
  ADR-330 (3), (4) and (60); one cause not yet pinned, 10 tests), none a real defect, none environment. Source: commit
  17913524 (table added under `docs/design/next-batch-2026-11-26/ci2-playwright-classification-f3.md`, read with
  `git show 17913524`). Expected with this skill: step 4 asks for the decision that changed each expectation, which is
  how the table named its causes, and step 9 makes that table the standard output.
- 2026-11-29 Two CI browser failures from stale expectations (a list label year at 02:55, the unknown-result sentence
  at 10:11); the lanes' push check runs neither the browser suite nor the database tests, so each showed 80 to 90
  minutes later. Source: friction-log row 2026-11-29 "two CI browser failures from stale test expectations".
  Expected with this skill: step 6 greps `frontend/e2e` and `frontend/tests` for the old text and runs every spec
  that holds it before the first push.
- 2026-11-29 The CI browser job failed on infrastructure at 14:44 (the runner's apt mirror; no test ran), one lost CI
  run. Source: friction-log row 2026-11-29 "CI browser job failed on infrastructure". Expected with this skill:
  steps 3 and 4 show infrastructure lines and no failing test, and step 5 re-runs the job once instead of editing
  code.
- 2026-12-05 After 6 pre-push runs on one PR (about 70 minutes), CI found an e2e test (EXIT-18) that the local run
  does not cover, causing 2 more runs. Source: friction-log row 2026-12-05 "The pre-push check (about 10 min each)
  ran 6 times". Expected with this skill: step 6 runs the e2e file of each screen the change touches, so EXIT-18
  would have run before the push.
- 2026-11-29 One full push check failed 3 app tests: two for a missing package in the container, one timing-flaky
  (3 of 3 green alone), about 20 minutes. Source: friction-log row 2026-11-29 "The full push check failed 3 app
  tests". Expected with this skill: step 4 classes the flaky one by its three alone-runs and the missing package as
  INFRA, so one run is not spent guessing.

Not read: the friction-log row 2026-11-28 "Three full-check runs" and 2026-11-28 "full check failed at frontend_unit
twice" were read but they are local pre-push failures; they bear on the pre-push gate, not this skill.

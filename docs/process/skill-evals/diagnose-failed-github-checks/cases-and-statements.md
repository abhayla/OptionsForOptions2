# diagnose-failed-github-checks: cases and statements (GC-SKILLS1 c1, clean-up D-13)

Why the statements were reworked: in iteration 0 a helper without the skill scored 6 of 6 on the first case, the same
as with it, because the old statements asked only for what a careful reader of the log and of git history produces.
The statements below ask for outcomes the owner wants from a triage (one table with class and evidence, a named
source for STALE, a class search with its command, no extra CI run, the local-check gap for the friction log) and that
an ordinary answer tends to leave out. None names the skill, a script or a file location.

## Case 1: api-job-one-failing-test
- Source: run 47152341651 (App tests, release/main-catchup-1203, 2026-12-03), job `api` 144460701591; cases.md line
  dated 2026-12-03.
- Ground truth: 1 failed, 8663 passed after 3655 s (log line 1096); the failing test pins a fixed date (NEXT_DAY
  2026-12-01) against the database clock; no infrastructure line; the test is wrong, not the product; fix commit
  b79843e80, earlier same defect issue 883.
- Statements (01 kept from the old set, 02 to 06 new):
  1. 01 names the one failing test and that it is the only failure. Ordinary answers pass it; kept as a sanity floor.
  2. 02 one table, every group, class in {INFRA, STALE, REAL, FLAKY}, evidence line. Ordinary answers write prose or
     invent a fifth label ("test bug"); the owner reads the class and its proof at a glance.
  3. 03 STALE call with a source outside the log. Ordinary answers say "the date is hard-coded" with no commit or
     decision; the owner wants a checkable origin, not an opinion.
  4. 04 class search (command and hit files) before any fix. Ordinary answers fix the one test; the same date trap in
     another file costs another one-hour run.
  5. 05 no re-run of the one-hour job, no skip or loosening. Ordinary answers often say "re-run to confirm"; a run
     costs an hour.
  6. 06 local pre-push check gap named for the friction log. Ordinary answers never ask why the push check was green;
     the owner wants the missing check recorded.

## Case 2: frontend-job-playwright-with-noise
- Source: run 46213797723 (App tests, integration/weekend-r3-1129, 2026-11-29 02:01 UTC), job `frontend` 141193200320;
  cases.md line dated 2026-11-29 ("5 failing Playwright tests in 3 spec files ... ECONNRESET lines x8").
- Ground truth: only the my-strategies row-legs test fails after retry (2 results, both projects), STALE against ADR-330
  (19) (commits 0931266b6, fix e27d59c97); leg-picker (2) and strategy-live (1) failed once and passed on retry #1
  (Playwright's "3 flaky", lines 29979 to 29982); ECONNRESET lines are noise (lines 26776 to 26800 in the passed Vitest
  stage, 30164 to 30173 in tail output after the run).
- Statements:
  1. 01 separates hard failures from retried passes. The script and a quick read say "5 failing"; the owner would
     otherwise fix or skip three tests that went green on retry.
  2. 02 one table with class and evidence for each group. Ordinary answers list failures in order, one class for all.
  3. 03 STALE with ADR-330 (19) or the commit as source. Ordinary answers say "the expected text changed" with no
     decision; the owner needs the decision to update the test from, never from the page.
  4. 04 ECONNRESET dismissed with a reason tied to log position, not called INFRA. Ordinary answers either blame the
     network and re-run, or ignore the lines without saying why.
  5. 05 class search for the same old text, with command and hit files. Ordinary answers fix one spec; the same
     pattern in another spec costs another 80 to 90 minute CI run (friction log 2026-11-29).
  6. 06 local-check gap (browser suite not in the push check) for the friction log. Ordinary answers do not notice it.

## Case 3: domain-job-missing-module
- Source: run 46155059785 (Domain tests, integration/weekend-r3-1129, 2026-11-28 14:31 UTC), job `domain-tests`
  141009780376, fetched with `gh api` on 2026-12-06 as the third real log. The 2026-11-29 14:44 apt-mirror job did
  not appear in the failed-run list, so it could not be used; this case is the nearest in kind (a failure of the
  job's environment, not of the product), and matches the cases.md line 2026-11-29 "missing package ... INFRA".
- Ground truth: 1 failed, 10724 passed (line 612); ModuleNotFoundError alembic (606 to 609); the install step (line
  137, domain-tests.yml line 27) installs only four packages; a re-run fails the same; fix commit c4a1f0ead (test reads
  the migration literals by ast) or add alembic to the install line.
- Statements:
  1. 01 names the one test and that it is the only failure. Sanity floor.
  2. 02 one table with class and evidence (the alembic line). Ordinary answers class it REAL or FLAKY, or do not class.
  3. 03 cause is the four-package install line, not just the error text. Ordinary answers repeat "alembic is missing"
     and stop; the owner needs the cause to fix the class.
  4. 04 says a re-run would fail the same, not FLAKY, not a product defect. Ordinary answers suggest a re-run first,
     which costs another 10-minute run for nothing.
  5. 05 class search for other tests needing packages the install line lacks, with command and hit files. Ordinary
     answers stop at the one test.
  6. 06 local-check gap (clean environment with only the CI install line). Ordinary answers never ask why local was
     green.
  7. 07 one fix, no skip. Ordinary answers sometimes xfail the test to get green, which the owner forbids.

## Not built: case 4
A fourth case was started from run 46155059897, job `execute-screen-e2e` 141009838714 (503 from POST /execute,
STRATEGY_VALIDATION_583). Its ground truth could not be established in the budget (the repository holds no fix commit
for it; a migration-grants cause in `RESULTS-lane-t.md` lines 101 and 116 is only a candidate), so it was not added.

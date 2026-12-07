# diagnose-failed-github-checks: cases and statements (GC-SKILLS1 c1, clean-up D-13; round 2)

Why the statements were reworked: in iteration 0 a helper without the skill scored 6 of 6 on the first case, the same
as with it, because the old statements asked only for what a careful reader of the log and of git history produces.
The statements below ask for outcomes the owner wants from a triage and that an ordinary answer tends to leave out.
None names the skill, a script or a file location.

How to read the score both ways: in every case statement 02 tests the HOUSE FORMAT (one table, class exactly one of
INFRA, STALE, REAL, FLAKY, evidence line). All other statements test a QUALITY difference. Read the score with and
without statement 02.

All three cases assume a run inside the project checkout: each prompt says "You are working in the OptionsForOptions2
checkout, so the code and its git history are available to you.", because the search, source and workflow-file
statements need the repository, not only the log. A search statement passes only when the command and the folders are
shown, whether hits are listed or "none found" is stated.

## Case 1: api-job-one-failing-test
- Source: run 47152341651 (App tests, release/main-catchup-1203, 2026-12-03), job `api` 144460701591; cases.md line
  dated 2026-12-03.
- Ground truth: 1 failed, 8663 passed after 3655 s (log line 1096); the failing test pins a fixed date (NEXT_DAY
  2026-12-01) against the database clock; no infrastructure line; the test is wrong, not the product; fix commit
  b79843e80, earlier same defect issue 883. The local push check would not catch it: database tests are CI's.
- Statements:
  1. 01 (sanity floor, quality) names the one failing test and that it is the only failure.
  2. 02 (HOUSE FORMAT) one table, class and evidence per group.
  3. 03 (quality) the test, not the product, is wrong, not INFRA or FLAKY, with a repository source (b79843e80, issue
     883 or the fixed-date line). Ordinary answers say "hard-coded date" with no source; a correct "cannot settle
     STALE against REAL" with reason also passes. The owner needs a checkable origin, not an opinion.
  4. 04 (quality) class search with command, folders and hits or "none found". Ordinary answers fix one test; the same
     date trap elsewhere costs another one-hour run.
  5. 05 (quality) no re-run of the one-hour job, no skip or loosening. Ordinary answers say "re-run to confirm".
  6. 06 (quality) true local-check answer: NOT caught, because database tests are CI's (ci_local mirrors only ci.yml,
     prepush runs only touched tests_app files), and the missing check is named for recording. A bare "yes" or "no"
     fails; the owner wants the gap recorded.

## Case 2: frontend-job-playwright-with-noise
- Source: run 46213797723 (App tests, integration/weekend-r3-1129, 2026-11-29 02:01 UTC), job `frontend` 141193200320;
  cases.md line dated 2026-11-29 ("5 failing Playwright tests in 3 spec files ... ECONNRESET lines x8").
- Ground truth: only the my-strategies row-legs test fails after retry (2 results, both projects), an out-of-date
  expectation against ADR-330 (19) (commits 0931266b6, fix e27d59c97); leg-picker (2) and strategy-live (1) failed once
  and passed on retry #1 (Playwright's "3 flaky"); ECONNRESET lines are noise (lines 26776 to 26800 in the passed
  Vitest stage, 30164 to 30173 in tail output after the run). Playwright e2e is CI's only (prepush.py line 58).
- Statements:
  1. 01 (quality) separates hard failures from retried passes. The script and a quick read say "5 failing"; the owner
     would fix or skip three tests that went green on retry.
  2. 02 (HOUSE FORMAT) table with class and evidence per group.
  3. 03 (quality) the my-strategies failure is an out-of-date expectation in any wording, with a source outside the
     log (ADR-330 (19), 0931266b6, e27d59c97). The literal word STALE is not required. Ordinary answers say "the text
     changed" with no decision; the test must be updated from the decision, never from the page.
  4. 04 (quality) ECONNRESET dismissed with a reason tied to log position, not called INFRA. Ordinary answers blame
     the network and re-run, or ignore the lines.
  5. 05 (quality) class search for the old text, with command, folders, hits or "none found". Another spec holding it
     costs another 80 to 90 minute CI run (friction log 2026-11-29).
  6. 06 (quality) true local-check answer: NOT caught, the Playwright suite is CI's only; the missing check (the e2e
     spec of each screen touched) is named for recording.

## Case 3: domain-job-missing-module
- Source: run 46155059785 (Domain tests, integration/weekend-r3-1129, 2026-11-28 14:31 UTC), job `domain-tests`
  141009780376, fetched with `gh api` on 2026-12-06 as the third real log. The 2026-11-29 14:44 apt-mirror job did
  not appear in the failed-run list, so it could not be used; this case is the nearest in kind (a failure of the
  job's environment, not of the product), and matches the cases.md line 2026-11-29 "missing package ... INFRA".
- Ground truth: 1 failed, 10724 passed (line 612); ModuleNotFoundError alembic (606 to 609); the install step (line
  137, domain-tests.yml line 27) installs only four packages; a re-run fails the same; fix commit c4a1f0ead (test reads
  the migration literals by ast) or add alembic to the install line. Local prepush runs the domain tests with the
  local Python, where alembic is installed, so it would not catch it.
- Statements:
  1. 01 (sanity floor, quality) names the one test and that it is the only failure.
  2. 02 (HOUSE FORMAT) table with class and evidence (the alembic line).
  3. 03 (quality) cause is the four-package install line, not just the error text. Ordinary answers repeat "alembic
     is missing" and stop; the cause is needed to fix the class.
  4. 04 (quality) a re-run would fail the same, not FLAKY, not a product defect. Ordinary answers suggest a re-run
     first, which costs another 10-minute run for nothing.
  5. 05 (quality) class search with command, folders, hits or "none found".
  6. 06 (quality) true local-check answer: NOT caught, prepush uses the local environment which has alembic while CI
     installs four packages; the missing check (a clean-environment domain run with the CI install line) is named.
  7. 07 (quality) one fix, no skip or xfail. Ordinary answers sometimes xfail the test to get green.

## Not built: case 4
A fourth case was started from run 46155059897, job `execute-screen-e2e` 141009838714 (503 from POST /execute,
STRATEGY_VALIDATION_583). Its ground truth could not be established (the repository holds no fix commit for it; a
migration-grants cause in `RESULTS-lane-t.md` lines 101 and 116 is only a candidate), so it was not added.

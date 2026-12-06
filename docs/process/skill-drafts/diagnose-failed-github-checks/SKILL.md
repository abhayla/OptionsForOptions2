---
name: diagnose-failed-github-checks
description: Triages a red CI run on a branch before any fix: lists the failed runs and jobs, saves a failed job's log, groups failures by test file and error, classes each group (infrastructure, stale test, real regression, flaky) and hands one class-level fix to the deliver skill. Use when a CI run on a branch or pull request is red, before editing anything or starting another run. Hands the fix on; ships nothing itself.
---

# CI red triage

A red CI run costs 20 minutes to 2 hours per try (a database run has taken 2 h 11 min), so a second guess is the
expensive mistake. Read the failure, class it, fix the whole class once. Do not edit a test or code before step 5.
Never skip, disable or loosen a test to get green.

Cloud sessions here refuse `gh run view` and `gh run rerun`; only `gh api` works. The steps use `gh api`, which works
on the owner's PC too. (`tools/ci_reds.py` uses `gh run list`: use it only where that command works.)

## Steps
1. List the failed runs of your branch:
   `gh api "repos/abhayla/OptionsForOptions2/actions/runs?status=failure&branch=<branch>&per_page=5" --jq '.workflow_runs[]|"\(.id) \(.name) \(.created_at)"'`
2. List the failed jobs of the newest run:
   `gh api repos/abhayla/OptionsForOptions2/actions/runs/<run id>/jobs --jq '.jobs[]|select(.conclusion=="failure")|"\(.id) \(.name)"'`
3. Save each failed job's log to a file in the scratchpad folder, never into the repo:
   `gh api repos/abhayla/OptionsForOptions2/actions/jobs/<job id>/logs > <scratchpad>/job-<job id>.log`
4. Run the grouping script on each saved log (it fetches nothing):
   `python docs/process/skill-drafts/diagnose-failed-github-checks/scripts/group_failures.py <scratchpad>/job-<job id>.log`
   It prints one line per test file and error text with a count, and the distinct infrastructure lines with counts.
5. Class every group, one word each, with the evidence line beside it:
   - INFRA: no test ran, or the only lines are an apt, network or timeout failure from the runner.
   - STALE: the test pins text, a count, an address or an endpoint list that a recorded decision changed. Name the
     source: look in `views/spec-digest.md`, then `spec/decisions/`, then the commit that changed the wording
     (`git log -S"<old text>" --oneline -- frontend backend`). No source found means the group is REAL, not STALE.
   - REAL: the product behaves differently from the spec, from a decision, or from its behaviour before the change,
     in a way the change did not intend. The test is right.
   - FLAKY: passes alone three times in a row and fails only under load. Show the three runs.
6. INFRA: run the re-run, no question to the owner, ONCE only, then record it in the PR as one line
   (`CI re-run 1 of 1: <job name>, run <run id>, infrastructure line: <line>`) so the count is visible:
   `gh api -X POST repos/abhayla/OptionsForOptions2/actions/runs/<run id>/rerun-failed-jobs`
   If the re-run fails again, stop and tell the owner with both log tails. Never a second re-run.
7. STALE: find every test that holds the old text before changing anything. Search `tests_app`, `frontend/tests` and
   `frontend/e2e` for the old sentence, label, address or endpoint, and run each hit file once, on both browser
   projects for `frontend/e2e`. Update the expected text from the decision row, never from running the code.
8. REAL: hand it to the `deliver` skill (a red run goes back to the builder as a fix round) with the grouped log,
   and follow `fix-bug-and-all-similar-cases` for the class.
9. FLAKY: do not retry in a loop. Record it as a friction-log row with the three alone-runs, and give the owner a
   recommendation about the test's load sensitivity.
10. Write the classification table (group, class, evidence, fix) into the item's results file. One change fixes
    every group of one class together; hand that change to the `deliver` skill, which runs the gate and ships.
11. If the red was a test the local pre-check never runs (the browser suite, the database tests), add a row to
    `docs/process/friction-log.md` naming the missing local check. Do not run the whole browser suite before each
    batch of commits; the fix is a check for that class, chosen by the owner.

## Never
- Fix one failing test per run when the same class has more members: search for the class first (step 7).
- Call a red INFRA without a log line that shows it.
- Report a CI result to the owner as fixed before a run on the new head is green.

Cases this was built from: `cases.md` (same folder).

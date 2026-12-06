---
name: diagnose-failed-github-checks
description: Triages a red CI run on a branch or pull request before any fix or second run. It saves the failed job's log, groups the failures, classes each group (INFRA, STALE, REAL, FLAKY), searches for other members of the class, says whether a re-run could change the result and whether the local check could have caught it, then hands one class-level fix to the deliver skill. Use when a GitHub Actions run is red, before editing anything or starting another run. Ships nothing itself.
---

# CI red triage

A CI run costs 20 minutes to 2 hours (a database run has taken 2 h 11 min), so a wrong guess is paid for in hours.
The owner needs one answer that lets him decide without reading the log: what failed, why, whether another run
helps, what else holds the same fault, and why the local check missed it. Triage only: ship nothing, edit no test or
code, never skip, disable or loosen a test to get green.

Cloud sessions here refuse `gh run view` and `gh run rerun`; only `gh api` works (it also works on the owner's PC).

## Steps
1. Failed runs of the branch:
   `gh api "repos/abhayla/OptionsForOptions2/actions/runs?status=failure&branch=<branch>&per_page=5" --jq '.workflow_runs[]|"\(.id) \(.name) \(.created_at)"'`
2. Failed jobs of the newest run:
   `gh api repos/abhayla/OptionsForOptions2/actions/runs/<run id>/jobs --jq '.jobs[]|select(.conclusion=="failure")|"\(.id) \(.name)"'`
3. Save each failed job's log in the scratchpad, never the repo:
   `gh api repos/abhayla/OptionsForOptions2/actions/jobs/<job id>/logs > <scratchpad>/job-<job id>.log`
4. Run `python docs/process/skill-drafts/diagnose-failed-github-checks/scripts/group_failures.py <log>` (fetches
   nothing; `--self-test` checks it). It prints the test summary, one line per test file and error with its log
   line and step, Playwright results split into "failed after retry" and "passed on retry", and each
   infrastructure-looking line with its step and whether it lies before or after the last summary line.
   Read the summary line of the log yourself too: the script's counts are a view, the runner's numbers are the fact.
5. Place every infrastructure-looking line before you dismiss or blame it. A line inside a step that passed, or
   printed after the test summary (a server-log tail dumped at the end), did not fail the tests. A line in the
   failing step may. Say which of the three it is and quote its line number.
6. Class every group with exactly one of these four words:
   - INFRA: the job's environment, not the code under test: a runner, network, mirror or timeout fault, or a job
     whose install or set-up lacks something a test needs (it imports a package the install line never installs).
     The test of the class: the result stays the same until the environment changes. A runner fault may pass on one
     re-run; a set-up gap never does, so fix the set-up.
   - STALE: the test's expectation is out of date and the product is right: a recorded decision changed the text,
     count, address or list, or time passed (a fixed date the calendar has overtaken). Name the source: a decision
     in `views/spec-digest.md` or `spec/decisions/`, the commit (`git log -S"<old text>" --oneline`), or the
     fixed value in the test. No source found: say so and class it REAL, not STALE. Update the expectation from the
     decision or a computed date, never from what the page happened to show.
   - REAL: the product behaves differently from the spec, a decision, or its earlier behaviour, unintended. The
     test is right.
   - FLAKY: fails and passes on the same code. A Playwright test that failed and then passed on its own retry is
     FLAKY at most; a test that failed after retry is not. Proven only by three alone-runs in a row, which you show;
     without them write "FLAKY candidate" in the evidence column, not in the class column.
7. Search for the other members of the class before proposing a fix; one fix per class is the point, and a missed
   member costs another full run. Derive the pattern from the cause (the old text, the fixed date, the package the
   install line lacks), run it over every folder that holds tests (`tests`, `tests_app`, `frontend/tests`,
   `frontend/e2e`), and show the exact command, the folders and the hits, or "none found". A plan to search later
   does not count.
8. Say whether a re-run could change the result: no for STALE, REAL and a set-up gap; at most one for a runner
   fault with a log line that shows it, recorded in the PR as one line
   (`CI re-run 1 of 1: <job>, run <id>, infrastructure line: <line>`) via
   `gh api -X POST repos/abhayla/OptionsForOptions2/actions/runs/<run id>/rerun-failed-jobs`. If it fails again, stop
   and tell the owner with both log tails; never a second re-run. FLAKY: no retry loop.
9. Say whether the local check (`scripts/orchestrator/prepush.py`, `tools/ci_local.py`) would have caught
   it. Read what they run; do not answer from memory. If not, say why in a phrase (which suite or which environment
   they do not run), name the missing check, and add a row to `docs/process/friction-log.md`: the same gap recurs
   until it is recorded. Choosing the check is the owner's call.
10. Write the answer: one table, one row per group, with columns group, class (one word), evidence (log line number
    and quoted line), first action. Under it: the search of step 7, the re-run answer of step 8, the local-check
    answer of step 9, and the one class-level fix handed to the `deliver` skill (REAL goes back as a fix round and
    follows `fix-bug-and-all-similar-cases`). Say what you did not check.

## Never
- Call a group INFRA without a log line that shows it, or blame a line you have not placed (step 5).
- Count a retried-and-passed test as a failure of the run, or the reverse.
- Report a CI result as fixed before a run on the new head is green.

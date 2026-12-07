---
name: diagnose-failed-github-checks
description: Use this skill FIRST, before reading any log, running any gh command, proposing a fix or starting a re-run, whenever a remote CI result is red, meaning a GitHub Actions run, a job, or a check on a pull request or branch that failed. This repo's CI has its own required procedure (plain `gh run view` is refused in cloud sessions, a run costs up to 2 hours), so do not investigate a failed run by hand even when the request looks simple or names the run id, PR number, job or error. Covers every question about a failed remote run, such as why it failed, whether it is our code, the runner or set-up, an outdated test or a flaky one, which failed or retried Playwright results count, whether a re-run is worth it, why the local check missed it, and summarising a log too long to read. Diagnosis only; it changes and ships nothing. Not for tests failing only on the user's own machine, local tool runs such as ci_local.py, CI that is already green, speeding up slow workflows, or writing workflow files.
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
   It ends with a table skeleton, one row per group, to fill in. Read the log's own summary line too: the runner's numbers are the fact.
5. Place every infrastructure-looking line before you dismiss or blame it. A line inside a step that passed, or
   printed after the test summary (a server-log tail dumped at the end), did not fail the tests. A line in the
   failing step may. Say which of the three it is and quote its line number.
6. Class every group with one bare word: INFRA, STALE, REAL or FLAKY, nothing else in the class cell. The owner
   sorts and counts the table by that cell, so a qualifier written there breaks the count; a qualifier ("set-up
   gap", "candidate", "only on mobile") goes in the evidence cell.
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
   - FLAKY: fails and passes on the same code. A test that failed and then passed on its own retry is a FLAKY row
     (never FAILED); one that failed after retry is not. Three alone-runs in a row prove it; without them the
     evidence cell says "not yet shown alone x3".
   A line that looks like infrastructure but caused nothing (step 5) is not a table row and not a fifth class: list
   it under "Noise lines" with its line number and the reason it is not the cause.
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
9. Say whether the local check would have caught it, from these two reads (cheap, exact; do not answer from memory
   and do not open the long files whole):
   `sed -n 1,63p scripts/orchestrator/prepush.py` (the header lists the stages, which tests it selects, "DB tests are
   CI's" and the "Known gaps" paragraph, e.g. the browser suite) and `python tools/ci_local.py --list` (the plan; it
   mirrors the kit's `ci.yml` only, every other workflow in `.github/workflows` runs in CI alone). Also ask whether
   the local Python has packages the job's install line lacks. If it would not have caught it, say why in a phrase,
   name the missing check, and add a row to `docs/process/friction-log.md`; choosing the check is the owner's call.
10. Say how the fix is checked locally before any further CI run, because each CI run costs hours: the narrowest
    command that runs the changed test, plus every hit file of step 7. Logic tests:
    `python -m pytest tests/<file>.py -k <name>`. A database test, one file only (the host serves production):
    `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/<file>.py`. Browser spec:
    the one spec on both projects. If a check cannot run here, say so; CI is then the first proof, not the second.
11. Write the answer in the sequence the owner reads it (these headings, top to bottom):
    ```
    ## What failed      test ids, the runner's own count line, which results passed on retry
    ## Table           | Group | Class | Evidence (line number, quoted line) | Next step |
    ## Noise lines     placed lines that caused nothing (or "none")
    ## Search          exact command, folders, hit files or "none found"
    ## Re-run          yes or no, and why (step 8)
    ## Local check     would it have caught it, why, the missing check (step 9)
    ## Fix             one class-level change for the `deliver` skill; its local check (step 10)
    ## Not checked
    ```
    The search comes before the fix because a fix proposed first covers one member and misses the rest. So the
    table's "Next step" says "search the class" or "read the log", never "bring in the fix"; the fix appears only
    under Fix, after the Search. REAL goes back to the builder as a fix round and follows
    `fix-bug-and-all-similar-cases`.

## Never
- Call a group INFRA without a log line that shows it, or blame a line you have not placed (step 5).
- Count a retried-and-passed test as a failure of the run, or the reverse.
- Put a fix in the table or before the Search, or a CI run as the first proof of a fix.
- Report a CI result as fixed before a run on the new head is green.

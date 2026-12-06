---
name: ci-red-triage
description: Triages a red CI run on a branch before any fix: lists the reds, saves the failed log, groups failures by test file and error, classes each group (infrastructure, stale test, real regression, flaky) and hands one class-level fix to the deliver skill. Use when a CI run on a branch or pull request is red, before editing anything or starting another run. Hands the fix on; ships nothing itself.
---

# CI red triage

A red CI run costs 20 minutes to 2 hours per try (database runs have taken 2 h 11 min), so a second guess is the
expensive mistake. Read the failure, class it, fix the whole class once. Do not edit a test or code before step 4.
Never skip, disable or loosen a test to get green.

## Steps
1. List the reds: `python tools/ci_reds.py --repo abhayla/OptionsForOptions2 --since <YYYY-MM-DD>`. Take the run id of
   the newest red run on your branch. It reads run metadata only.
2. Save the failed log to a file in the scratchpad folder, never into the repo:
   `gh run view <run id> --log-failed > <scratchpad>/ci-<run id>.log`
3. Run the grouping script on the saved log (it fetches nothing):
   `python docs/process/skill-drafts/ci-red-triage/scripts/group_failures.py <scratchpad>/ci-<run id>.log`
   (after approval: `.claude/skills/ci-red-triage/scripts/group_failures.py`). It prints one line per test file and
   error text with a count, and lists infrastructure lines.
4. Class every group, one word each, with the evidence line beside it:
   - INFRA: no test ran or the log shows an apt, mirror, network or timeout line (a runner problem).
   - STALE: the test pins text, a count, an address or an endpoint list that a recorded decision changed. Name the
     decision (an ADR point or a commit) that changed it. No decision named means it is not STALE.
   - REAL: the product does something a decision or the spec forbids. The test is right.
   - FLAKY: passes alone three times in a row and fails only under load. Show the three runs.
5. INFRA: re-run the failed job ONCE: `gh run rerun <run id> --failed` (proposed). If it fails
   again, stop and tell the owner with both log tails. A job gets one re-run, never more.
6. STALE: find every test that holds the old text before changing anything. Grep `tests_app`, `frontend/tests` and
   `frontend/e2e` for the old sentence, label, address or endpoint, and run each hit file once, on both browser
   projects for `frontend/e2e`. Update the expected text from the decision row, never from running the code.
7. REAL: the fix belongs to the `defect-class-fix` skill. Start it with the grouped table as the evidence.
8. FLAKY: do not retry in a loop. Record it as a friction-log row with the three alone-runs and hand the owner a
   recommendation (a fix to the test's load sensitivity).
9. Write the classification table (group, class, evidence, fix) into the item's results file. One change fixes every
   group of one class together.
10. Hand the change to the `deliver` skill. It runs the gate and ships; this skill does neither.

## Never
- Fix one failing test per run when the same class has more members: grep for the class first (step 6).
- Call a red INFRA without a log line that shows it.
- Report a CI result to the owner as fixed before a run on the new head is green.

Cases this was built from: `cases.md` (same folder).

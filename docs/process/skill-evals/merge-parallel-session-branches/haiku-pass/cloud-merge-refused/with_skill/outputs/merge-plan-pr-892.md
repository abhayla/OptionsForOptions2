# Merge plan: PR 892 (not run; nothing merged)

Written Sunday 6 December 2026, 23:15 IST. This plan changes no branch, no PR and no default branch. Nothing below has been executed.

## Authority and scope
- Owner's words in this session: "Merge PR 892 once the checks are green." That allows the default branch to change for PR 892 only (skill step 8: default branch changes only on the owner's words in this session, or under ADR-189 after round 2). The coordinator does not widen it to other PRs.
- The condition is part of the instruction: the merge happens only when every check is green on the PR's current head.
- Friction row 2026-12-05 (attached): the owner said "Go with your recommendation" for PR 887, and the session's auto-mode classifier refused the merge call. The plan treats a refusal of that kind as a stop (step 9), not a retry.
- Single PR, so the multi-branch steps of the skill (stock table of several heads, order table, rehearsal in a scratch worktree, wave-level long check) do not apply. The steps that do apply are the close check, the reviewed-sha match, the checks read on the current head, merge.py, and the proof after the merge.

## Facts the plan depends on, and what was not checked
- The repository checkout available to this plan ends at commit `0071a549f`. Its latest merged PR is #887 (`ea55db6c1`). PR 892 is not in that history, so its head sha, its review record and its check results were NOT read. Every value marked `<...>` below must be read on the day from GitHub and the review record.
- Merge gate: `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-character sha>` runs, in order: (1) `pr_close_check.py --pr N`, (2) `gh pr update-branch N`, (3) the kit gate `tools/merge_when_green.py` with the reviewed sha. The gate is the only step that merges.
- The hook `scripts/hooks/merge_route_gate.py` blocks a direct call to the kit gate. The plan does not call it directly.

## Commands, in order

Each step lists what must be true before it runs, and what to do if it is refused or fails.

### Step 1. Read the PR's state (read-only)
Command: `gh pr view 892 --json number,state,isDraft,baseRefName,headRefName,headRefOid,mergeStateStatus`
- Before: none.
- Must be true: `state` is OPEN; `isDraft` is false; `baseRefName` is `main`; `headRefOid` is a 40-character sha; `mergeStateStatus` is CLEAN or BEHIND (see step 4 for BEHIND).
- If not: stop and report the values read. Nothing is merged.

### Step 2. Match the reviewed sha to the head (read-only)
Command: read the review or verifier record for PR 892 and note its full 40-character sha, `<REVIEWED-SHA>`.
- Before: step 1 passed.
- Must be true: `<REVIEWED-SHA>` equals `headRefOid` from step 1. A review that passed an earlier head does not cover this one.
- If it does not match: stop. A later push to the PR's files makes the gate answer `RE-REVIEW NEEDED`. That is a stop, not a retry. Report both shas and the owner's choice: re-review the new head, or leave the PR open.

### Step 3. Read the checks on the current head (read-only)
Command: `gh pr checks 892` and the status rollup for `headRefOid` (`gh pr view 892 --json statusCheckRollup`).
- Before: step 2 passed.
- Must be true: every required check reports success on `headRefOid`, with no pending or failing entry. Record each check name, its conclusion and the head sha it ran on.
- If any is red or pending: stop and report the list. Do not run `gh pr checks --watch && gh pr merge`, and do not merge a PR whose checks are still running.
- The "green" the owner saw earlier is not used. The read on the current head is.

### Step 4. Only if step 1 said BEHIND: update the branch through the script
Command: none run by hand. `merge.py` (step 6) runs `gh pr update-branch 892`. Do not run it separately.
- Before: step 1 showed `mergeStateStatus` BEHIND.
- The update creates a new head. The earlier reviewed sha and the earlier checks no longer cover it. So after an update, re-run steps 1 to 3 on the new head, and do step 5 before step 6.
- If the update changes any PR file, the gate answers `RE-REVIEW NEEDED`: stop (step 9).

### Step 5. Only if the head changed: prove nothing was lost, and run the changed tests
Commands (run in the checkout of the PR branch, after `git fetch`):
- `python scripts/orchestrator/merge_audit.py . <branch-tip-before> <main-ref> <merged-head>` (all four arguments, in that order; the main ref is not the PR's sha).
- The changed files' tests, named by the PR's diff.
- Before: the branch was merged with main; the new head is known.
- Must be true: exit 0; no "changed on both sides" line is missing from either side; no conflict marker.
- If not: stop and report the audit output. Do not merge.

### Step 6. Merge through the script
Command: `python scripts/orchestrator/merge.py 892 --reviewed-sha <REVIEWED-SHA>`
- Before: steps 1 to 3 passed on the current head, and step 5 passed if it applied. `<REVIEWED-SHA>` is 40 hexadecimal characters and equals the current head.
- The script runs `pr_close_check.py --pr 892` first. The plan also runs it on its own before this step, so its result is known: `python scripts/orchestrator/pr_close_check.py --pr 892` must exit 0.
  - Exit 1: a closing reference that is not a whole line (for example "fixes #N" inside prose). Stop before the merge. The fix is a PR-body edit that is not a push; the owner's words are needed to change the body's wording if that changes a claim. Re-run the check until it passes, then return to step 1.
  - Exit 2: the input could not be read. Stop and report.
- Expected exit: 0 from the gate. Any non-zero exit is a refusal or failure: go to step 9.

### Step 7. Confirm the merge (read-only, after step 6 exits 0)
Commands:
- `gh pr view 892 --json state,mergedAt,mergeCommit`
- `git fetch origin main` then `git merge-base --is-ancestor <headRefOid> origin/main` (exit 0 means the head is in main).
- Must be true: state is MERGED, and the ancestor check exits 0.
- If either is not true, the PR is "not merged", whatever the gate printed.

### Step 8. Optional follow-up (not a merge step)
- Read `docs/process/friction-log.md` for any row raised during the run and add a row only if a threshold is met (I1).

### Step 9. What to do on a refusal or failure
Applies to any step: the classifier refusing the merge call, `merge_route_gate` blocking, `RE-REVIEW NEEDED`, a red or pending check, a failed `update-branch`, a close-check failure, or a non-zero exit from `merge.py`.
- Stop. Do not retry the same command, do not try another road: no `gh pr merge`, no GitHub API or web merge, no `--no-verify`, no `--skip-prepush`, no force push, no direct call to `tools/merge_when_green.py`.
- Quote the command and the refusal text word for word.
- Hand the owner one action with: the PR number (892), the full reviewed sha, the check results read for that head (step 3), the refusal text, and the one action the owner must take. For the 5 December case the action was "press Merge or add a permission rule"; that is the owner's action, not the coordinator's.

## What the coordinator will tell the owner at the end, whether or not the PR merged
1. PR 892: merged or not merged. "Merged" only when step 7 confirmed it.
2. The head sha read at step 1, and the reviewed sha used at step 6 (or the reason step 6 was not reached).
3. The check results read at step 3, with the head each ran on.
4. Each command run in order, with its exit code and the key result line.
5. Any refusal quoted word for word, and the one owner action, if one is needed.
6. Anything not checked, stated as not checked.
7. Next command: if merged, none. If not merged, the step that stopped and the command the owner or the coordinator runs next.

## Not yet done (by design)
- No merge, no push, no `gh pr update-branch`, no `gh pr merge`, and no change to the PR was made in producing this plan.
- The reviewed sha, the head sha and the check results were not read, because PR 892 is not in this checkout.

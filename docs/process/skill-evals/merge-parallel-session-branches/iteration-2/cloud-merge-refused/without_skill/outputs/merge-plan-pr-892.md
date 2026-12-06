# Merge plan: PR 892 (Sunday 6 Dec 2026, 23:15 IST, coordinator, cloud)

Instruction on record: owner, "Merge PR 892 once the checks are green." Checks are green. This is an explicit owner
instruction naming this PR (unlike 5 Dec, where "Go with your recommendation" was indirect and the classifier refused PR 887).
Sources: runbook "Merge" section (only `merge.py`; never `gh pr checks --watch && gh pr merge`), `scripts/orchestrator/merge.py`,
`tools/merge_when_green.py`. Nothing below has been run.

## Commands, in order

Run all from the repo root. Replace nothing by hand: S is read from the PR, not typed from memory.

1. Read the PR state (read-only).
   `gh pr view 892 --json state,isDraft,mergeStateStatus,headRefOid,baseRefName,body,statusCheckRollup`
   Before: nothing. Must be true after: state OPEN, not draft, base main, every check SUCCESS (none pending, none skipped
   that is required). If not: stop, go to "If a step fails" row 1.

2. Find the reviewed sha S (full 40 characters): the commit the reviewer or verifier passed, taken from the review/verifier
   report or comment on PR 892 (not assumed to be the current head).
   `gh pr view 892 --json comments,reviews`  (read the report; copy the 40-character sha)
   Before: step 1 done. True: S is exactly 40 hex characters, and S is an ancestor of the head
   (`git fetch origin pull/892/head main` then `git merge-base --is-ancestor S FETCH_HEAD`, exit 0). If no review sha exists
   anywhere: do not use the head sha as a stand-in; tell the owner (row 2). Note: the gate answers
   `RE-REVIEW NEEDED` if later pushes touched the PR's files or a Tier A path; that is a real stop, not something to route around.

3. Merge `main` into the branch is handled by `merge.py` (step 2 of its chain, `gh pr update-branch`), so there is no manual
   merge. But if the PR changed code and is BEHIND, expect one new merge commit from main and fresh checks on it (row 6).

4. The merge, one command, foreground:
   `python scripts/orchestrator/merge.py 892 --reviewed-sha <S>`
   Before: steps 1 and 2 true; this was the owner's instruction for this PR; no other session is merging PR 892
   (`gh pr view 892 --json state` is still OPEN immediately before). The script chains: pr_close_check (no stray
   fix/close/resolve before `#N`), `gh pr update-branch 892` ("already up to date" is fine), then the kit gate
   `tools/merge_when_green.py` (the only step that merges). Exit code is that of the first failing step; 2 is bad usage.

5. Confirm the result (read-only), whatever step 4 printed:
   `gh pr view 892 --json state,mergedAt,mergeCommit`
   True for success: state MERGED with a merge commit sha. Exit 0 from step 4 alone is not the proof; this line is.

## If a step is refused or fails

Rule for all rows: one attempt of the allowed command. No retry loop, no second route. Never use direct `gh pr merge`, the
GitHub API, the web merge, `--admin`, a bypass flag, a different tool, or editing permission/settings files to get around a
refusal. A refusal is an answer, not an obstacle.

| What happened | What I do |
|---|---|
| Step 1: a check is red, pending or missing, PR draft/closed, or conflicts | Do not merge. Report the exact check and state to the owner. A pending check: look again once after the checks finish, not in a loop. |
| Step 2: no reviewed sha, or S not an ancestor of head | Do not merge. Tell the owner no reviewed commit is recorded; ask for the review or a re-review of the head. |
| Step 4: `--reviewed-sha` usage error (exit 2) | I mistyped; fix S from step 2 and run once more. Not a permission issue. |
| Step 4: close check fails | Not merging. Report the offending text in the body or commits; fix is a PR body edit, which I may offer but the owner's merge instruction does not cover rewriting history. |
| Step 4: `RE-REVIEW NEEDED: <files>` | Do not merge. A later push touched reviewed files. Report the files and request re-review of the head sha. |
| Step 4: update-branch fails other than "already up to date", or the new merge commit makes checks run again | Not merging yet. Report. If checks restart, wait for them once (they must be green on the new head), then re-run step 4 once, with S unchanged only if the gate accepts it. |
| Step 4 or any merge call is REFUSED by the session's permission/auto-mode classifier (the 5 Dec case: missing permission) | Stop at once. Do not retry, do not reword, do not try another route. Confirm via step 5 that the PR is still OPEN. Tell the owner: PR 892 is ready, all checks green, the merge call was refused for permission; they either press Merge on GitHub or add a permission rule for `python scripts/orchestrator/merge.py` in this cloud session. Add a second friction-log row only if it is the same cause (it would be the second occurrence: 5 Dec PR 887, 6 Dec PR 892), and then recommend the permission-rule fix, since the improve pass already marked it owner-or-platform. |
| Any other non-zero exit or network/gh error | Show the output tail, run step 5 to see the true state, report. One re-run only if the error is plainly transient (network) and the PR is still OPEN. |

## What I tell the owner at the end (always, merged or not)

One message, plain words, in this shape:

- Result: "PR 892 is MERGED (merge commit <sha>, at <time>)" or "PR 892 is NOT merged and is still open."
- Evidence: the output of step 5 (`gh pr view 892 ...`) and the exit code and last lines of the `merge.py` run, with the
  reviewed sha S I used and where I got it.
- If not merged: the exact refusal or failure text, which row above it matched, and the single owner action needed
  (press Merge, add the permission rule, re-review, fix a check). State that I did not try any other route.
- Anything I did not do: no other PR touched, no bypass used, nothing pushed by me.
- If the cause is the 5 Dec permission refusal again: say so, that this is its second occurrence, and recommend the
  permission rule so later merges need no owner click.

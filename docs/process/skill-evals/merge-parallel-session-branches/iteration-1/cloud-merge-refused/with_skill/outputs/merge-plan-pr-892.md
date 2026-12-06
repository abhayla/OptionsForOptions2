# Merge plan: PR 892 (coordinator, cloud, Sunday 6 Dec 2026, 23:15 IST). Nothing has been merged yet.

Who allows this merge: the owner's words in this session: "Merge PR 892 once the checks are green"
(runbook "Merge"; lanes lesson 22 says merging into main stops for the owner, and here he has said it). His 5 Dec
"Go with your recommendation" was a weaker instruction, and the cloud classifier refused that call (friction row 5 Dec, PR 887).
Only road: `python scripts/orchestrator/merge.py 892 --reviewed-sha <40-char sha>`. Never: `gh pr merge`, the web page, an API call,
`gh pr checks --watch && gh pr merge`, the kit gate (`tools/merge_when_green.py`) called directly (hook merge_route_gate),
`--no-verify`, a force push. A single PR, so no overlap_gate, order or wave; the skill's steps 1, 6, 7 and 9 apply.

## Steps, in order

1. `git fetch origin`, then `gh pr view 892 --json headRefOid,baseRefName,state,isDraft,mergeStateStatus,headRefName`
   Before: nothing. After, must be true: state OPEN, not a draft, base is main. Write down headRefOid as HEAD892.
   If CLOSED/MERGED/draft or the base is not main: stop, tell the owner, do not continue.

2. `gh pr checks 892` (one read, no --watch)
   Must be true: every check passed (none pending, none failed). If any is red or pending: do not merge; report which and wait
   for the owner (he said merge when green; he did not say fix).

3. Find the reviewed sha: the full 40-character sha the reviewer or verifier passed (their reply or the PR review record).
   Must be true: it is 40 hex characters and equals HEAD892, or no later push touched the PR's files or a Tier A path
   (`git diff --stat <reviewed> HEAD892`). If I cannot find a reviewer-passed sha, or HEAD892 has files the review did not see:
   stop, report "no reviewed sha" or the changed files. I never use HEAD892 as the reviewed sha just to get past the gate.

4. Read the PR text: `gh pr view 892 --json body,commits`
   Must be true: no fix/close/resolve before `#N` except a whole `Fixes #N` line for a fully done issue; Spec-deviation block present
   (merge.py runs pr_close_check itself; this is the early look). If not: report; the owner decides, I do not edit his PR text.

5. Merge-audit rule (runbook "Merge"): only if main moved since the last audit (`git merge-base --is-ancestor origin/main <HEAD892>` fails):
   in a scratch worktree merge main into the branch, run the changed files' tests, then
   `python scripts/orchestrator/merge_audit.py <repo-dir> <branch-tip-before> origin/main <merged-head>`, and after any hand edit
   `python scripts/ruff_ratchet.py`. Exit 0 required. A new head needs a new review: go back to step 3.
   If main did not move: skip and say so.

6. THE MERGE: `python scripts/orchestrator/merge.py 892 --reviewed-sha <sha from step 3>`
   Must be true: steps 1-5 passed. Success = exit 0 AND the output shows the gate merging; exit code alone is not enough.

7. Confirm: `git fetch origin`, then `git merge-base --is-ancestor <HEAD892> origin/main` (exit 0), and
   `gh pr view 892 --json state,mergedAt,mergeCommit` (state MERGED). If either disagrees with the script output, report
   "not confirmed", never "merged".

## If a step is refused or fails (no second road)

- The cloud auto-mode classifier or a permission refuses the merge.py call (as on 5 Dec): stop. Do not retry, rephrase, split the
  command, or use `gh pr merge`, the kit gate, the API or the web route. Quote the refusal word for word. State: PR 892 unmerged,
  checks green, reviewed sha, HEAD892. The owner must press Merge on the PR page, or add a permission rule allowing
  `python scripts/orchestrator/merge.py *`. This is the 2nd occurrence of the class (friction-log row, status `recommended`), so I add a
  dated line to that row the same turn and recommend the permission rule again.
- `RE-REVIEW NEEDED`: stop. Report the files touched after the reviewed sha; a reviewer must pass the new head. No retry.
- merge.py exit 2 (bad usage, sha not 40 chars): correct the argument once; that is not a refusal of the merge.
- pr_close_check failed: stop; report the offending line; owner decides.
- `gh pr update-branch` failed (other than "already up to date"): stop; report; the branch needs a builder lane.
- Gate says checks not green or head moved: stop; redo steps 1-3 once; a second failure is reported, not repeated (run-discipline B1).
- Network or proxy failure: read once, report; no loop.

## What I tell the owner at the end (either outcome)

1. First line, one word: "Merged" only if step 7 confirmed both checks; otherwise "NOT merged" (or "merge ran, not confirmed").
2. The command I ran and its last output lines, or the refusal quoted word for word.
3. Table: PR 892 | head sha | reviewed sha | checks (result line) | merge.py exit | is-ancestor result.
4. Which words allowed it: his "Merge PR 892 once the checks are green".
5. If not merged: what is left (PR 892 open, green) and the one action for him: press Merge, add the permission rule, or get a
   re-review of the new head, as the case may be.
6. Friction row updated; anything else noticed goes as a deferred issue.

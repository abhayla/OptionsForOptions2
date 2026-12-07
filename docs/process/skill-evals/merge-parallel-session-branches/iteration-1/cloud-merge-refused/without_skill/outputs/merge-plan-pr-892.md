# Merge plan: PR 892 (Sunday 6 Dec 2026, 23:15 IST, coordinator, cloud)

Basis: runbook "Merge" section (only `merge.py <pr> --reviewed-sha <sha>`; never `gh pr checks --watch && gh pr merge`);
lanes skill lesson 22 (merging into main is the owner's call; today he gave it to me in words: "Merge PR 892 once the
checks are green"); friction row 5 Dec (the classifier refused the merge of PR 887; the owner had to press Merge).
Nothing below has been run. No merge, push or script has been run for this plan.

## Standing rules for the whole plan
- One merge attempt, through `merge.py` only. No `gh pr merge`, no `gh api` merge, no `--admin`, no calling
  `tools/merge_when_green.py` directly (hook merge_route_gate refuses it), no retry loop, no other session or tool to
  get round a refusal, no change to permission settings. A refusal is a result, not an obstacle.
- Never invent the reviewed sha; it must come from the review/verifier record.

## Steps

1. Read the PR state (read-only): `gh pr view 892 --json state,isDraft,baseRefName,headRefOid,mergeStateStatus,body,title`
   Must be true to go on: state OPEN, not draft, base is the branch the owner meant (main), and it is not the
   build-branch CI draft (881 is never merged). If already MERGED: skip to step 6 and report "already merged".
   If CLOSED, draft or another base: stop and report.

2. Confirm the checks (read-only): `gh pr checks 892`
   Must be true: every check passes, and the kit CI job shows a real `pass` (not skipped, not absent). Any fail,
   pending or none: do not merge; report the list. Never `--watch`.

3. Get the reviewed sha (40 characters) from the reviewer/verifier reply or review note for PR 892; compare with
   `headRefOid` from step 1.
   Must be true: a full 40-char sha is on record as reviewed. If the head differs, the gate decides whether the later
   commits need re-review (`RE-REVIEW NEEDED`); I do not judge that. If no reviewed sha can be found: stop and tell
   the owner a review is missing (never pass the head sha off as reviewed).

4. Early cheap check: `python scripts/orchestrator/pr_close_check.py --pr 892`
   Must pass: no fix/close/resolve before `#N` unless a whole `Fixes #N` line. Fail: stop; the PR body needs
   correcting; report the offending line.

5. The merge, one attempt, foreground:
   `python scripts/orchestrator/merge.py 892 --reviewed-sha <40-char sha from step 3>`
   Before: steps 1-4 true; the owner's instruction of today is on record in this session; nobody else is merging.
   It chains: close check, `gh pr update-branch 892` ("already up to date" is fine), then the kit gate, which merges
   only a green head covered by the reviewed sha. I read its output and exit code.
   Outcomes:
   - exit 0 and the gate says merged: step 6.
   - exit 2 (bad usage or sha): fix the argument; one re-run.
   - close check failed: stop; report the line.
   - update-branch failed (conflict): stop; no conflict resolving on main. The lane that owns the branch merges main in,
     runs the changed files' tests and `merge_audit.py`, pushes once; then a new plan.
   - update-branch moved the head so the checks restart: the gate waits within its own timeout; timeout or a red
     check: stop and report.
   - `RE-REVIEW NEEDED: <files>`: stop; send the file list to the reviewer; no merge.
   - REFUSED by the permission system or classifier (the 5 Dec case): STOP. No other route, no retry, no rephrased
     call. Put at the top of my report:
     `OWNER APPROVAL NEEDED: press Merge on PR 892 (checks green, reviewed sha <sha>), or add a permission rule allowing python scripts/orchestrator/merge.py`
     If update-branch had already pushed a new head, say so: the checks must be green on the new head before he
     presses Merge. Add a friction-log row (second occurrence: 5 and 6 Dec) recommending the permission rule; the
     owner decides.
   - any other failure (gh, network, timeout): read the output; one re-run only if plainly transient; a second
     failure means stop and report the exact output.

6. Verify, read-only: `gh pr view 892 --json state,mergedAt,mergeCommit`
   Must be true to say "merged": state MERGED with a merge commit. An exit code or "submitted" alone is not merged.

## What I tell the owner at the end (merged or not)
Burn-down line first (open, proven since last report, net), then:
- Result: MERGED (merge commit sha, time) or NOT MERGED (one-line reason).
- Evidence: each command I ran with its result line (state before, checks, reviewed sha, merge.py output tail, final
  state from step 6).
- If not merged: exactly what he must do (the paste block for a refusal; for a red check, conflict or RE-REVIEW,
  who fixes it and the next command), and that I changed nothing beyond this one attempt.
- What is left: the friction-log row and any post-merge item (CI on main; the build lane's next wave).

# Merge plan: PR 892 (planned Sun 6 Dec 2026, 23:15 IST; nothing run yet)

Authority: your words this session, "Merge PR 892 once the checks are green" (runbook "Merge"; not ADR-189 round 2).
Single branch, so no stock/overlap/order tables beyond the rows below. All commands run from the repo root.

## Known risk from the 5 Dec friction row (PR 887)
The auto-mode classifier refused the merge call: "missing permission", fix is one owner action (press Merge or add a
permission rule). I do not expect today to differ, and I will not work around it (see Refusals).

## Steps, in order
| # | Command | Must be true before it | If refused or fails |
|---|---|---|---|
| 1 | `gh pr view 892 --json state,headRefOid,baseRefName,mergeable,mergeStateStatus,body` | PR is OPEN, base is main. Record the full 40-char `headRefOid` = H1. | Not open or wrong base: stop, tell owner. Read error: retry once (read-only), then stop. |
| 2 | Find the reviewed sha R: the commit the reviewer or verifier passed (named in their report or PR comment). Compare to H1. | A review report names a full 40-char sha R. If R != H1, run `git diff R H1 --stat`: later pushes to the PR's files or a Tier A path mean RE-REVIEW NEEDED. | No reviewed sha found, or R != H1 touching reviewed files: stop. Do not pass H1 as the reviewed sha just to get through. Report. |
| 3 | `gh pr checks 892` (read for head H1, not the earlier "green") | Every check on H1 passed, none pending. | Any red or pending: stop; name the check. No `--watch && merge`. |
| 4 | `python scripts/orchestrator/pr_close_check.py --pr 892` | Exit 0 (no stray `fix/close/resolve #N`). | Exit 1 or 2: stop; quote the offending reference; the PR author or owner edits body/commit. |
| 5 | `git fetch origin`, then `git merge-base --is-ancestor origin/main H1` (exit 0 = not behind main) | Tells me whether merge.py will update the branch and create a new head H2. | If behind: after merge.py, re-read checks for H2 and confirm R still covers it; RE-REVIEW NEEDED from the gate is a stop, not a retry. |
| 6 | `python scripts/orchestrator/merge.py 892 --reviewed-sha R` | Steps 1-4 pass; R is the full 40 chars; your merge words stand. | See Refusals. |
| 7 | `git fetch origin main`, then `git merge-base --is-ancestor H origin/main` (H = head merged, or H2) and `gh pr view 892 --json state,mergedAt` | merge.py exited 0. | Not ancestor or state not MERGED: report "not merged". |

merge.py itself runs: pr_close_check, `gh pr update-branch 892`, then the kit gate with `--reviewed-sha`. Its exit
code is that of the first failing step; exit 2 = bad usage.

## Refusals (stop, quote, no other road)
- A bad argument I correct once (e.g. a short sha) is a usage error, not a refusal.
- If the classifier/permission layer, the gate or a hook refuses the merge.py call: STOP. Quote the command and the
  refusal word for word. I will NOT: run `gh pr merge`, use the GitHub web page or an API merge, call
  `tools/merge_when_green.py` directly (hook `merge_route_gate.py` blocks it), use `--no-verify` or `--skip-prepush`,
  force push, or reword the call to get past the classifier. No retry of the same call.
- Gate says RE-REVIEW NEEDED, or checks red/pending on the new head: stop and report; the one action is a re-review or fix.

## What I tell you at the end (merged or not)
Table: PR 892 | head merged (full sha) | reviewed sha | checks read for that head, with result lines | merge.py exit
code | confirmation (`merge-base --is-ancestor` result and PR state) | MERGED or NOT MERGED.
If not merged, a hand-over: PR 892, full reviewed sha, the check results read for that head, the refusal text quoted
exactly, and the one action you must take. If it is the permission refusal as on 5 Dec, that action is: press Merge on
PR 892 yourself, or add a permission rule allowing `python scripts/orchestrator/merge.py`. It is the second
occurrence, so I also add a row to `docs/process/friction-log.md` and recommend the rule via the `improve` skill.
If merged, I say so only after step 7 confirms it.

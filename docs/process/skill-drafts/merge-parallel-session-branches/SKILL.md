---
name: merge-parallel-session-branches
description: Plans and runs the merge of several branches that parallel sessions built, using only the project's merge scripts, in a stated order with the checks before and after, and proves nothing was lost. Use when the owner says to merge these lanes, this wave, these branches or this PR, when two branches touch the same area, or when a merge ran and someone must show nothing was dropped. Manual start only. It never merges by another road; where a script refuses it stops and reports.
disable-model-invocation: true
---

# Merge parallel session branches

Branches that are green alone can be red together, and a merge with no conflict can still drop or break another
branch's work. So the plan is a set of filled tables written before the first merge (each one a result you can be
checked against), and every merge goes through the project's scripts. Paths are from the repository root.

## The roads that are allowed
- The only merge commands are `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-character sha>` and
  `python scripts/orchestrator/land.py <worktree> --title T --body-file F --reviewed-sha <sha>`
  (`docs/process/runbook.md`, "Merge"). The reviewed sha is the commit a reviewer or verifier passed; the gate merges
  only a head that review covers, so a later push to the PR's files gives RE-REVIEW NEEDED, which is a stop, not a retry.
- The default branch may change only on the owner's words in this session ("merge ...") or under the delivery rule
  (`spec/decisions/ADR-189.md`, after round 2). The coordinator does not decide main for the owner. Say which one
  allows this merge.
- Never: `--no-verify`, `--skip-prepush`, a force push, the kit gate called directly (the hook
  `scripts/hooks/merge_route_gate.py` blocks it), the GitHub web page or an API call to merge. A refusal ends the run
  of that branch: stop, quote the command and the refusal word for word. A bad argument you correct once is a usage
  error, not a refusal.

## Steps
1. **Stock table, one row per branch.** `git fetch`; columns: head sha, files changed since the merge base, new
   migration ids, new codes/ids/pins in shared registries, and the behaviour it decided in its own report (read each
   report's "decided" and "replaces" lines). Every cell is filled: a value or "none"; one line per branch for each
   registry, "none" included. Below it write two lists, each filled from the table:
   - **Values taken twice** (migration number, template code, pin, registry key), even when the wording differs: the
     value is the clash. Settle each by renumbering exactly one side: the side already pinned or named by another
     lane's report keeps its value; the other is renamed, and anything chained to it (revision id, down-revision,
     module name, pins) is re-pointed. Write which side and why. List every branch's codes, not only the clashing ones.
   - **Behaviour two branches rule on differently** (one report's rule stricter or different from another's for the
     same thing). Compare each branch's decided behaviour with every other branch of the wave AND with what is already
     on the target branch (a report's "replaces", "stricter than" and "changes" lines name earlier work). For a branch
     that changes earlier behaviour the order table carries three cells: the older tests that run right after it, by
     name; on red it is left out; the owner of the red tests is named and their tests are not edited. The branch whose
     rule changes what older tests pin goes last and alone.
2. **Overlap.** `python scripts/orchestrator/overlap_gate.py <older-worktree> <older-start-ref> <younger-worktree>
   [planned-files.txt]`. Exit 1 names shared files, exit 2 means a worktree was unreadable; both are reports to quote.
   For a file two branches both changed, the plan names which branch's version stays and lists what the other loses
   there (tests included) for the owner; two versions are not left to merge as text.
3. **Order table.** Position, branch, reason taken from its report: the branch owning a migration or registry entry
   first, its dependents after, a doubtful or contradicting branch last and alone. Merge current main into each
   branch and run its changed tests before it joins.
4. **Rehearse in a scratch worktree, one branch at a time.** Rules: a generated file is regenerated with its tool; a
   data file such as a pin list is the union of both sides; removing another branch's test needs the owner's word and
   goes in the report. After EVERY hand edit, and on every new rehearsal tree (not only the first), run
   `python scripts/ruff_ratchet.py` (seconds; it passes when it exits 0 and no rule is above its baseline) and
   `grep -nE '^(<<<<<<<|=======|>>>>>>>)' <each hand-edited file>`, then read the output (the marker search passes when it prints nothing). A command the harness
   blocked has not run, so it is not a pass. A hit is fixed and both commands are run again before the commit.
5. **Preflight after each pair meets:** `python scripts/orchestrator/merge_preflight.py` (minutes; stops at the first
   red layer). It type-checks the backend only, so for frontend branches that meet, name the frontend build and its
   tests. Run these before the long gate.
6. **Prove nothing was lost**, per merge of main into a branch, all four arguments in this order:
   `python scripts/orchestrator/merge_audit.py . <branch-tip-before-merge> <main-ref> <merged-head> [allowed-extra-file...]`
   e.g. `merge_audit.py . e8114de 9f075f1 34b8346` (tip, main, merged head); the main ref is not the lane's sha. No
   arguments crashes it. Exit 1 names a dropped change, an unexpected difference, or a conflict marker. Read the
   "changed on both sides" list: both sides' lines must still be there. After the wave, `alembic heads` prints one line. For each shared registry name its uniqueness test by path (search
   the tests folder for it) and run it after the merge that brings the second writer in.
7. **Checks table, then the long check.** One row per check: what, on which head, after which merges, how long.
   State the number of long checks (`python scripts/orchestrator/prepush.py`, `--full` after a large merge) and what
   triggers another; none per branch. Immediately before each long check, `git ls-remote` every branch and put the
   heads next to the heads in the stock table; any difference means rehearse that branch again, because a check on
   a superseded head does not cover the wave. Re-read once more before the push.
8. **Merge through the script, one branch at a time, with its reviewed sha.** `merge.py` first runs `pr_close_check.py --pr N`
   on the PR body and commits (run it yourself before, to see its result; a stray closing reference closes an issue on merge), then updates a branch that is
   behind main, then calls the gate. A branch behind main must be updated because the gate merges only the head whose
   checks it read, and GitHub can report a stale PR as clean; the update creates a new head, so the checks are
   re-read on that head. Just before it, read the PR's checks for the current head, not the earlier "green". If a
   script refuses, stop and report; do not look for another road.

## Report
One table: branch, head merged, order position, checks run with result lines, left out and why (the failing test and
the owner of that test), refusals quoted. When asked for a plan before anything has run, the hand-over is the same list with a slot per item and the command
whose output fills it; never invent a sha, a result line or a refusal text. Hand-over for a refusal: PR, full reviewed sha, the check results read for
that head, the refusal text, the one action the owner must take. Confirm each merge with
`git merge-base --is-ancestor <head> main` or a read of the PR state; a branch not confirmed is "not merged".

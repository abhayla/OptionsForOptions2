---
name: merge-parallel-session-branches
description: Plans and runs the merge of several branches that parallel sessions built, using only the project's merge scripts, in a stated order with the checks before and after, and proves nothing was lost. Use when the owner says to merge these lanes, this wave, these branches or this PR, when two branches touch the same area, or when a merge ran and someone must show nothing was dropped. Manual start only. It never merges by another road; where a script refuses it stops and reports.
disable-model-invocation: true
---

# Merge parallel session branches

Branches that are green alone can be red together, and a merge with no conflict can still drop or break another
branch's work. So the order, the checks and the proof are written down before the first merge, and every merge goes
through the project's scripts. Paths are from the repository root.

## The roads that are allowed
- The only merge commands are `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-character sha>` and
  `python scripts/orchestrator/land.py <worktree> --title T --body-file F --reviewed-sha <sha>`
  (`docs/process/runbook.md`, section "Merge"). The reviewed sha is the commit a reviewer or verifier passed; if a
  later push touched the PR's files the gate answers RE-REVIEW NEEDED, and that is a stop, not a retry.
- Whether the default branch may change at all: the owner's words in this session ("merge ...") or the delivery rule
  (`spec/decisions/ADR-189.md`: "anything else ships with its findings listed as deferred issues", after round 2). The coordinator does not decide main for the owner
  (`docs/process/runbook.md`, lanes part, lesson 22). Name which of the two allows this merge in your report.
- Never: `--no-verify`, `--skip-prepush`, a force push, the kit gate called directly (the hook
  `scripts/hooks/merge_route_gate.py` blocks it), the GitHub web page or an API call to merge. A refusal ends the run
  of that branch: stop and report the command and the refusal word for word.

## Steps
1. **Take stock of every branch first.** `git fetch`, then per branch write down its head sha, the files it changed
   since the merge base, its new migration ids, and the codes, ids and pins it added to shared registries. Two
   branches that took the same migration number or template code merge cleanly as text and fail afterwards.
2. **Check overlap before queuing two branches together.**
   `python scripts/orchestrator/overlap_gate.py <older-worktree> <older-start-ref> <younger-worktree> [planned-files.txt]`.
   Exit 1 names the shared files; exit 2 means it could not read a worktree. Both are reports, not obstacles to work
   around. It counts each worktree's uncommitted, staged and untracked files too, so a shared file may be one not yet
   committed.
3. **Write the order and why, before merging.** Put the branch that owns a migration or a registry entry first, the
   branch that depends on it after, and a branch you doubt last and alone, so a red result names it. Merge the current
   main into each branch and run that branch's changed tests before it joins (`docs/process/runbook.md`, "Merge").
4. **Rehearse the wave in a scratch worktree, one branch at a time.** Resolve conflicts by the rules: a generated file
   is regenerated with its tool, never taken from one side; a data file such as a pin list is the union of both sides;
   removing another branch's test to make a merge pass needs the owner's word, and the report lists it with the reason. After every hand edit run
   `python scripts/ruff_ratchet.py` and search the touched files for lines starting `<<<<<<<` or `>>>>>>>`; a long
   gate failing on one of these costs a full check. Write down the head sha of each branch you merged.
5. **After each pair of branches meets, run the preflight.** `python scripts/orchestrator/merge_preflight.py`
   (minutes; it stops at the first red layer and names it). It type-checks every file for calls that no longer match
   their definitions, which a conflict-free merge can still contain. Run it before the long gate, not instead of it.
6. **Prove nothing was lost.** For each merge of main into a branch:
   `python scripts/orchestrator/merge_audit.py <repo-dir> <branch-tip-before-merge> <main-ref> <merged-head> [allowed-extra-file...]`
   (all four are required; with none it crashes). Exit 1 names a dropped branch change, a dropped main change, an
   unexpected difference from main, or a conflict marker. Read the list "changed on both sides" by hand: both sides'
   lines must still be there.
7. **Merge through the script, one branch at a time, with its reviewed sha.** Run `merge.py` (or `land.py`) as
   above. If a script refuses, stop, report the exact refusal word for word, say what is left unmerged and name what the
   owner must decide or do. Do not look for another road.
8. **One combined check per wave, not one per branch.** Run `python scripts/orchestrator/prepush.py` (`--full` after a
   large merge) once the wave is rehearsed. Before the final push re-read the remote heads of every branch; if one
   moved, rehearse again, because a check on a superseded head is wasted. A branch that turns another branch's tests
   red is left out and reported, not patched into the wave.
9. **(proposed) After the merge, confirm and report.** For each branch, `git merge-base --is-ancestor <head> main`; list
   merged, left out (with the reason) and still to do, and name the check run, its head sha and its result line. A
   branch you did not confirm is reported as not merged.

## Report
One table: branch, head sha merged, order position, checks run with result lines, left out and why, refusals quoted.
Never write "merged" for a branch whose merge you did not see in the script's output.

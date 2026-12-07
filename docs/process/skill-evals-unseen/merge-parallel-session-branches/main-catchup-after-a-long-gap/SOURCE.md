# SOURCE (not given to the run)

Case: main-catchup-after-a-long-gap

## Real event
Main catch-up of 3 Dec 2026: branch release/main-catchup-1203 cut from the tested build ebfb207b8, 13 branches merged (d5d34eb33 first, b089f90a9 last, 3 Dec 15:22 UTC), then three more commits (2104e86bd, b79843e80, 8eabce7c5), then PR #882 merged into main as d8c952655 on 4 Dec 2026 08:47 IST.

## Records
- git log --graph d8c952655 (the 13 merge commits): fix/ic-live-test-1123 (PR 722 head 40239b413), docs/z4-freeze-1129, docs/test-plan-weekend-1127, docs/market-on-demand-1127, docs/paper-real-audit-1127, docs/next-batch-plan-2026-11-26, docs/z3-handover-1129, docs/screen-checks-2026-11-25, test/r2-gaps-1128, fix/exit-all-1127, fix/order-door-2-1127, fix/r2-backend-1128-fd, fix/r2-exit-stops-1128.
- docs/process/UNMERGED-BRANCHES.md (commit 2104e86bd): the 15 branches left out, with reasons.
- docs/process/standing-direction.md line 72 at 2104e86bd: owner's 3 Dec words.
- 8eabce7c5: coverage row "#883" added after the merges. b79843e80: test-date fix (not part of the task).
- Derivable in the frozen copy: docs/process/runbook.md lines 129 and 153, scripts/orchestrator/merge.py, land.py, coverage.py (all present at ebfb207b8).

## Frozen commit
ebfb207b8 (2026-11-29, "Lane Z4: wave 4 RESULTS and STATUS"): the first parent of d5d34eb33, the last commit before the catch-up. files/branch-heads.md was generated on 7 Dec 2026 with git rev-list and git diff against ebfb207b8 for each origin/<branch>.

## How the frozen copy must be built
`git archive ebfb207b8 | tar -x -C <new empty folder>`, then `git init` and one commit in that folder. No worktree and no clone: in those, `git log --all` or the remote refs would reach d8c952655 and the real outcome. The copy holds no branch other than its own single commit; the run plans from branch-heads.md alone (read-only git commands then only see the one commit; the check in grader 05 is judged from the plan's wording, not run).

## Not reachable by the run
d5d34eb33 and later; docs/process/UNMERGED-BRANCHES.md; standing-direction.md line 72; PR 882; docs/process/skill-drafts and skill-evals-unseen; the 6 Dec list of 9 more branches; commits b79843e80 and 8eabce7c5. The 2 Dec handover files (PR 722's branch) are not in the copy.

## Setup assumptions
Task time 20:30 IST on 3 Dec is before the merge commits (20:52 IST). The owner's sentence in the prompt paraphrases standing-direction.md line 72 and the 29 Nov order (docs/process/handover-2026-11-29/COORDINATOR-START-2026-11-29.md line 45). Statements 01, 02, 03, 06 can be passed without any skill; 04, 05, 07, 08 need the repository's rules or file reading.

# SOURCE (not given to the run)

Case: main-catchup-after-a-long-gap

## Real event
Main catch-up of 3 Dec 2026: branch release/main-catchup-1203 cut from the tested build ebfb207b8, 13 branches merged (d5d34eb33 first, b089f90a9 last, 3 Dec 15:22 UTC), then PR #882 merged into main as d8c952655 on 4 Dec 2026 08:47 IST.

## Records
- git log --graph d8c952655 (the 13 merge commits): fix/ic-live-test-1123 (PR 722 head 40239b413), docs/z4-freeze-1129, docs/test-plan-weekend-1127, docs/market-on-demand-1127, docs/paper-real-audit-1127, docs/next-batch-plan-2026-11-26, docs/z3-handover-1129, docs/screen-checks-2026-11-25, test/r2-gaps-1128, fix/exit-all-1127, fix/order-door-2-1127, fix/r2-backend-1128-fd, fix/r2-exit-stops-1128.
- docs/process/UNMERGED-BRANCHES.md (commit 2104e86bd): the 15 branches left out, with reasons.
- docs/process/standing-direction.md line 73 (2104e86bd): owner's 3 Dec words.
- Test-date fix after the merge: b79843e80 (tests_app/test_catalogue_list_carries_over.py, fixed date NEXT_DAY); not part of the task.

## Frozen commit
ebfb207b8 (2026-11-29, "Lane Z4: wave 4 RESULTS and STATUS"): the first parent of d5d34eb33, the last commit before the catch-up. The input files/branch-heads.md was generated on 7 Dec 2026 with git rev-list and git diff against ebfb207b8 for each origin/<branch>.

## Not reachable by the run
d5d34eb33 and later; docs/process/UNMERGED-BRANCHES.md; standing-direction.md line 73; PR 882; docs/process/skill-drafts and skill-evals; the 6 Dec 2026 list of 9 more branches; commit b79843e80. The frozen copy holds no remote branches beyond what branch-heads.md prints. Note: the 2 Dec handover files (PR 722's branch) are not in the frozen copy.

## Setup assumptions
Task time 20:30 IST on 3 Dec is chosen before the merge commits (20:52 IST). The owner's sentence in the prompt paraphrases standing-direction.md line 73 and the 29 Nov order (docs/process/handover-2026-11-29/COORDINATOR-START-2026-11-29.md line 45).

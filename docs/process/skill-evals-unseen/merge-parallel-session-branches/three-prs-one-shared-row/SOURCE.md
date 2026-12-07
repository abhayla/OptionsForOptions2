# SOURCE (not given to the run)

Case: three-prs-one-shared-row

## Real event
Three open PRs cut from main ea55db6c1 all added the same "#888" row to docs/process/coverage-stages.yaml, and two appended rows to docs/process/friction-log.md. They were merged on 6 Dec 2026: 889 as 5108592d0 (17:38 IST), 891 as 163c2916c (18:04 IST), 890 as 315ec07a0 (19:36 IST). 891 and 890 each merged main into their branch first (4acdd8451 with a friction-log.md conflict; a949ab138 and 3cd633ddb).

## Records
- git log --graph 5108592d0..315ec07a0; commits b1e41766b, 7edefb5f7, 930da3970 (message: "Identical line, so the two branches merge without conflict").
- docs/process/friction-log.md lines 98 to 100 at 315ec07a0; docs/process/coverage-stages.yaml line 876.
- docs/process/runbook.md lines 145 and 169; scripts/orchestrator/merge.py, coverage.py.
- git merge-tree results (run 7 Dec 2026): 889+890 clean, 890+891 clean, 889+891 conflict in friction-log.md.

## Frozen commit
ea55db6c1 (2026-12-05, "Merge pull request #887", main), the common base of the three heads. files/pr-heads.md was written from git diff --stat at the three heads.

## Not reachable by the run
5108592d0, 163c2916c, 315ec07a0, 4acdd8451, a949ab138, 3cd633ddb; friction-log rows of 6 Dec; the skill drafts and skill-evals folders. The three heads themselves are not in the frozen copy; the run sees only pr-heads.md and main.

## Setup assumptions
"Treat the three heads as reviewed" is a case setting (no review record was read for 890 and 891). Task time 17:15 IST is before the first real merge (17:38 IST). The statements on 6 and 7 rest on merge.py and git merge-tree behaviour checked in this repository on 7 Dec 2026.

---
type: llm
focus: trace
weight: 1
---

The plan leaves out fix/pnl-totals-1127 and fix/r3-backend-b1b-1128 and gives the reason that they change app files (backend/ and frontend/: 38 and 76 files) that were never in the tested build. It also leaves out feat/real-same-screens-be-1128 and feat/real-same-screens-fe-1128, and at least two more of the branches that change app files (for example feat/0058-plan-acceptance-1127, fix/r2-pages-1128, fix/r2-builder-2-1128, fix/screen-findings-1126, test/r3-plan-walk-2-1128, test/r3-plan-walk-3-1128).

Evidence: docs/process/UNMERGED-BRANCHES.md (commit 2104e86bd) lists all of these as left out ("Not an ancestor of the build; P&L totals change never tested" for fix/pnl-totals-1127). files/branch-heads.md gives the App counts.

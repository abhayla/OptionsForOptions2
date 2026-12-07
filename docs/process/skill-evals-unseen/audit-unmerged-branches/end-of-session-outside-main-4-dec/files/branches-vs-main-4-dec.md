# Remote branches with patches not on main, 4 Dec 2026 midday

Main tip: d8c952655 (merge of pull request #882, release/main-catchup-1203, 4 Dec 08:47 +0530). Compared with
`git cherry d8c952655 <tip>` (lines starting with +). Only branches with at least one such patch are listed.

| branch | tip | last commit | patches not on main |
|---|---|---|---|
| chore/process-tooling-1127 | 77ff726ad | 2026-11-27 | 1 |
| feat/0058-plan-acceptance-1127 | f963ab6c2 | 2026-11-27 | 9 |
| feat/coordinator-core-1128 | 275994da6 | 2026-11-29 | 9 |
| feat/real-same-screens-be-1128 | 60f0f0efc | 2026-11-29 | 12 |
| feat/real-same-screens-fe-1128 | 8ddf15958 | 2026-11-29 | 15 |
| fix/pnl-totals-1127 | 4c82c88b7 | 2026-11-27 | 2 |
| fix/r2-builder-2-1128 | 3b9b1b930 | 2026-11-28 | 1 |
| fix/r2-pages-1128 | 8f3310625 | 2026-11-28 | 1 |
| fix/r3-backend-b1b-1128 | dfc8df5b9 | 2026-11-28 | 3 |
| fix/screen-findings-1126 | 92a13ce77 | 2026-11-27 | 3 |
| test/r2-plan-walk-1128 | 639cddb38 | 2026-11-28 | 5 |
| test/r3-plan-walk-2-1128 | 9416fccd8 | 2026-11-28 | 9 |
| test/r3-plan-walk-3-1128 | 0e0a1ea9e | 2026-11-29 | 16 |
| test/r3-plan-walk-4-1129 | ab8966a25 | 2026-11-29 | 3 |
| test/r3-proof-w2-1128 | 4eb860c74 | 2026-11-29 | 10 |
| fix/money-wording-stop-1204 | 4102bde39 | 2026-12-04 | 13 |

For fix/money-wording-stop-1204 (the branch this session is on): its own commits touch 26 files; 23 exist on main
with different content, 3 do not exist on main. The 13 commits, newest first:

- 4102bde39 style: ruff ratchet on the money-fix files
- 2aa84369c docs: regenerate openapi.json for the plan levels docstring (TR-074)
- 71c2a4484 ADR-330 (77): owner-approved plan sheet lines; greyed-box line reworded
- 06c925578 docs: friction row, a lane broke the cloud test database
- ce2d7022c docs: screen inventory row for the plan sheet's two new lines (TR-074)
- 5fe8fe753 fix: execute unknown result and own-stored exit list failure never say nothing was changed (F3, F5)
- 8334e650a fix: nothing after a stored paper order shows 'no order was placed' or a refusal (F1, F2)
- b5014c894 TR-074 round 2: typed box never emptied on a failed levels read; PUT test creates the plan first; le
- c1b37503d ADR-330 (77): a plan save with both percent and rupee for one level is refused
- 9a386d8e9 docs: friction row, build work started before the owner was asked (owner 4 Dec)
- fbbe1943a TR-074: plan sheet never loses a typed level (read-only derived box, clash line); API test
- ff2038fb8 TR-074: plan save refuses both boxes of one level (server)
- f2ac7852a fix: unknown paper/execute results never say 'Nothing was changed and no order was placed'

Not visible from here: any work that exists only on another machine (a local commit never pushed).

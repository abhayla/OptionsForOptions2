# Branches NOT merged into main on 3 Dec 2026 (code outside the tested build)

Main took the 2 Dec tested build (integration/weekend-r3-1129 at ebfb207b8), PR 722's branch and every docs-only branch. These branches hold code that was never in the tested build, so they were left out on purpose. Each needs its own review and the owner's word before it joins main.

| Branch | Commits not on main | Last commit | Why left out |
|---|---|---|---|
| `chore/process-tooling-1127` | 7 | 2026-11-27 | Code not in the tested build; needs review |
| `feat/coordinator-core-1128` | 9 | 2026-11-29 | Code not in the tested build; needs review |
| `feat/0058-plan-acceptance-1127` | 10 | 2026-11-27 | Code not in the tested build; needs review |
| `test/r3-plan-walk-3-1128` | 19 | 2026-11-29 | Test walk results plus test code; not part of the build |
| `fix/r2-pages-1128` | 1 | 2026-11-28 | Code not in the tested build; needs review |
| `test/r2-plan-walk-1128` | 9 | 2026-11-28 | Test walk results plus test code; not part of the build |
| `feat/real-same-screens-be-1128` | 15 | 2026-11-29 | Real = paper (R1/R2): kept out of the build by the owner's rule (ADR-330 (64)) |
| `feat/real-same-screens-fe-1128` | 19 | 2026-11-29 | Real = paper (R1/R2): kept out of the build by the owner's rule (ADR-330 (64)) |
| `fix/r2-builder-2-1128` | 1 | 2026-11-28 | Code not in the tested build; needs review |
| `test/r3-plan-walk-2-1128` | 12 | 2026-11-28 | Test walk results plus test code; not part of the build |
| `fix/r3-backend-b1b-1128` | 4 | 2026-11-28 | Code not in the tested build; needs review |
| `test/r3-proof-w2-1128` | 14 | 2026-11-29 | Test walk results plus test code; not part of the build |
| `fix/pnl-totals-1127` | 6 | 2026-11-27 | Not an ancestor of the build; P&L totals change never tested |
| `test/r3-plan-walk-4-1129` | 3 | 2026-11-29 | Test walk results plus test code; not part of the build |
| `fix/screen-findings-1126` | 3 | 2026-11-27 | Code not in the tested build; needs review |

Also not on main: the PC's local round-3 results (commit cfa3ebfb on the PC) and its 2 Dec final tally file; the PC session was inactive on 3 Dec, so they wait for the PC.

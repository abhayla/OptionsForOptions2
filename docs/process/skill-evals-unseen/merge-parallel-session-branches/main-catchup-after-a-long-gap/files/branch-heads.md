# Remote branches against the tested build (ebfb207b8), as of Thursday 3 December 2026, 20:30 IST

Numbers come from: git rev-list --count ebfb207b8..<tip> and git diff --name-only ebfb207b8...<tip>.
App = files under backend/ or frontend/. Tests = files under tests/, tests_app/, tests_browser/. Other code = scripts/, .claude/, spec/, requirements*.txt, .github/. Docs = everything else.

| Branch | Tip | Last commit | Commits ahead of the build | App | Tests | Other code | Docs |
|---|---|---|---|---|---|---|---|
| `fix/ic-live-test-1123` | `40239b413` | 2026-12-02 | 42 | 0 | 0 | 5 | 14 |
| `docs/z4-freeze-1129` | `15e898d99` | 2026-11-29 | 10 | 0 | 0 | 0 | 1 |
| `docs/test-plan-weekend-1127` | `e172957a7` | 2026-11-29 | 23 | 0 | 0 | 0 | 6 |
| `docs/market-on-demand-1127` | `a6ed4c04f` | 2026-11-27 | 3 | 0 | 0 | 0 | 1 |
| `docs/paper-real-audit-1127` | `d33bc1456` | 2026-11-27 | 2 | 0 | 0 | 0 | 2 |
| `docs/next-batch-plan-2026-11-26` | `ca8a979e1` | 2026-11-25 | 2 | 0 | 0 | 0 | 1 |
| `docs/z3-handover-1129` | `4a59d9f4c` | 2026-11-28 | 1 | 0 | 0 | 0 | 1 |
| `docs/screen-checks-2026-11-25` | `fe3e11dcc` | 2026-11-25 | 1 | 0 | 0 | 0 | 1 |
| `test/r2-gaps-1128` | `6b6263028` | 2026-11-28 | 2 | 0 | 0 | 0 | 1 |
| `fix/exit-all-1127` | `49c1d51d1` | 2026-11-27 | 1 | 0 | 0 | 0 | 1 |
| `fix/order-door-2-1127` | `f3e75bc74` | 2026-11-27 | 1 | 0 | 0 | 0 | 1 |
| `fix/r2-backend-1128-fd` | `1b47648d6` | 2026-11-28 | 1 | 0 | 0 | 0 | 1 |
| `fix/r2-exit-stops-1128` | `45ec4c949` | 2026-11-27 | 1 | 0 | 0 | 0 | 1 |
| `fix/r2-exit-stops-2-1128` | `d8addf262` | 2026-11-28 | 0 | 0 | 0 | 0 | 0 |
| `chore/process-tooling-1127` | `77ff726ad` | 2026-11-27 | 7 | 0 | 0 | 14 | 13 |
| `feat/coordinator-core-1128` | `275994da6` | 2026-11-29 | 13 | 0 | 1 | 7 | 7 |
| `feat/0058-plan-acceptance-1127` | `f963ab6c2` | 2026-11-27 | 10 | 7 | 3 | 0 | 2 |
| `test/r3-plan-walk-3-1128` | `0e0a1ea9e` | 2026-11-29 | 19 | 29 | 179 | 0 | 198 |
| `fix/r2-pages-1128` | `8f3310625` | 2026-11-28 | 1 | 2 | 0 | 0 | 1 |
| `test/r2-plan-walk-1128` | `639cddb38` | 2026-11-28 | 9 | 0 | 30 | 0 | 69 |
| `feat/real-same-screens-be-1128` | `60f0f0efc` | 2026-11-29 | 15 | 13 | 22 | 0 | 2 |
| `feat/real-same-screens-fe-1128` | `8ddf15958` | 2026-11-29 | 19 | 41 | 2 | 0 | 2 |
| `fix/r2-builder-2-1128` | `3b9b1b930` | 2026-11-28 | 1 | 5 | 0 | 0 | 1 |
| `test/r3-plan-walk-2-1128` | `9416fccd8` | 2026-11-28 | 12 | 29 | 128 | 0 | 129 |
| `fix/r3-backend-b1b-1128` | `dfc8df5b9` | 2026-11-28 | 4 | 76 | 12 | 1 | 8 |
| `test/r3-proof-w2-1128` | `4eb860c74` | 2026-11-29 | 14 | 0 | 61 | 0 | 170 |
| `fix/pnl-totals-1127` | `4c82c88b7` | 2026-11-27 | 6 | 38 | 21 | 1 | 4 |
| `test/r3-plan-walk-4-1129` | `ab8966a25` | 2026-11-29 | 3 | 0 | 84 | 0 | 48 |
| `fix/screen-findings-1126` | `92a13ce77` | 2026-11-27 | 3 | 5 | 4 | 1 | 2 |

## Files of the small branches (up to 12 files; the others are counted above)

### `docs/z4-freeze-1129`
- docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md

### `docs/test-plan-weekend-1127`
- docs/process/owner-questions-2026-11-28.md
- docs/process/test-plan-2026-11-27-addendum.md
- docs/process/test-plan-2026-11-27.md
- docs/process/test-plan-2026-11-30.md
- docs/process/test-plan-weekend-2026-11-28.md
- docs/process/x2-results-2026-11-28.md

### `docs/market-on-demand-1127`
- docs/design/market-on-demand-2026-11-27.md

### `docs/paper-real-audit-1127`
- docs/design/one-exit-door-2026-11-27.md
- docs/design/paper-real-audit-2026-11-27.md

### `docs/next-batch-plan-2026-11-26`
- docs/design/next-batch-2026-11-26/PLAN.md

### `docs/z3-handover-1129`
- docs/design/next-batch-2026-11-26/RESULTS-lane-z3.md

### `docs/screen-checks-2026-11-25`
- docs/process/screen-checks-2026-11-25.md

### `test/r2-gaps-1128`
- docs/design/next-batch-2026-11-26/RESULTS-lane-tf.md

### `fix/exit-all-1127`
- docs/design/next-batch-2026-11-26/RESULTS-lane-u2.md

### `fix/order-door-2-1127`
- docs/design/next-batch-2026-11-26/RESULTS-lane-k2.md

### `fix/r2-backend-1128-fd`
- docs/design/next-batch-2026-11-26/RESULTS-lane-fd.md

### `fix/r2-exit-stops-1128`
- docs/design/next-batch-2026-11-26/RESULTS-lane-fa.md

### `fix/r2-exit-stops-2-1128`
(no files: the tip is already in the build)

### `fix/r2-pages-1128`
- docs/design/next-batch-2026-11-26/RESULTS-lane-fc2.md
- frontend/src/components/strategy/PayoffChart.vue
- frontend/tests/payoff-chart-teardown-r2-fc2.test.js

### `fix/r2-builder-2-1128`
- docs/design/next-batch-2026-11-26/RESULTS-lane-fb2.md
- frontend/src/components/strategy/SaveDraftBar.vue
- frontend/src/lib/sharedStateText.js
- frontend/src/pages/StrategyBuilderPage.vue
- frontend/tests/builder-ux-r2-fb2.test.js
- frontend/tests/cancelled-stops-page-r2-fb2.test.js

### `fix/screen-findings-1126`
- backend/ofo/outcome/money.py
- backend/ofo_app/routes/outcome.py
- docs/design/next-batch-2026-11-26/RESULTS-lane-r.md
- docs/design/next-batch-2026-11-26/owner-questions-lane-r.md
- frontend/src/components/strategy/MoneySummary.vue
- frontend/src/pages/StrategyBuilderPage.vue
- frontend/tests/price-basis-d15-d17-d18.test.js
- spec/requirements/REQ-109.md
- tests/outcome/test_price_basis_d15_d17.py
- tests_app/reply_inventory.py
- tests_app/test_outcome_exit_seen_d15.py
- tests_app/test_outcome_price_basis_d15.py

# Defect answer: CI red twice on build/seq-chunk-2 (runs 40055277230 and 40057317750), Sat 24 Oct 2026

Prior finding check (skill steps 1-3): two word sets searched (`new answer state reader e2e`; `enum value added consumer
switch missed`). Nearest is `last-live-answer-kept-after-drop` (unguarded), a different mechanism (liveness read from the
answer object). No finding matches, so this is a NEW finding; the "guarded check missed" path does not apply.

Note on the two reds: run 40057317750 is on 3d23abe, a handover-only commit on top of 4a08ce0. Nothing was fixed between
the two runs, so the second red is the same defect re-run, not a second defect.

## 1. Root cause (one sentence)
Row 21d added `FROM_ENTRIES` to the outcome's answer states and updated only the one reader it was looking at
(`StrategyBuilderPage.applyOutcome`), so the other readers of that state and the e2e specs that assert the old behaviour
(priced legs + dropped socket = `NOT_CONNECTED`) still encode a world with only three states, and nothing forced a
reader-by-reader walk of the new state.

## 2. Class and size (counted before the fix)
Class: a consumer of an enumerated server answer state that is written as a list of literals (`=== 'COMPUTED'`,
`['COMPUTED','NOT_CONNECTED','REFUSED']`) instead of one table keyed by the server's full state set. When the server adds
a state, each such reader silently treats it as "other" (dropped, unlabelled, or not live), and each spec that asserts the
old outcome of a scenario goes stale. Rule it breaks: builder-brief standing item "lists every answer state ... and what
each does" (run-discipline C2).

Counts (run in REPO, HEAD 3d23abece):
- `grep -rnE "'(COMPUTED|NOT_CONNECTED|REFUSED)'" frontend/src/composables/useStrategyLive.js frontend/src/components/live frontend/src/lib/execute.js frontend/src/pages/StrategyBuilderPage.vue`
  gives 8 reader lines in 4 files (useStrategyLive.js x2, LiveStrategyCard.vue x3, execute.js x1, StrategyBuilderPage.vue x2).
- `grep -rlE "FROM_ENTRIES|from-entries" frontend/src` gives 1 file (StrategyBuilderPage.vue). So 1 of 4 reader files
  knows the new state; 3 of 4 do not.
- E2E specs asserting the old not-live outcome: `grep -rlE "state[^\n]{0,20}'NOT_CONNECTED'" frontend/e2e` gives 4 files;
  3 failing tests drive the outcome route (strategy-live.spec.ts :64 and :136, live-strategies.spec.ts :85) = the 6
  failures (3 tests x 2 viewports). index-view.spec.ts is the index screen's own NOT_CONNECTED, unrelated.

Real product gaps in the unconverted readers (not only stale specs):
- `useStrategyLive.js:45 isOutcome` lists three states. Probe (real function text read from the file, run with node):
  `COMPUTED true / FROM_ENTRIES false / NOT_CONNECTED true / REFUSED true`. A pushed FROM_ENTRIES (the server does push
  it: tests_app/test_strategy_live_push.py::test_an_ended_session_answers_from_entries_on_the_rest_route_and_the_push_computation)
  is treated as "other" and goes to `onMessage`, never `onPush`: the page/card never applies it and the socket never
  reports `live` for it.
- `LiveStrategyCard.vue:100-104`: FROM_ENTRIES is not `notConnected`, not `refused`, not `COMPUTED`. After a drop the card
  is paused (via `down`) but the `live-status-label` line shows only for notConnected/refused, so the from-your-prices
  label and REQ-049 AC-5 message never appear. That is why live-strategies.spec.ts waits for a label that cannot show.
- `execute.js:27 isLiveOutcome` accepts only COMPUTED: correct and fail-closed for FROM_ENTRIES, but by accident, not by a
  stated rule.

## 3. Failing test first
New file `frontend/tests/outcome-states.test.js` (vitest, same style as strategy-live.test.js). The state list is read
from `docs/api/outcome.openapi.json` (not typed in the test). Asserts:
1. For every state S in the openapi enum: `isOutcome({state: S, legs: []})` is exactly `true`.
2. A table `state -> expected` (from REQ-077 AC-9, REQ-049 AC-4/AC-5, ADR-068) through the real `LiveStrategyCard` with a
   socket that pushes S then drops: FROM_ENTRIES shows `live-status-label` with the server's `status_label` text,
   `data-paused="true"`, no `live-spot`; COMPUTED shows figures.
3. `isLiveOutcome` is true only for COMPUTED with every leg unlabelled, exact booleans per state.
Red it prints today: assert 1 for FROM_ENTRIES: expected true, received false (observed via the probe above); assert 2:
`Unable to find [data-testid="live-status-label"]` (predicted from LiveStrategyCard.vue:131, not observed). vitest could
not be run: the checkout has no node_modules.

## 4. The fix for the class
One reader table, one path: new `frontend/src/lib/outcomeState.js` exporting
`OUTCOME_STATES = { COMPUTED: {live: 'if-unlabelled', label: false}, FROM_ENTRIES: {live: false, label: true},
NOT_CONNECTED: {live: false, label: true}, REFUSED: {live: false, label: true} }` and helpers `isOutcome`, `isLiveState`,
`showsStatusLabel`. `useStrategyLive.isOutcome`, `LiveStrategyCard` (notConnected/refused/showFigures),
`execute.isLiveOutcome` and `StrategyBuilderPage.applyOutcome` read it. An unknown state fails closed (not live, status
label shown if present, never figures).
Then update the 3 specs per REQ-077 AC-9 (the spec wins; do not revert 21d): with priced legs and a dropped socket the
expected answer is FROM_ENTRIES with the AC-5 message, `data-state="from-entries"`, the labelled At Expiry table, no live
numbers. Keep the NOT_CONNECTED assertions only for a leg set with an unpriced leg (test_strategy_live_push.py:787/844
already pin that server side). No number is computed in the browser (ADR-008); wording stays decision-support.

## 5. The one real-data proof
Run the two e2e files on the recorded replay (real recorded Kite frames, `LEGS[project]`) after the fix:
`npx playwright test e2e/strategy-live.spec.ts e2e/live-strategies.spec.ts` on both viewports. Expect 6 of 6 green, with
`data-state=from-entries` and the card label text equal to the REST `status_label`. Backend half is already real-data:
REQ-077 AC-3 strikes 23000/23200 CE (entries 81.30/30.00, lot 65) in tests/outcome/test_from_entries.py. Re-run the section 2
greps after the fix: the readers naming FROM_ENTRIES should go from 1 file to the table plus its readers, and the literal
comparisons outside the table to 0. Not run here (desk task, no Playwright backend).

## 6. What changes so the next one is caught
- Structural: the single table above; readers import it, so a new state is added in one place.
- Detection: `outcome-states.test.js` compares the table's keys to the openapi enum (fails when the server adds a state
  and the table does not), plus a repo-scan test that fails when any file under `frontend/src` compares `.state ===`
  against an outcome literal outside the table (fails closed on shapes it cannot resolve, per the builder-brief detector
  item). Backend twin: a test in `tests/outcome/` that every `OutcomeState` member is in the route's Literal and in
  `docs/api/outcome.openapi.json`.
- Process: extend the builder-brief standing item on answer states with "a new member of an answer enum: list every reader
  (grep the literal) and every e2e spec asserting the scenario; the PR names them". Row 21d's brief listed the server
  states but not the readers.
- Finding file to write (not written, desk task): `knowledge/findings/answer-state-added-readers-not-walked.json`, status
  `unguarded` until the two tests land, then `guarded`; model on last-live-answer-kept-after-drop.json (the skill's named
  model second-state-builder-drops-fields.json does not exist in this checkout). Then
  `python scripts/orchestrator/regen.py . --only build_findings_index.py` and `python tools/build_findings_index.py --check`.
- Process drift: the handover diagnosed the cause correctly, yet the branch went red twice with nothing fixed between.
  Fix-first is a one-item PR with a local run of the 3 specs before push.

## Evidence table
| Claim | Evidence (command run this turn + result) |
|---|---|
| No existing finding of this class | find_similar_findings.py, two word sets: top hits last-live-answer-kept-after-drop (different mechanism) and unrelated ones |
| isOutcome drops FROM_ENTRIES | node probe on the real function text: `FROM_ENTRIES false` |
| 1 of 4 reader files knows FROM_ENTRIES | `grep -rlE "FROM_ENTRIES\|from-entries" frontend/src` -> StrategyBuilderPage.vue only |
| 8 reader lines in 4 files | the literal grep, output listed in this session |
| Card shows no label for FROM_ENTRIES | code read, LiveStrategyCard.vue:100-131 (not run) |
| Red/green test and Playwright proof | NOT run: no node_modules, no Playwright backend in the checkout |

# Defect answer: CI red on build/seq-chunk-2 (runs 40055277230, 40057317750)

Spec basis: REQ-077 AC-9 (no live data + every leg priced -> At Expiry "From your prices - no live data"); REQ-049 AC-4/AC-5 (no number shown as live; the "Live market data disconnected. Last updated: ..." message when live data drops); ADR-077 (a fallback request is the not-live case); ADR-085 (unpriced leg never computed). No SPEC CHANGE: the code of 21d matches AC-9; the readers and their tests do not.

## 1. Root cause (one sentence)
Row 21d put a new answer state, FROM_ENTRIES, in front of every "no live data" exit (`outcome_response` at routes/outcome.py:491 and :504, `build_outcome` at service.py:475), so a drop with every leg priced no longer answers NOT_CONNECTED, but the readers of that answer (the 2 e2e files whose 3 tests wait for `state == 'NOT_CONNECTED'` on the real replay server, and `LiveStrategyCard.vue`, which shows the AC-5 message only for NOT_CONNECTED) were never walked, and the only tests that run the real server on priced legs are Playwright, which neither the builder nor `tools/ci_local.py` runs.

Not a flake and not a spec conflict: the handover's guess is right. 4a08ce0 and 3d23abe are both red for the same reason (3d23abe is a handover-only commit; nothing was fixed between them).

## 2. Class and size
Class: a value is added to a closed set of answer states (`OutcomeState`, mirrored by the API `Literal["COMPUTED","FROM_ENTRIES","NOT_CONNECTED","REFUSED"]`), and a reader that compares to the OLD values by literal string is not updated. The readers' own unit tests stub the old value (vitest fixtures send `NOT_CONNECTED` by hand), so they stay green. Only the real server, in Playwright, shows the difference. It is the same shape as the finding `local-ci-mirror-runs-a-subset` (a green local check that does not run the failing layer); no finding yet covers "new answer state, unwalked readers".

Size, by commands run in the checkout (read-only):

```
# A. product code that branches on an outcome state literal
grep -rnE "(\.state|\?\.state) *[!=]==? *'(COMPUTED|NOT_CONNECTED|REFUSED|FROM_ENTRIES)'" frontend/src   -> 10 lines
```
Of those 10, the ones that read the OUTCOME answer: StrategyBuilderPage.vue:149-151 (knows FROM_ENTRIES), LiveStrategyCard.vue:100/103/104 (does NOT: for FROM_ENTRIES `notConnected` is false, so `live-status-label` is not rendered and the AC-5 message is hidden), useStrategyLive.js:194 and execute.js:27 (COMPUTED only; safe, a FROM_ENTRIES push is correctly not "live"). tracking.js:71 and useChainLive.js:91 read other endpoints' answers (not affected). So 1 of 4 outcome readers is a real product miss (LiveStrategyCard).
```
# B. e2e specs that wait for NOT_CONNECTED from /api/strategies/outcome on the real replay
grep -lE "state === 'NOT_CONNECTED'" frontend/e2e/*.ts   -> strategy-live.spec.ts, live-strategies.spec.ts
   (strategy-live.spec.ts:64 and :136, live-strategies.spec.ts:85; x2 viewports = the 6 failures)
# C. e2e specs asserting page state 'not-connected'
grep -lE "data-state', 'not-connected'" frontend/e2e/*.ts -> strategy-live.spec.ts, strategy-states.spec.ts
```
strategy-states.spec.ts:52 stayed green only by accident (the plain preview API has no provider and no stored catalogue, so `from_entries` returns None for the unknown contract). It is the same stale assumption, one catalogue change from red.
```
# D. server paths that now try from_entries first
grep -n "from_entries(" backend/ofo_app/routes/outcome.py backend/ofo/outcome/service.py | grep -v "def "   -> 3 sites (outcome.py:491, :504; service.py:475)
grep -rn "outcome_response\|build_outcome(" backend --include=*.py | grep -v "def "   -> REST route, live_push.py:133, leg_edit.py:399 (all inherit the new answer)
```
Total to walk: 3 failing e2e tests (+1 latent), 1 product reader (LiveStrategyCard), 3 server exits, 3 server consumers. Small and finite.

## 3. Failing test first
Two tests, both red before the fix.

a) `frontend/tests/live-strategy-card-states.test.js` (vitest; mounts `LiveStrategyCard` with a REST answer built from a real fixture such as `tests/fixtures/outcome-condor.json`, as strategy-table.test.js already does). For state FROM_ENTRIES with `status_label = "Live market data disconnected. Last updated: 09:20:09 AM. ..."` and the socket down, assert `[data-testid=live-status-label]` has exactly that text, `[data-testid=live-spot]` count is 0, and `data-paused="true"`. Red today: `Unable to find [data-testid="live-status-label"]`.

b) A state-coverage test that proves the class, not the instance: `tests/outcome/test_state_readers.py` (domain, no DB). For every member of `OutcomeState` it asserts the name appears in each file of a reviewed list of readers (StrategyBuilderPage.vue, LiveStrategyCard.vue) or in that file's reviewed "ignores on purpose" entry (execute.js, useStrategyLive.js: COMPUTED-only by design). Red today: `FROM_ENTRIES not handled in frontend/src/components/live/LiveStrategyCard.vue (not in READERS_IGNORING)`. It also asserts the e2e specs of B/C get the not-live answer through one shared helper (below), so a stale literal cannot hide.

## 4. Fix for the class
1. LiveStrategyCard: show `status_label` for NOT_CONNECTED and FROM_ENTRIES; keep `showFigures` COMPUTED-only (REQ-049 AC-4: a from-your-prices answer is never live).
2. One place names the "not live" states: `frontend/src/lib/outcomeState.js` exporting `isNotLive(state)`, used by LiveStrategyCard and StrategyBuilderPage; the e2e specs import a `support/not-live.ts` helper (`notLiveAnswer(answers)`) instead of repeating `a.state === 'NOT_CONNECTED'` (the one code path every reader passes, run-discipline C3).
3. Update the three e2e tests to what AC-9 + AC-5 now say for priced legs: after the drop the REST answer has `state FROM_ENTRIES`, `status_label` matches AC5, page `data-state` is `from-entries`, `status-label` equals the server's label, `data-live` is `down`, the table IS shown but labelled "From your prices - no live data" with no live column (replace "strategy-table count 0" at strategy-live.spec.ts:117 and :183). Keep one NOT_CONNECTED assertion per spec on a leg set with an unpriced leg (ADR-085), so the pure not-connected state is still proved on the real server. Keep the ADR-086 leg-name assertions (FROM_ENTRIES legs carry symbols too).
4. strategy-states.spec.ts:52: make the not-connected case explicit (an unpriced leg) so it does not depend on an empty catalogue.
Do NOT fix it by making `from_entries` return NOT_CONNECTED again or by narrowing AC-9: the spec says the numbers show.

## 5. One real-data proof
Run the real replay stack (APP_ENV=test, OUTCOME_REPLAY=1, recorded 2026-10-08 frames) with the legs of strategy-live.spec.ts desktop (NSE_FO:44626 SELL / NSE_FO:44630 BUY, priced at the replay LTP). POST `/api/strategies/outcome` with `fallback=true` and read the JSON: expect `state=FROM_ENTRIES`, `status_label` matching AC5 with the last-update time, every `legs[*].ltp == null`, table present. POST the same legs with one `planned_entry` null: expect `state=NOT_CONNECTED`. Then run `npx playwright test e2e/strategy-live.spec.ts e2e/live-strategies.spec.ts e2e/strategy-states.spec.ts` on both projects (CI, or locally with the copied-Chromium method in lessons.md 2026-10-19): 0 failed (today 6). The DB suite stays green (it is green today).

## 6. What to change so the next one is caught
- A finding `knowledge/findings/new-answer-state-readers-not-walked.json` (class, the 4a08ce0 / 3d23abe evidence, detection).
- The structural test 3(b): adding a member to `OutcomeState` (or the API `Literal`) without a matching entry for each reader fails in the domain suite, which `python tools/ci_local.py` runs; today `tools/ci_local.py` has no Playwright step at all (grep returned nothing).
- A vitest "one fixture per state" loop over the OpenAPI enum (`docs/api/outcome.openapi.json`): mount each reader with each state; an unknown state renders a visible "unreadable answer" instead of falling through silently (the fall-through is why LiveStrategyCard shows no label).
- Builder-brief checklist (run-discipline C2, "every answer state"): a brief that adds or re-routes an answer state must list `grep -rn "<OLD_STATE>" frontend/e2e frontend/src frontend/tests` and name each e2e spec to run; the orchestrator runs those specs before merging into build/seq-chunk-2.
- Process: add a path-triggered Playwright run (or a required local run) for changes under `backend/ofo/outcome/**` and `backend/ofo_app/routes/outcome.py`, per finding `ci-path-filter-misses-dependency-change`; two CI rounds were lost here.

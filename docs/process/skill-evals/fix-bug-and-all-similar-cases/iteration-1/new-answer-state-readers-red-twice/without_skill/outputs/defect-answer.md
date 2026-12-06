# Defect answer: CI red on build/seq-chunk-2 (runs 40055277230 and 40057317750)

Everything below comes from the checkout at 3d23abece. No file under backend/ or frontend/ was changed.

## 1. Root cause (one sentence)
Row 21d made the answer for "socket dropped, every leg has a planned entry" change from NOT_CONNECTED to the new FROM_ENTRIES state (`backend/ofo/outcome/service.py` `from_entries`, `OutcomeState.FROM_ENTRIES`), but only the backend tests were moved to the new answer (fix round 6d4ae53fc touched 6 files, 0 under `frontend/`), so the browser readers of the answer state and the Playwright specs that assert the old answer were never updated, and the Playwright job is not in the local gate.

Run 40057317750 (3d23abe) is red for the same reason as 40055277230 (4a08ce0): 3d23abe is a handover-only commit, so nothing was fixed between the two reds.

## 2. Class and size
Class: a new value is added to a closed set (the outcome `state`: COMPUTED / NOT_CONNECTED / REFUSED), and the consumers that branch on that set are fixed one at a time (backend tests, builder page) instead of every consumer being found by a search. The consumer nobody listed silently falls to its "else" branch, or is red in CI.

Size, counted by command (run in the checkout):
```
grep -rnE "(state|msg\.state|push\.state|body\.state) *(===|!==|==) *'(COMPUTED|NOT_CONNECTED|REFUSED)'|\['COMPUTED'" frontend/src
```
10 branch sites in 8 files; 2 belong to other answers (chain, tracking) and are out of the class:
- Handles FROM_ENTRIES: `frontend/src/pages/StrategyBuilderPage.vue:150` (the only one).
- Outcome readers that do not know it (the class): `composables/useStrategyLive.js:45` (`isOutcome` allow-list of three, so a FROM_ENTRIES push is not recognised as an outcome at all), `useStrategyLive.js:194` (`state === 'COMPUTED'`), `components/live/LiveStrategyCard.vue:100,103,104` (FROM_ENTRIES is neither paused nor shown: no figures and no not-live label), `lib/execute.js:27` (`isLiveOutcome`; fails closed, so safe by luck, but unpinned).
- Out of class: `useChainLive.js:91`, `lib/tracking.js:71`.
- Old specs asserting the old answer: `grep -nE "a\.state === 'NOT_CONNECTED'|data-state', 'not-connected'" frontend/e2e/strategy-live.spec.ts frontend/e2e/live-strategies.spec.ts` gives 7 lines in 2 files (strategy-live 110, 111, 113, 176, 183; live-strategies 111, 112). They cover the 3 failing tests (strategy-live :64 and :136, live-strategies :85) x 2 viewports = the 6 failures. Their drafts carry `planned_entry` on every leg (`strategy-live.spec.ts:22-27`, `live-strategies.spec.ts:33`), which is exactly the FROM_ENTRIES condition. 13 e2e specs build legs with `planned_entry`, so any spec that drops the socket is exposed.
- Local gate: `grep -c -iE "playwright|e2e" tools/ci_local.py` prints 0, so the pre-push check never runs these specs.

## 3. Failing test to write first
File: `frontend/tests/outcome-states.test.js` (vitest, no browser; sibling of `frontend/tests/strategy-live.test.js`).
Asserts, for every state in the server contract (the `Literal[...]` at `backend/ofo_app/routes/outcome.py:392`, exported to a JSON fixture): `isOutcome({state: S})` is true; `LiveStrategyCard` given a FROM_ENTRIES answer shows the not-live status label and the from-your-prices label (`data-paused` true, no figures); `isLiveOutcome` is false for it.
Prints red today (expected): `isOutcome({state:'FROM_ENTRIES'}) -> expected true, received false`, plus the card test failing on the missing label.
A second test, `tests/test_outcome_state_readers.py` (backend side), fails when any member of `OutcomeState` is missing from the reader table (section 6).
Then rewrite the three e2e expectations to the new truth (REST answer FROM_ENTRIES, `data-state='from-entries'`, status label still AC5, from-your-prices output label, At Expiry table shown, no LTP) and keep one e2e where a leg has no entry and the answer stays NOT_CONNECTED, so both branches are pinned.

## 4. The fix for the class
1. One reader table: a single frontend module (`lib/outcomeState.js`) that exports the states and, per state, what a screen does (numbers shown, live, paused, label source). `isOutcome`, `LiveStrategyCard`, `StrategyBuilderPage` and `isLiveOutcome` read it; no screen compares to a bare state string. A new state means a new row, and a missing row throws in test instead of falling to an else.
2. Add FROM_ENTRIES to the table: not live, At Expiry numbers allowed, status_label shown, paused true for the live card.
3. Update the 3 e2e tests (section 3).
4. Put the Playwright specs for the live/drop screens in the local gate (a named `ci_local` step), so the dropped-socket specs run before push.

## 5. One real-data proof
Run the replay API and the two red specs against the recorded 2026-10-08 data CI uses (same command as the CI job): `npx playwright test e2e/strategy-live.spec.ts e2e/live-strategies.spec.ts`, both viewports. Expected: 0 failed of 6. In the same run read back the real REST answer after the kill: `state == "FROM_ENTRIES"`, `status_label` matches AC5, every `legs[*].ltp` null. Also load the live-strategies page with the real push of a FROM_ENTRIES answer (the session-ended case in `tests_app/test_strategy_live_push.py`) and read the card's `data-paused`.

## 6. What changes so the next one is caught
- Structural: the reader table (section 4) plus a test that enumerates `OutcomeState` (backend) and the `Literal` in `routes/outcome.py` and fails when the table lacks a member. A state added without a row cannot pass.
- Brief and review checklist (builder-brief, row-review): "a new answer state: list every reader with the section 2 grep and attach the output; list and update every e2e spec that asserts the old answer for the case that now changes", and "the diff must touch frontend/ when the API enum changes".
- Gate: run the affected Playwright specs before push when `backend/ofo/outcome/` or `routes/outcome.py` changes. The CI path filter at `.github/workflows/app-tests.yml:118` already knows which paths feed e2e; mirror it in `tools/ci_local.py`.
- Finding: add `knowledge/findings/new-answer-state-unread-by-consumers.json` (class above; occurrences 4a08ce0 and 3d23abe; detection: the enumeration test) and a row in `docs/process/friction-log.md`.

Limits: I did not run the Playwright specs or vitest cases (no browser or database in this desk run). Counts are grep counts. The claim that the live card shows no label for FROM_ENTRIES comes from reading `LiveStrategyCard.vue:100-104`, not from a run.

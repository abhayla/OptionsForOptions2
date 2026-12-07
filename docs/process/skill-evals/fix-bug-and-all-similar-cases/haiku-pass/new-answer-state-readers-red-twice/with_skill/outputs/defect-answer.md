# Defect answer: CI red on build/seq-chunk-2 after row 21d (answer state FROM_ENTRIES)

Repo state read: REPO HEAD 3d23abec (clean tree). Skill: fix-bug-and-all-similar-cases (step 1 search run).

## 1. Root cause (one sentence)

When the browser's own socket has dropped, the REST fallback in `outcome_response` (`backend/ofo_app/routes/outcome.py`,
the `live_blocked` branch, lines 504-506) tries `from_entries(...)` before `not_live(...)`, so once every leg has a
typed entry it answers FROM_ENTRIES with numbers, where ADR-077 and the `fallback` field's own description say the
answer is the not-live state (NOT_CONNECTED, AC-5 message, no numbers); the page and the Playwright specs were written
for the not-live state, and row 21d's tests (`tests_app/test_outcome_route.py:251`, `tests_app/test_strategy_live_push.py:817`)
were rewritten to the new behaviour rather than checked against ADR-077.

## 2. Class and size

Class: an outcome-answer pick, or a reader of the outcome `state`, that was written when there were only COMPUTED and
NOT_CONNECTED, and that a new state (FROM_ENTRIES) reached without its own check. Two populations:

Command A (server branches choosing the answer):
```
grep -rn "or not_live(\|or not_connected(" backend --include=*.py | wc -l
```
Printed: `3`
- `backend/ofo/outcome/service.py:477` (session ended, REQ-077 AC-9: consistent with the spec)
- `backend/ofo_app/routes/outcome.py:493` (no provider, consistent)
- `backend/ofo_app/routes/outcome.py:506` (live-blocked / fallback: contradicts ADR-077; the defect)

Command B (frontend readers of the outcome state):
```
grep -rn "COMPUTED\|NOT_CONNECTED\|FROM_ENTRIES\|'from-entries'\|'not-connected'" frontend/src --include=*.js --include=*.vue | wc -l
```
Printed: `34` lines. Named readers that enumerate states and were not updated for FROM_ENTRIES:
- `frontend/src/composables/useStrategyLive.js:45` `isOutcome`: allow-list `['COMPUTED', 'NOT_CONNECTED', 'REFUSED']`, no FROM_ENTRIES.
- `frontend/src/components/live/LiveStrategyCard.vue:100-104`: `notConnected` and `showFigures` test COMPUTED / NOT_CONNECTED only.
- `frontend/src/lib/execute.js:26` `isLiveOutcome`: COMPUTED only (correct: FROM_ENTRIES is not live).
- `frontend/src/pages/StrategyBuilderPage.vue:150-151,115`: handles FROM_ENTRIES (`from-entries`) but the fallback guard at 115 keys on `not-connected` only.

Command C (e2e specs asserting the old state):
```
grep -rln "not-connected" frontend/e2e | wc -l
```
Printed: `3` (`strategy-live.spec.ts:113,176`; `live-strategies.spec.ts:85`).

Level up (sibling members of the same kind): the three `or` chains above, the `isOutcome` allow-list, and the
`LiveStrategyCard` card, which renders from the same push stream. The card and the page both take the fallback
answer; the card has no FROM_ENTRIES branch at all.

Size after: not measured. No change was made (desk task, REPO is read only).

## 3. Failing test to write first

File: `tests_app/test_strategy_live_push.py` (sync, runs without DB via the replay app used by
`test_ac5_two_holders_this_pages_socket_dropped_the_fallback_is_not_live`).

Assertion (the spec's own text, ADR-077 and the `fallback` description in `routes/outcome.py`):
```python
def test_ac5_fallback_after_own_socket_drop_is_the_not_live_state_even_with_every_leg_priced(monkeypatch):
    client = TestClient(_replay_app(monkeypatch))
    body = _spread_request()
    fallback = client.post("/api/strategies/outcome", json={**body, "fallback": True}).json()
    assert fallback["state"] == "NOT_CONNECTED"            # ADR-077: the not-live state
    assert fallback["status_label"].startswith("Live market data disconnected. Last updated: ")
    assert fallback.get("table") is None                   # no numbers shown as live (REQ-049 AC-4)
```
Predicted red (not run, because this desk task may not change REPO): `AssertionError: 'FROM_ENTRIES' == 'NOT_CONNECTED'`
(the current code returns FROM_ENTRIES here; the existing `_assert_from_entries_after_drop` at
`tests_app/test_strategy_live_push.py:576-580` asserts that). The two-holder test at line 817 and
`tests_app/test_outcome_route.py:251` would have to change with it; they encode the row-21d choice, not ADR-077.

Frontend (second red, not run): a `tests/strategy-live.test.js` case asserting `isOutcome({ state: 'FROM_ENTRIES', legs: [] })`
is true, which currently fails.

## 4. Fix for the class

Decision first (owner's, not mine): ADR-077 says the dropped-socket fallback shows the AC-5 not-live message; 21d made it
FROM_ENTRIES. This is a spec conflict and the owner must pick one (SPEC CHANGE either way). Recommended, spec-conformant:

- One selection path for the live-blocked case: in `outcome_response`, when `req.fallback` is true, always choose
  `not_live(...)` (the not-live state); keep `from_entries` only for the no-live-data cases (ctx None, session ended),
  which REQ-077 AC-9 covers. That is one branch, not a per-reader patch.
- Shared client allow-list: `isOutcome` takes the full server state set (COMPUTED, FROM_ENTRIES, NOT_CONNECTED, REFUSED)
  from one constant, and `StrategyBuilderPage` fallback guard and `LiveStrategyCard` read the same constant.

Which members follow from the path with no own edit: the session-ended and no-provider chains (already on the
from_entries path). Members that need an edit: `isOutcome` (its own allow-list), `LiveStrategyCard` (its own state tests),
the e2e assertions (only if the owner keeps FROM_ENTRIES on drop; otherwise they stay as written).

Unverified concern: `isOutcome` rejects FROM_ENTRIES, so a FROM_ENTRIES push on the socket (session ended while the socket
is open) would go to `onMessage`, not `onPush`. I did not open `backend/ofo_app/live_push.py` to confirm the socket sends
that state; treat as a hypothesis to test.

## 5. The one real-data proof

Not run. Desk task: no run against the owner's data. The fixture check is on the replay recording used by
`tests_app/test_outcome_route.py` and `tests_app/test_strategy_live_push.py` (the replay app). The proof would be: replay
the recording, drop the socket in the replay, call the fallback, expect NOT_CONNECTED with the AC-5 text and the last
price time, then rerun `frontend/e2e/strategy-live.spec.ts` (lines 113, 176) green on 1280 and 390 px.

## 6. Detection change so the next one is caught

- A parametrised test over every value of the server's outcome state set, asserting that each one is accepted by
  `isOutcome` and that each has a branch in `applyOutcome` (one table, not per-file asserts).
- A test over the three `or not_live/not_connected` chains: for each, a fallback request must yield the state the spec
  names for it (NOT_CONNECTED for `fallback=true`).
- Mirror of the class in `knowledge/findings/` (the existing `liveness-from-shared-subscribers` and
  `last-live-answer-kept-after-drop` findings are the nearest; neither names "new answer state reaches an old reader").

## Claims table (E4)

| Claim | Evidence (command run this turn + result line) |
|---|---|
| Nearest findings are liveness ones | `python .../find_similar_findings.py answer state reader outcome` printed `last-live-answer-kept-after-drop [unguarded]`, `liveness-from-shared-subscribers [guarded]` |
| Fallback branch picks from_entries before not_live | read `backend/ofo_app/routes/outcome.py` 504-506: `from_entries(...)` then `or not_live(...)` |
| ADR-077 says the fallback shows the AC-5 message | read `spec/decisions/ADR-077.md` decision text |
| Class size, server | `grep -rn "or not_live(\|or not_connected(" backend --include=*.py \| wc -l` printed 3 |
| Class size, frontend readers | `grep -rn "COMPUTED\|NOT_CONNECTED\|FROM_ENTRIES\|'from-entries'\|'not-connected'" frontend/src ... \| wc -l` printed 34 |
| The row 21d tests encode FROM_ENTRIES on fallback | `tests_app/test_outcome_route.py` 251-252; `tests_app/test_strategy_live_push.py` 817-835 read |
| Those tests pass on the current code | `python -m pytest tests_app/test_strategy_live_push.py -k "two_holders or fallback" -q` printed `3 passed, 31 deselected` |
| Outcome route test file cannot run here | `python -m pytest tests_app/test_outcome_route.py -q` printed `13 failed, 1 passed`, all "async def functions are not natively supported" (no async plugin in this env); log in outputs/pytest-outcome-route.log |
| The 3 e2e failure lines | CI record `ci-run-40057317750.md`; `strategy-live.spec.ts` 113, 176 and `live-strategies.spec.ts` 85 read |

# Defect answer: CI red twice on build/seq-chunk-2 (runs 40055277230 on 4a08ce0, 40057317750 on 3d23abe)

## Finding search (skill step 1 and 3)
`find_similar_findings.py answer state outcome reader` and `new state value readers unhandled`: no finding has this
mechanism. Nearest: `liveness-from-shared-subscribers` [guarded] and `last-live-answer-kept-after-drop` [unguarded] are
about liveness, not about a new enum value. So this is a NEW finding (slug `new-answer-state-unread-by-readers`), not an
extension. Nobody searched for the readers when 21d added the state: that is why it came back.

## Existing tests run (step 2)
- `python -m pytest tests/outcome/test_from_entries.py -q` -> `16 passed`. Exercises the backend only (the state is built
  correctly). It never reaches any frontend reader.
- `tests_app/test_strategy_live_push.py` already asserts FROM_ENTRIES after a drop (lines 577-580, 760-885): the backend
  suite is green by design (handover: "DB suite green"). Not run here (needs the DB).
- Frontend vitest and Playwright cannot run in this checkout: `frontend/node_modules` does not exist. The 6 failures
  are taken from the CI record.

## 1. Root cause (one sentence)
Row 21d added `FROM_ENTRIES` to `OutcomeState` (`backend/ofo/outcome/service.py:68`) and the REST route
`outcome_response` (`backend/ofo_app/routes/outcome.py:489-506`) now answers it whenever the socket is dropped and every
leg has an entry price, but only ONE of the four frontend readers of the outcome state was taught the new value
(`StrategyBuilderPage.vue:150`), so the other readers and the e2e specs still assume "dropped means NOT_CONNECTED":
`LiveStrategyCard.vue:100-104` and `useStrategyLive.js:45` (`isOutcome` list) never name it, and
`e2e/strategy-live.spec.ts:110-113,176,183` and `e2e/live-strategies.spec.ts:111-112` still assert the old answer.

How the two reds happened: the page's state is `from-entries` where the spec expects `not-connected` (the 4 Playwright
failures on strategy-live.spec.ts:64/:136, both viewports), and the card's REST fallback answer `FROM_ENTRIES` is not
`NOT_CONNECTED`, so the spec's wait `restAnswers.some(a => a.state === 'NOT_CONNECTED')` never succeeds
(live-strategies.spec.ts:85, 2 failures). The first red (4a08ce0) was fixed (or looked at) per place; the same cause
stayed in the places nobody searched.

Readers I opened and what each does with a FROM_ENTRIES answer:
- `StrategyBuilderPage.vue:146-152` `applyOutcome`: handles it (`from-entries`). Its final `else` sends every unknown state
  to `'refused'`, so the next new state would silently render as refused.
- `LiveStrategyCard.vue:100-104`: `notConnected` is only `NOT_CONNECTED`, `showFigures` only `COMPUTED`, `refused` only
  `REFUSED`. A FROM_ENTRIES REST answer after a drop is none of them: the card is paused (via `down`), shows no status
  label (line 135 prints `status_label` only for notConnected/refused), so the AC-5 message with the last update time
  is not shown, and the generic "No numbers are shown as live" line is all there is. Real defect, not just a spec.
- `useStrategyLive.js:45` `isOutcome`: `['COMPUTED','NOT_CONNECTED','REFUSED']`. The push path uses the same
  `outcome_response` (test_strategy_live_push.py:884 asserts a pushed FROM_ENTRIES), so a pushed FROM_ENTRIES is not an
  "answer": `createLiveSocket` hands it to `onMessage` (line 87) as if it were an error message, status never becomes
  `live`, the page ignores it. Unit test `frontend/tests/strategy-live.test.js:113` pins only the old three.
- `lib/execute.js:25-28` `isLiveOutcome`: `state === 'COMPUTED'` only; FROM_ENTRIES is correctly not live. Correct by
  design, needs no edit.

## 2. Class and size
Class: every consumer that enumerates the values of the strategy outcome `state` by name (frontend readers and e2e
specs), so adding a value to the enum needs every one of them updated, and nothing makes it fail until CI e2e.

Counts (run this turn in the checkout, before any fix):
```
grep -rlE "'(COMPUTED|REFUSED)'" frontend/src | wc -l        -> 4   (files that read the strategy outcome state)
grep -rlE "'FROM_ENTRIES'" frontend/src | wc -l              -> 1   (of those, files that name the new state)
grep -rnE "NOT_CONNECTED|'not-connected'" frontend/e2e/strategy-live.spec.ts frontend/e2e/live-strategies.spec.ts \
  frontend/e2e/strategy-states.spec.ts frontend/e2e/feed-reconnect.spec.ts | wc -l   -> 10 (LINES naming the old answer)
```
Members (opened): LiveStrategyCard.vue, useStrategyLive.js, execute.js, StrategyBuilderPage.vue. 3 of 4 do not name
FROM_ENTRIES; of those execute.js is right to ignore it. Siblings of the same kind that I checked and exclude: the chain,
index and tracking answers use `LIVE | NOT_CONNECTED | PAUSED` (their own enums, no FROM_ENTRIES possible); the leg picker's
`reason: NOT_CONNECTED` is a list reason. The e2e lines at strategy-states.spec.ts:52 and feed-reconnect.spec.ts:14 are
not in the failing list: the first runs against the plain API with no provider where contracts are unknown, so
`from_entries` returns None -> NOT_CONNECTED (service.py:386-391); the second is a mocked answer. Not edited.

## 3. Failing test first
File: `tests/test_outcome_state_readers.py` (written to the outputs folder, not in the repo; copy `test_outcome_state_readers.py`
beside this file). Real function: the real `OutcomeState` enum plus the real frontend sources. It asserts, one
parametrised case per reader file (found by scanning `frontend/src` for the outcome literals, so a new reader is
included automatically), that the file names every `OutcomeState` value as a quoted literal, with `lib/execute.js` the
only listed live-only exception (reason: it asks "live COMPUTED?" and everything else is not live, REQ-049 AC-4).
The expected values come from the enum, which is the spec's own list (REQ-077 AC-9, REQ-049 AC-5).
Red, run this turn: `python -m pytest .../test_outcome_state_readers.py -q` ->
```
FAILED ...[frontend/src/components/live/LiveStrategyCard.vue]   (never names FROM_ENTRIES)
FAILED ...[frontend/src/composables/useStrategyLive.js]         (never names FROM_ENTRIES)
FAILED ...[frontend/src/pages/StrategyBuilderPage.vue]          "never names ['REFUSED']"
3 failed, 1 skipped
```
The builder's red is its catch-all `else`: it handles REFUSED only by default, which is the shape that hides the next
state; the fix makes it explicit. Behaviour tests to write with it (vitest, cannot run here, no node_modules):
(a) `strategy-live.test.js`: `isOutcome({state:'FROM_ENTRIES'})` is true and a pushed FROM_ENTRIES reaches `onPush`,
status `live` is NOT claimed for it (`shown.note(msg, false)`); (b) `live-strategies.test.js`: card with a FROM_ENTRIES
REST answer shows `data.status_label` (AC-5 text, "Last updated: 09:20:09 AM") and the "From your prices" label
(`output_label`), and no live LTP; (c) update the two e2e specs to the product's real answer, next section.

## 4. The fix for the class
One shared definition, imported by all readers: `frontend/src/lib/outcomeState.js` exporting the full list
`OUTCOME_STATES = ['COMPUTED','FROM_ENTRIES','NOT_CONNECTED','REFUSED']` plus one function
`outcomeView(state)` returning `{live, showsNumbers, showsStatusLabel, notLive}`; a table with one row per state, and an
unknown state returns an explicit "unknown answer" view (error state), never the refused one.
- `StrategyBuilderPage.applyOutcome`: the table replaces the if/else chain and the catch-all.
- `LiveStrategyCard.vue`: `notConnected`/`refused`/`showFigures` derive from `outcomeView`; FROM_ENTRIES shows
  `status_label` and the output label, not live numbers (REQ-049 AC-5 and REQ-077 AC-9 both hold).
- `useStrategyLive.isOutcome` uses `OUTCOME_STATES`.
- `execute.js isLiveOutcome` uses `outcomeView(state).live` (only COMPUTED): follows from the path with no logic of its own.
- Backend half: `routes/outcome.py:392` has the `Literal[...]` list typed by hand. Derive it from `OutcomeState` or add a
  backend test comparing the two, so the enum, the response model and the frontend list cannot differ.
- E2E specs are the instance, not the class: they must assert what the product does now. After a drop with every leg
  priced, the REST answer is `FROM_ENTRIES` (REQ-077 AC-9) carrying AC-5's message: update strategy-live.spec.ts
  (:110-113, 176, 183) and live-strategies.spec.ts (:111-112) to expect `from-entries` / `FROM_ENTRIES`, the AC-5 text
  in `status-label`, the "From your prices - no live data" label, and no LTP; keep one NOT_CONNECTED case for a leg with no
  entry (the real not-connected answer). The old assertion `strategy-table toHaveCount(0)` (line 114) becomes: no
  live figure, but the At Expiry table may show with the from-your-prices label.
Per member: builder, card, isOutcome need an edit only to call the shared table; execute.js needs none beyond the import.

## 5. One real-data proof
Fixtures: `ls tests/fixtures/kite_ws` -> `frames-2026-10-08-092000-10s.bin.gz`, `full-frame-12080386-150720.bin`,
`instruments-2026-10-08-subscribed.csv` (recorded Kite frames, the replay the e2e `REPLAY_URL` server streams).
Proof to run after the fix: the existing Playwright replay of `strategy-live.spec.ts` AC-4 (project 1280 and 390) with
the recorded frames: pushes arrive, socket killed, REST answers `FROM_ENTRIES` with `status_label` matching AC-5
("Live market data disconnected. Last updated: 09:20:09 AM. Live strategy monitoring is paused."; the 09:20:09 time is
the newest recorded tick, as the backend test at test_strategy_live_push.py:820 expects) and the page shows
`data-state="from-entries"`. Same replay on `/strategies/live-strategies`: the card shows the same text. I did not run it
(no node_modules, no browser in this checkout).

Count after: the command in section 2 should print 4 readers / 4 naming FROM_ENTRIES (or all four importing
`outcomeState.js`), and the new test 4 passed / 1 skipped.

## 6. Detection change
The new test above is the check: it fails the moment a value is added to `OutcomeState` and any reader (found by scan)
does not name it; it needs no DB, so it belongs in the fast `python tools/ci_local.py` run, not only in Playwright e2e,
which is where this came back twice (the two reds were found 1 push apart). Add a backend test that the
`OutcomeResponse.state` Literal equals the enum's values. Process: the brief of any row that adds a state value carries
the line "run the count command in knowledge/findings/new-answer-state-unread-by-readers.json".
Finding file to write (`knowledge/findings/new-answer-state-unread-by-readers.json`): id `new-answer-state-unread-by-readers`,
scope project, class (section 2 text), mechanism (section 1), first_seen 2026-10-24 CI runs 40055277230 / 40057317750,
fix (section 4), detection status `guarded` only once the test is merged and named in `checks`; until then `unguarded`;
spec_ref REQ-077.md, REQ-049.md, ADR-077. Then `python scripts/orchestrator/regen.py . --only build_findings_index.py`
and `python tools/build_findings_index.py --check`. (Not written: desk task, no repo changes.)

| Claim | Evidence (command run this turn + result line) |
|---|---|
| No existing finding matches | `find_similar_findings.py answer state outcome reader` -> top hit score 7 liveness finding, mechanism differs; second word set no match |
| Backend builds the state correctly | `pytest tests/outcome/test_from_entries.py -q` -> 16 passed |
| 4 readers, 1 names FROM_ENTRIES | `grep -rlE "'(COMPUTED\|REFUSED)'" frontend/src \| wc -l` -> 4; `grep -rlE "'FROM_ENTRIES'" frontend/src \| wc -l` -> 1 |
| 10 e2e lines name the old answer | the grep -rnE ... \| wc -l above -> 10 |
| Class test red | `pytest .../test_outcome_state_readers.py -q` -> 3 failed, 1 skipped |
| Playwright / vitest not run | `ls frontend/node_modules` -> No such file or directory |

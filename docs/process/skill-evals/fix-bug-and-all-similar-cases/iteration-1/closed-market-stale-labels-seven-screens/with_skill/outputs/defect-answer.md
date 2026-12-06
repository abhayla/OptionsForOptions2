# Defect answer: closed-market "stale" labels on seven screens (Fri 30 Oct 2026, market closed since Thu 15:30)

Spec basis: ADR-177 (one closed wording "Market closed. Prices are from <time>."), ADR-200 (1)(2) (after-hours shows the last close, label time = the price's own time), ADR-197, ADR-015 (never stale data as live), REQ-114 AC-7, REQ-105 AC-4. No SPEC CHANGE: this builds the existing decisions.

## Step 1 result: a finding of this class exists, and it did not cover this
`python .../find_similar_findings.py closed market stale label` (run in REPO): top hit `closed-market-label-time-from-frame` [unguarded] (class: closed-market label prints a frame-arrival time instead of the price's own time). Second word set (`market state decided per surface`) found no finding of that name, although `backend/ofo/marketdata/feed_health.py`, `backend/ofo_app/routes/outcome.py`, `tests/marketdata/test_market_closed_health.py`, `tests_app/test_market_closed_answers.py` and `frontend/tests/market-closed-screens.test.js` all cite "class market-state-decided-per-surface": that finding file was never written (`ls knowledge/findings | grep -i market` gives only closed-market-label-time-from-frame). The matched finding is `unguarded` with `checks: []`, so route: extend it (step 9 `occurrences` entry) and also write the new, wider finding below. Its F-19 `price_at` fix is in the code (`quote.py:189`, used by chain_push, index_push, outcome, planned_entry) but the surfaces below still read `quote.timestamp` and `quote.health`.

## 1. Root cause (one sentence)
The one health path, `FeedState.health()` (`backend/ofo/marketdata/feed_health.py:150-154`), encodes "the market is closed" as `DataHealth.STALE` ("a closed market's last price is never shown as live"), so every consumer that turns `STALE` into a label ("stale since HH:MM IST", "Stale: the latest price ... out of date", `(stale)`, a `-` price) or prints `quote.timestamp` as the price time reports a closed market as a feed fault with a morning arrival time (08:18, 08:26), because only the surfaces that were handed the separate `market_closed` / `price_at` pair were taught to tell the two apart.

## 2. Class and size
Class: a user-facing label, tag or blank that is derived from `DataHealth.STALE` (or "health is not AVAILABLE") or from `quote.timestamp` without first asking whether the market is closed, so a closed-market state shows as a fault with an arrival time. The seven owner surfaces are seven members of this one population, not seven bugs.

Evidence it is one mechanism, by command (all run in REPO):
- `grep -n "STALE" backend/ofo/marketdata/feed_health.py` -> line 154 `return DataHealth.STALE  # REQ-114 AC-7 / ADR-015: a closed market's last price is never shown as live`: the source.
- Test that pins the wire value: `tests_app/test_market_closed_answers.py:101` `assert healths == ["stale"]` for a Saturday (closed) answer. The server sends `health: "stale"` on every closed answer, by design; the frontend readers are not told it means "closed".
- Producers of label/blank from health or arrival time, one per owner surface:
  1. `backend/ofo/engine/model.py:54` `data_label()` -> `data_label_stale` ("stale since {time} IST"), fed by `backend/ofo/scenario/spot.py:23` `SpotReading(at=quote.timestamp, health=quote.health)` (builder payoff note; chain "IV and Greeks: stale since 08:17 IST" via `engine/chain_values.py:162`).
  2. `frontend/src/lib/dataHealthText.js:5` the "Stale: the latest price ... out of date" sentence, shown per LTP cell by `frontend/src/pages/OptionChainPage.vue:142,256,260` (`healthWord`: any `health !== 'available'`); the "live" tag on the same page is the same unconditional read.
  3. `frontend/src/pages/IndexViewPage.vue:42-47` (`health !== 'available'` tag and reason).
  4. `frontend/src/components/layout/IndexStrip.vue:28` (prints the health word raw).
  5. `frontend/src/components/live/LiveStrategyCard.vue:113,152` (`healthWord(leg)`), and its level time is the arrival time.
  6. Strike drawer: `backend/ofo_app/routes/leg_picker.py:307,372` `at=quote.timestamp` / `spot_quote.timestamp`, not `price_at`.
  7. Paper positions: `backend/ofo/tracking/paper.py:102-103` `price_of()` returns state "stale" with no price whenever `health is not AVAILABLE`, so LTP and P&L render `-` (the frontend turns that into "Paper P&L paused - prices not live", `frontend/src/lib/tracking.js:52`).
- Size, before the fix (commands; re-run after):
  - `grep -rlE "health[^a-zA-Z_]*(!==|===) *'available'|healthSentence\(|\.health *\|\|" frontend/src | sort` -> 7 files (IndexStrip, LiveStrategyCard, AdvancedDetails, LegPicker, dataHealthText, IndexViewPage, OptionChainPage).
  - `grep -rnE "health is (not )?DataHealth|\.health *(==|!=) *DataHealth|DataHealth\.STALE" backend/ofo backend/ofo_app --include=*.py | grep -v "alembic\|^backend/ofo/marketdata/\(health\|feed_health\)" | wc -l` -> 22 backend reads, of which the label/blank producers are `engine/model.py:54`, `tracking/paper.py:102`, `routes/leg_picker.py:598` and the `outcome/service.py:407` path (the outcome path already has the closed branch, `service.py:850`, which is why it is the one surface not on the owner's list).
  - `grep -rnE "quote\.timestamp" backend --include=*.py | grep -v alembic | wc -l` -> 16 reads of the arrival-ish time; label ones among them: `leg_picker.py:307,372`, `tracking/paper.py:101-106`, `scenario/spot.py:23`.
  - Guard that exists but does not see this: `grep -c "stale" frontend/tests/market-closed-screens.test.js` shows the screens test asserts only that the banner appears (line 80) and does not appear when open (line 85); no test asserts that a closed answer has no "stale" text. Class size I would record: 7 surfaces x (label text + time) = the 7 owner surfaces, 7 frontend files and 4 backend producers sharing one source line.

## 3. Failing test first
File (new): `tests/marketdata/test_closed_market_never_reads_as_a_fault.py` (domain test, no DB), plus the route-level sweep in step 6 below. Core case, already written and run as a desk draft at `/tmp/claude-0/s/959783440651/scratchpad/fix-bug-and-all-similar-cases-workspace/iteration-1/closed-market-stale-labels-seven-screens/with_skill/outputs/test_closed_market_no_stale_label.py` (not placed in REPO):

- Fixture: NIFTY index quote ltp `Decimal("22936.75")`, stamped Fri 30 Oct 2026 08:18:54 IST (the arrival time the owner saw), health `STALE` (what `FeedState.health` returns while closed). Calendar: Thu 29 Oct 15:30 close (a real state: closed-market decisions ADR-177/ADR-200; the 22936.75 / 08:18:54 values are the owner's note).
- Asserts, exact: (a) `data_label(spot_reading(q))` is `None` when the market is closed (the banner carries the wording; no "stale since"); (b) the strike-drawer centre's `at == datetime(2026,10,29,15,30,tzinfo=IST)` (`price_at`), not 08:26:10; (c) `paper.price_of(q, id)` for a closed-market, sound, zero-delay quote returns state LIVE-for-display with `ltp == Decimal("22936.75")`-style price and `price_at` = Thu 15:30, while the guard `is_live(price)` that stores an entry stays False (orders still refuse, ADR-119); (d) the sweep: with a closed-market clock, the JSON of the chain, index, strikes, live-strategies, paper-positions and builder answers contains no `"stale"` health string and no label matching `stale since|Stale:|\(stale\)|live`, and every `*_at` field equals the Thursday 15:30 close.
- Red output (run this turn, test (a) only; the others fail the same way before the fix):
```
FAILED test_closed_market_no_stale_label.py::test_closed_market_spot_carries_no_stale_since_label
E   AssertionError: closed market must not say stale: 'stale since 08:18 IST'
E   assert 'stale since 08:18 IST' is None
1 failed in 0.08s
```
Expected values come from the spec (ADR-177/200: no fault wording; time = the close), not from the code under test. Note `tests_app/test_market_closed_answers.py:101` currently asserts `healths == ["stale"]`: it pins the old wire value and changes in the fix (see 4).

## 4. Fix for the class
One code path every closed-market answer passes, not seven patches:
1. Add a single pure function in `backend/ofo/marketdata/quote.py` (beside `price_at`, `planning_price_usable`): `display_state(quote, market_closed) -> "live" | "closed" | "stale" | "delayed" | "unhealthy" | "unavailable"` where `closed` = `market_closed and quote.health is STALE and not quote.validation_errors and declared_delay == 0` (the exact condition `planning_price_usable` already uses, so the two cannot drift). `DataHealth` itself and every order/margin/execute reader keep `STALE` (fail closed, ADR-119, ADR-015); only the DISPLAY layer changes.
2. Every producer of user text takes its health through `display_state` and its time through `price_at`: `engine/model.py data_label` (closed -> no label; the banner carries it), `tracking/paper.py price_of` (closed + sound -> priced for display, `price_at` = close; entry capture and `is_live` still need AVAILABLE), `leg_picker.py:307,372` (`at=quote.price_at`), `live` strategy leg/level time. The wire `health` field on closed answers becomes `closed`; add it to `frontend/src/lib/dataHealthText.js` (`closed: null`, i.e. no sentence, like `available`) and to the five frontend readers. Because this adds an answer state, run the existing `tests/test_answer_state_readers.py` sweep (finding `new-answer-state-without-reader-sweep`) and extend it with `closed`.
3. Change `tests_app/test_market_closed_answers.py:101` to `healths == ["closed"]`.
Wording stays decision-support; no advice text is added. Money stays Decimal; P&L still comes from the one engine (ADR-008): the paper P&L on the closing price is the engine's number at `ltp = last close`, shown under the ADR-177 banner.

## 5. One real-data proof
Replay the recorded fixture (not the owner's account): load a recorded Kite snapshot from `tests/fixtures/kite_ws/` (an in-hours recording; a post-close packet shape is in the finding evidence) through `KiteProvider` with the injected clock Fri 30 Oct 2026 08:18:54 IST and the real `market_calendar.json` (Thursday 29 Oct 15:30 close), then call the six routes through the existing `_answers(...)` harness of `tests_app/test_market_closed_answers.py` (DB-backed: `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_market_closed_answers.py`). Quote the output: every answer `market_closed: true`, every health `closed`, every `*_at` = `2026-10-29T15:30:00+05:30`, no `stale` anywhere in the JSON. The owner's own Kite-connected view (the 08:18 screens) is a PC check (cloud-first T3), done once after merge.

## 6. What changes so the next one is caught
- Detection (guards the class, not the screen): the sweep in test (d), as `tests_app/test_market_closed_no_fault_text.py`: one parametrised test over EVERY route that returns quotes (list taken from the route table, so a new route is in the sweep unless it is explicitly exempt), at a closed clock, asserting no `stale` / `unavailable`-for-closed text and `*_at` == last close. Plus a frontend test in `frontend/tests/market-closed-screens.test.js`: for each of the seven screens, a closed answer renders none of `stale|Stale:|\(stale\)|live`. The existing screens test checks the banner only (lines 80-85), which is why seven screens passed it.
- Structural guarantee (rule C3): a lint test that fails on any new `health is DataHealth.STALE` / `health !== 'available'` read outside `display_state` and the allow-listed order paths (the two greps in section 2 become the allow-list ratchet: 22 backend and 7 frontend today, may only fall).
- Records: add an `occurrences` entry to `knowledge/findings/closed-market-label-time-from-frame.json` (date 2026-10-30, where "owner user test 08:18 IST, strike drawer 08:26:10 and Live Strategies 08:18:54 still print arrival time"), set its `detection.checks` to the new tests (it is `unguarded` with `checks: []` today); write the missing finding `knowledge/findings/market-closed-read-as-stale-fault.json` (id, scope project, class as in section 2, mechanism feed_health.py:154, first_seen 2026-10-30 owner test, fix, detection.status `guarded` only once the sweep exists, spec_ref ADR-177, ADR-200, ADR-197, REQ-114 AC-7) and make the five source files that cite "market-state-decided-per-surface" cite its real id; then `python scripts/orchestrator/regen.py . --only build_findings_index.py` and `python tools/build_findings_index.py --check`.
- Process: this is the third closed-market label defect in three days (27 Oct no numbers, 28 Oct arrival time, 30 Oct stale tags): friction-log row, and the brief for the fix carries "walk every screen that shows a quote at a closed clock" as a standing item (C2).
- Hand the change to the `deliver` skill; not shipped here.

## E4 table
| Claim | Evidence (command run this turn + result line) |
|---|---|
| A same-mechanism finding exists, unguarded | `find_similar_findings.py closed market stale label` -> `score 18 closed-market-label-time-from-frame [unguarded] checks: none named` |
| The cited "market-state-decided-per-surface" finding has no file | `grep -rl "market-state-decided-per-surface" .` lists 6 files; `ls knowledge/findings \| grep -i market` -> only `closed-market-label-time-from-frame.json` (+ new-answer-state, state-read-after-await) |
| Root cause is the closed market encoded as STALE | `sed -n 150,154p backend/ofo/marketdata/feed_health.py` -> `return DataHealth.STALE  # REQ-114 AC-7 / ADR-015 ...` |
| Existing guards pin the old value and only check the banner | `sed -n 80,125p tests_app/test_market_closed_answers.py` -> `assert healths == ["stale"]`; `tests/marketdata/test_market_closed_health.py` -> 10 passed (green on the failing input) |
| Class size before: 7 FE files, 22 BE reads, 16 `quote.timestamp` reads | the three grep commands in section 2 (counts above) |
| Failing test red | `PYTHONPATH=backend python -m pytest .../test_closed_market_no_stale_label.py` -> `1 failed`, `'stale since 08:18 IST'` |
| Class size after, real-data proof, green test | NOT RUN (desk task; no code change allowed) |

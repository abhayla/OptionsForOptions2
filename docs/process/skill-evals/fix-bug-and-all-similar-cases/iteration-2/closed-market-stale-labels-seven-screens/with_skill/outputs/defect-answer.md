# Defect answer: seven "stale" surfaces on a closed market (Fri 30 Oct 2026, 08:18 IST; close was Thu 29 Oct 15:30)

Method: skill `fix-bug-and-all-similar-cases`. Finding search (`find_similar_findings.py stale market closed freshness label`):
top hit `closed-market-label-time-from-frame` [unguarded], the time half of this defect. A second word set
(`market state decided per surface`) found no file for the class the code comments name, `market-state-decided-per-surface`
(cited in the `backend/ofo/marketdata/feed_health.py` docstring and `tests/marketdata/test_market_closed_health.py`; there is
no `knowledge/findings/` file for it: a gap).

## Nearest tests first
`python -m pytest -q tests_app/test_market_closed_answers.py tests/marketdata/test_market_closed_health.py tests_app/test_index_closed_market.py` -> `25 passed in 4.19s`.
They prove the feed marks every quote STALE and routes carry `market_closed` + `last_price_at` on a Saturday with heartbeats.
They never reach: the engine label (`data_label`), the chain `greeks_label`, per-leg tags, the paper `price_of` state, the drawer
cell time, the index row health text. That gap is where the new test goes.

## 1. Root cause (one sentence)
A closed market is encoded as `health = STALE` on every quote (`feed_health.py`, ADR-015 "never AVAILABLE"), so every place
that turns STALE into text, a tag or a '-' (`engine/model.py:data_label` fed by `scenario/spot.py:spot_reading`;
`chain_push.py:465` `greeks_label=model.label`; `tracking/paper.py:price_of`; `leg_picker.py:307,372` `at=quote.timestamp`;
`index_push.py:_row` health) must separately remember to ask "is the market closed?" and to use `price_at`, and only some do
(`outcome/service.py:850`, `index_push.py:73`, `chain_push.py:438`, `leg_picker.py:427` do), while the rest print the frame's
arrival time (07:52, 08:17, 08:18:54, 08:26:10).

## 2. Class and size
Class: any code that renders or branches on a quote's health or timestamp (stale text, stale tag, '-' price, "as of <time>")
without being told the market is closed, so a normal closed-market state reads as a fault with an arrival time.
Counts (run in REPO):
- `grep -rn "data_label(" backend/ofo backend/ofo_app --include=*.py | grep -v "def data_label" | wc -l` -> **4** call lines (engine/model.py x2, chain_values.py, outcome/service.py); none takes a market state.
- `grep -rn "quote\.timestamp\|q\.timestamp" backend/ofo backend/ofo_app --include=*.py | grep -v alembic | wc -l` -> **21** lines in 11 files. User-visible label reads among them: `scenario/spot.py:23`, `chain_push.py:372`, `leg_picker.py:307,372`, `tracking/paper.py:101,103,106`, `outcome/service.py:385,394`.
- `grep -rln "price_at" ... | wc -l` -> **14** files use the closed-aware time; `grep -rln "market_closed\|\.closed\b" ... | wc -l` -> **17** files know the state. The surfaces below read neither.

Members by name (each opened):
1. Builder payoff notes: `scenario/views.py:128` output_label joins `inputs.data_label`, set at `engine/model.py:187` from `data_label(reading)`: "stale since 07:52; estimated from spot".
2. Option chain: (a) cell `at=quote.timestamp` `chain_push.py:372`; (b) `greeks_label` `chain_push.py:465` still sends `model.label` although line 438 already fixes the spot time. Recorded proof it ships on a closed answer: `tests/fixtures/ui_data_check/display_sensex_bps/chain_after_2026-10-29.json` has `"market_closed": true, "last_price_at": "2026-10-28T15:30:00+05:30", "greeks_label": "stale since 17:06 IST"`.
3. Index view rows: `index_push.py:_row` keeps health "stale" on purpose (docstring cites REQ-072 AC-2) while ADR-177 wants the one banner.
4. Home strip: `IndexStrip.vue` reads the same rows and answer.
5. Live Strategies: `routes/tracking.py:260` `price_at = price.at`, which is `quote.timestamp` (`paper.py:101-106`); legs are state "stale".
6. Strike drawer: `leg_picker.py:307` cell `at=quote.timestamp`, `:372` centre time (the banner time at :427 is right, the cells are not).
7. Paper positions: `paper.py:price_of` returns state "stale" with ltp None for any non-AVAILABLE quote, so LTP/P&L render '-' (also `paper_monitor.py:175`, `strategy/leg_edit.py`).
Seven reported, nine code members.

Product question for the owner (not decided here): REQ-109 AC-5 pauses paper P&L on stale prices; ADR-200 covers planning
only, and REQ-109 AC-4 already labels an after-hours exit price "last close". Should a held paper position show P&L at the
last close after hours?

## 3. Failing test first
File (kept out of REPO): `/tmp/claude-0/s/959783440651/scratchpad/fix-bug-and-all-similar-cases-workspace/iteration-2/closed-market-stale-labels-seven-screens/with_skill/outputs/test_closed_market_no_stale_label.py`.
Run from REPO: `PYTHONPATH=backend python -m pytest -q -p no:cacheprovider --rootdir=. <file>`.
It feeds a `KiteProvider` the recorded `tests/fixtures/kite_ws/full-frame-12080386-150720.bin` with the clock at Fri
2026-10-30 08:18:54 IST, asserts the quote is STALE (the held close), then, one parametrised case per member, asserts no stale
text: `data_label(spot_reading(q))`, `outcome.service._quote_label(q)`, `paper.price_of` state, each `is None`.
Red: `3 failed in 0.13s`, e.g. `assert 'stale since 15:07 IST' is None`, `assert 'stale' is None`.
Still to add once the fix API exists, one case each: chain `greeks_label` at the 08:18 clock, drawer cell `at == price_at`,
index row health, and the vitest in `frontend/tests/market-closed-screens.test.js` for the strip/index/chain tags. Expected
text is the spec's own: ADR-177 "Market closed. Prices are from <time>." only, time = ADR-200 (2) price time (29 Oct 15:30,
`market_calendar.price_time`), no "stale since".

## 4. Fix for the class
One path: put the closed state in the reading, not in each caller. `spot_reading(quote, *, market_closed)` (required keyword,
so a caller cannot omit it) returns a `SpotReading` with `at = quote.price_at` and a `closed` flag; `data_label` returns None
when closed (the banner says it). `ModelInputs.data_label`, `ChainModel.label`, `OutcomeLeg` labels and `output_label` then
follow with no code of their own (members 1, 2b, 5 legs). Same shape for `paper.price_of(quote, id, market_closed=)`, giving a
"last close" state that carries the price (after the product answer), and `leg_picker._cell` `at` uses `price_at` when closed,
as `index_push.py:73` does. Frontend tags read only server `health` plus `market_closed`; closed shows the banner and no tag.
Do not add a new DataHealth value: `new-answer-state-without-reader-sweep` (`tests/test_answer_state_readers.py`) would then
apply to every reader. Members needing their own edit: drawer cell time, index row health text, paper state, frontend tags.
After: re-run the `data_label(` grep; target every caller passes the state (4 of 4).

## 5. One real-data proof
Offline: recorded closed answer `tests/fixtures/ui_data_check/display_sensex_bps/chain_after_2026-10-29.json` currently has
`greeks_label: "stale since 17:06 IST"`; after the fix the same replay must give `null` with `market_closed: true`,
`last_price_at` 2026-10-28T15:30:00+05:30. Live fallback (no fixture holds a pre-open Friday): the owner's ofo_dev on a
closed morning, `market_closed: true`, `last_price_at` 2026-10-29T15:30:00+05:30, no "stale since", "Stale:" or "(stale)"
on the seven screens. Not run: desk task, no live feed.

## 6. What changes so the next one is caught
- Write `knowledge/findings/market-state-decided-per-surface.json` (missing today) and add an `occurrences` entry to `closed-market-label-time-from-frame`; `guarded` only when a named check lands.
- Structural: required `market_closed` keyword on `spot_reading` and `price_of`, so a forgetting caller fails at test time with no detector.
- Route sweep at closed clocks (Fri 08:18, Saturday, holiday) over every route that sends a label field (outcome, chain, indices, picker, tracking, paper), asserting no value matches `stale since|Stale:|\(stale\)` and every time equals `price_at`; model it on `tests_app/test_market_closed_answers.py`, which checks only `market_closed` and `last_price_at`.
- Frontend: extend `frontend/tests/market-closed-screens.test.js` to all seven screens from a recorded closed answer.

## E4 table
| Claim | Evidence |
|---|---|
| Nearest tests green, gap named | pytest on 3 closed-market files -> `25 passed in 4.19s` |
| data_label callers without state | `grep -rn "data_label(" ... | wc -l` -> 4 |
| Timestamp reads | `grep ... quote\.timestamp\|q\.timestamp ... | wc -l` -> 21 (11 files) |
| Closed-aware vs not | `grep -rln price_at` -> 14 files; `grep -rln market_closed` -> 17 files |
| Recorded closed answer carries the label | fixture chain_after_2026-10-29.json: market_closed true, greeks_label "stale since 17:06 IST" |
| Red test | `3 failed in 0.13s` |
| Class size after, green test, real-data run | not done (desk task) |

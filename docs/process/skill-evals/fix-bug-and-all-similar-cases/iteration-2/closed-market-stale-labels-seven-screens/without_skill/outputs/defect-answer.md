# Defect answer: closed-market labels on seven screens (30 Oct 2026, market closed since 29 Oct 15:30)

Spec basis: ADR-200 (1)(2), ADR-177, ADR-015, REQ-114 AC-7, REQ-072 AC-2; findings `closed-market-label-time-from-frame`; class name
`market-state-decided-per-surface` (cited in feed_health.py and tests_app/test_market_closed_answers.py).

## 1. Root cause (one sentence)
The feed layer answers a closed market by marking every quote `STALE` (feed_health.py:154) and the "market is closed" fact travels as a
separate flag (`market_closed` + `price_at`) that each screen's answer builder must remember to read; the screens that read the quote's own
`health` / `timestamp` directly (engine `data_label`, chain cells and Greeks label, paper `price_of`, the Live Strategies card, the
index/Home tag, the drawer cells) turn "closed, last close held" into "stale since <arrival time>" or "-", because no single path forces every
reader through the closed-market decision.

## 2. Class and size
Class: market state decided per surface (third occurrence of `closed-market-label-time-from-frame` and its sibling class
`market-state-decided-per-surface`). The source fix (closed => STALE, `price_at`) was made once; reading it is repeated in every surface.
Not seven bugs: one rule, seven readers.

Size, counted by commands run in the checkout (REPO HEAD 6b74b384):
- Backend answer models carrying a quote health word with a time:
  `grep -rnE "^\s+health: HealthCode|price_health: " backend/ofo_app --include=*.py | awk -F: '{print $1}' | sort | uniq -c`
  -> chain_push 1, index_push 1, leg_picker 2, outcome 2, tracking 1 = 5 files.
- Of those, files declaring `market_closed: bool`:
  `grep -lE "market_closed: bool" backend/ofo_app/*.py backend/ofo_app/routes/*.py`
  -> chain_push, index_push, leg_picker, outcome = 4. `tracking.py` (paper positions, surface 7) has none.
- Readers of a quote's health/timestamp with no closed reference:
  `for f in $(grep -rlE "quote\.(health|timestamp)|\bq\.(health|timestamp)|e\.quote" backend --include=*.py); do grep -qE "price_at|market_closed|\.closed|market_closed_for|is_market_open" $f || echo NONE $f; done`
  -> 8 of 18 files: engine/model.py (`data_label`), history/bars.py, marketdata/availability.py, forward.py, rule_adapter.py,
  scenario/spot.py, ofo_app/live_push.py, routes/ready_made.py.
- Frontend files rendering a health word (`healthSentence`), count of "closed" references: LiveStrategyCard.vue 0, OptionChainPage.vue 1,
  AdvancedDetails.vue 1, IndexViewPage.vue 4, LegPicker.vue 8.

Per surface (cause found in code):
1. Builder notes "stale since 07:52 IST; estimated from spot": engine/model.py `data_label` renders "stale since" from `reading.health is STALE` with no closed check.
2. Option chain: chain_push.py:372 `health=quote.health.value, at=quote.timestamp` (not `price_at`) -> dataHealthText.js:5 "Stale: the latest price..."; Greeks label from `chain_values.py:162 data_label(reading)`.
3, 4. Index view and Home strip: index_push.py:80 forces health "stale" when closed; the tag renders it.
5. Live Strategies: live_push.py has no closed field; LiveStrategyCard.vue has 0 closed references; the time is a frame arrival time (08:18:54).
6. Strike drawer: cell time is `quote.timestamp` (08:26:10 arrival) rather than `price_at`.
7. Paper positions: tracking/paper.py `price_of` returns price None for a non-AVAILABLE quote, so LTP and P&L show "-"; tracking.py has no closed field.
The 08:xx times are arrival times: the exact failure of `closed-market-label-time-from-frame`.

## 3. Failing test first
File: `tests_app/test_market_closed_every_surface.py` (new; sibling of test_market_closed_answers.py, which covers only outcome, chain
and index routes; same REAL KiteProvider and recorded frame fixture; clock Friday 2026-10-30 08:30 IST, frames arriving 08:17-08:26).
One parametrised case per surface (outcome, chain REST and push, index, Home strip push, live strategies push, picker/depth drawer, paper
positions). Asserts: (a) `market_closed` true; (b) the label time equals `market_calendar.last_close(now)` = 2026-10-29 15:30 IST, never a
time on 30 Oct; (c) no `stale since`, `Stale:` or `(stale)` text and no "live" tag; (d) a held close price is returned (paper LTP and P&L
not None).
Red today (expected prints): outcome notes `'stale since 07:52 IST; estimated from spot'`; chain `greeks_label == 'stale since 08:17 IST'`;
live `at == 2026-10-30T08:18:54+05:30` instead of 2026-10-29T15:30; drawer `at 08:26:10`; paper `ltp is None`. Each fails on an `assert`
naming the surface in its test id. Not run: the test is described, not written (desk task).

## 4. Fix for the class
One path (run-discipline C3), not seven patches: one closed-aware reading of a quote built in `ofo/marketdata/quote.py`
(`reading(quote, market_closed)` returning health word, price, shown time, closed flag). Closed and `planning_price_usable` => state
"close held" (not STALE) with time `price_at`; in hours unchanged. Every reader (engine `data_label`, chain cell and Greeks label,
index_push, live_push, leg_picker cells, paper display price) takes the reading, never raw `quote.health` / `quote.timestamp`; those become
private to `ofo/marketdata` (a lint rule). The frontend shows the one ADR-177 banner and renders the close time, with no "stale" word.
Orders keep requiring AVAILABLE (ADR-119, ADR-200 (3)); paper entry keeps refusing non-live (REQ-109 AC-5); only display is closed-aware.

## 5. One real-data proof
On ofo_dev with Kite connected, Friday 30 Oct 08:30 IST: fetch the seven answers (outcome of a saved strategy, chain, indices, live
strategies, picker and depth, paper positions) and assert with `jq` that every `last_price_at` / `at` equals `2026-10-29T15:30:00+05:30`,
no field matches `stale`, and paper `ltp` is non-null for one open paper position. Print the seven times in one table.

## 6. Catch the next one
- Structural test: enumerate every answer model with a `health` or `at` field (generated from the module list, not hand-listed; finding
  `guard-as-forbidden-list`) and fail unless it also carries `market_closed` or the reading type; add to ci_local.
- Frontend test that enumerates every component importing `healthSentence` / `dataHealthText` and runs the closed-market answer table
  against it (the pattern finding `last-live-answer-kept-after-drop` asks for).
- Walk rule: a closed-market change is verified by the seven-surface test at a weekend and a before-open clock, not one screen.
- Records: add occurrence 3 (2026-10-30, seven surfaces) to `closed-market-label-time-from-frame`; give `market-state-decided-per-surface`
  its own finding with detection `guarded` once the generator test lands; log in docs/process/friction-log.md (same class, repeated).

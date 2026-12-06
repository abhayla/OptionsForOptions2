# Defect answer: closed-market "stale" labels on seven screens (30 Oct 2026, 08:18 IST, market closed since 29 Oct 15:30)

Spec basis: ADR-177 (one closed wording), ADR-200 (2) (label time is the price's own time), ADR-015, REQ-114 AC-7,
REQ-072 AC-2, ADR-119. Finding `knowledge/findings/closed-market-label-time-from-frame.json` is the same family. This
is a spec-conformant bug fix, not a product decision.

## 1. Root cause (one sentence)
`FeedState.health()` (backend/ofo/marketdata/feed_health.py) deliberately reports every quote as `DataHealth.STALE` while the market is closed, and each
label or price producer reads that one word (`quote.health`) plus the quote's arrival `timestamp` on its own, so a
producer that has not been given its own closed-market branch prints the in-hours text "stale since <arrival time>"
(or drops the price) for a perfectly good last close.

Proof on the checkout (probe at .../without_skill/outputs/probe.py, a STALE NIFTY quote stamped 30 Oct 08:18:54 IST):
- `quote.price_at` = 2026-10-29 15:30:00+05:30 (correct; exists since GC-BM F-19)
- `data_label(SpotReading(...))` = "stale since 08:18 IST" (wrong: arrival time, and the wrong sentence)
- `tracking.paper.price_of(...)` = `Price(state='stale', price=None, ...)` (the "-" on Paper positions)

So the right answer (`price_at`, `market_closed`, `planning_price_usable`) exists, but it is applied surface by surface.
It is wired into outcome/service.py (`closed`), chain_push.py spot_at, index_push.py last_price_at and the planned-entry
routes. It is not wired into engine/model.py `data_label` (surfaces 1, 2 Greeks line), the per-contract
frontend sentence (`healthSentence('stale')`, surface 2 and 3/4 tags), tracking/paper.py `price_of` (surface 7), or the
time sources of surfaces 5 and 6 (`quote.timestamp` instead of `price_at`).

Per surface (from the code):
1. Builder payoff notes: `engine.model.data_label` -> "stale since 07:52 IST" from `reading.at = quote.timestamp`
   (scenario/spot.py `spot_reading`); `scenario/views.py` joins it with "estimated from spot".
2. Chain: per-cell `health: "stale"` goes to `dataHealthText.healthSentence` ("Stale: the latest price ... out of date");
   Greeks line `greeksStaleLabel` from `chain_values.data_label`; the "live" tag is the frontend reading cell/spot health.
3, 4. Index view and Home strip: tags built from the `stale` health word / `useIndexLive` rows (index_push sends
   `market_closed`, but the row health stays "stale" and the tag reads it).
5. Live Strategies: leg `(stale)` label from `_quote_label` (guarded by `closed` only in one branch of outcome/service.py) and the
   "NIFTY level ... at 08:18:54" line printed from the spot's `timestamp`, not `price_at`.
6. Strike drawer "as of": the quote/depth `timestamp` (arrival), not `price_at`.
7. Paper: `paper.price_of` returns no price for any non-AVAILABLE quote; there is no closed-market case, so LTP and P&L print "-".

## 2. Class and size (counted)
Class: a closed market is encoded as the health value STALE, and every consumer must remember to special-case it
(a "closed vs stale" conflation with N independent consumers; any consumer that forgets prints an in-hours label with an
arrival time). The same class has recurred: 28 Oct (banner, entries), 30 Oct (seven surfaces).

Count (run in the checkout; file-level, an upper bound for "blind"):
```
for f in $(grep -rlE "\.health\b|health\.value|DataHealth\.(STALE|AVAILABLE)" backend/ofo backend/ofo_app --include=*.py \
   | grep -v "alembic\|marketdata/feed_health\|marketdata/health.py"); do
  grep -qE "market_closed|planning_price_usable|price_at|\bclosed\b" $f && echo AWARE $f || echo BLIND $f; done
```
Result: 72 matching lines in 28 files outside the health module itself; 16 files mention a closed-market notion, 12 do not
(engine/chain_values.py, engine/model.py, marketdata/forward.py, marketdata/rule_adapter.py, marketdata/availability.py,
marketdata/__init__.py, outcome/serialize.py, scenario/spot.py, timeline/records.py, timeline/why.py, ofo_app/live_push.py,
ofo_app/routes/ready_made.py). The AWARE number is generous: tracking/paper.py matched only on the word "closed" in a
docstring and is in fact blind (surface 7). Closed-market-aware callers of the real rule: `planning_price_usable` 5 files
(outcome service/planned_entry, outcome_oi, leg_picker, planned_entry routes) vs `priced(` 3 files that apply the in-hours rule.
Frontend: `healthSentence`, `greeksStaleLabel`, `tracking.js` "Paper P&L paused - prices not live" and the tags in
IndexViewPage/Home read health words with no closed branch. Real count of seven reported screens maps to at least
8 distinct producers (data_label, chain cell sentence, chain greeks label, index tag, strip tag, leg label/level line,
drawer as-of, paper price_of).

## 3. Failing test to write first
File: `tests/marketdata/test_closed_market_one_state.py` (domain test, no DB; runs with
`python -m pytest tests/marketdata/test_closed_market_one_state.py`).
Fixture: the real provider path from `tests/marketdata/_kite_fixture.py` (`new_provider`, the 2026-10-28 style
frames used by test_price_at.py) at a clock of Friday 2026-10-30 08:18:54 IST (calendar: trading day, before open),
holding NIFTY index and one option quote with arrival times 07:52 and 08:18.
Assertions, parametrised over EVERY user-text producer, not one:
- `data_label(spot_reading(quote))`, the chain cell serialisation, `chain_values` Greeks label, index push row, outcome leg label,
  strike-drawer as-of, and `paper.price_of` each: contain no "stale", no "out of date", no "live" tag, and no time other
  than 2026-10-29 15:30 (the `price_at`); paper returns the close price with state "closed" and a P&L.
- Same quote at 10:00 on 30 Oct (market open, no frames for 2 min) still reads stale (guards in-hours behaviour).
- Fail closed: a date with no calendar data gives the closed-unknown wording, never a time and never "stale since".
Red output today (as the probe shows): `AssertionError: 'stale since 08:18 IST'` for the label,
`assert Price(state='stale', price=None) ...` for paper, and "08:18:54" / "07:52" appearing where `15:30` is expected.

## 4. Fix for the class (structural, not seven patches)
- Make "closed" a state of its own so a consumer cannot misread it: `FeedState.health()` keeps blocking order paths, but
  a quote's *reading* carries one derived field, computed once in `ofo.marketdata.quote` (or `with_feed_health`):
  `basis: LIVE | LAST_CLOSE | STALE | ...` plus `shown_at` = `price_at` when closed, `timestamp` otherwise. The serialised
  health word sent to the browser is `closed` (not `stale`) when the market is closed.
- Route every label through one function: `engine.model.data_label` takes the reading's basis and returns None when closed
  (the banner "Market closed. Prices are from <price_at>." is the only text, ADR-177); `SpotReading.at` is set from
  `shown_at` in `scenario/spot.spot_reading`, so surfaces 1, 2, 5 and 6 inherit the time.
- `paper.price_of` and `priced()` take the same basis: closed gives the last-close price with state "closed" (display and
  P&L only; the order and execute paths keep requiring AVAILABLE per ADR-119/ADR-200 (3)). `outcome/service.py` stops
  needing its own `closed` branches.
- Frontend: add `closed` to `HEALTH_SENTENCES`/tags as "Market closed" (no "Stale", no "live"); the "live" tag reads
  `useIndexLive.isLive` everywhere (home strip, index view, chain), one helper.
- Delete the per-surface special cases after the structure exists, so there is one path.

## 5. One real-data proof
Replay, not a hand-built quote: run the real app on ofo_dev with Kite connected before the open (the same morning
conditions, 07:50-08:30 IST on a trading day after a session) and capture the seven endpoints in one pass:
`GET /api/market/indices`, the chain socket frame, `/api/strategies/live` frame, the strike drawer depth route,
`GET /api/tracking`, plus the builder outcome. Grep the bodies for `stale`, `out of date`, any time that is not 15:30 on
the previous trading day, and a null LTP on a held paper leg. Expected: zero hits; the banner time equals
`last_close(now)`. (Offline equivalent for CI: replay the 2026-10-28 07:46 recording the finding already holds.)

## 6. What to change so the next one is caught
- The test in 3 is parametrised from a registry: every function that renders health or a time to a user must be listed in
  one table (`USER_TEXT_PRODUCERS`), and a repo-scan test (same style as `test_market_closed_wording.py`, marker
  `repo_scan`) fails when a new `quote.health` / `.timestamp`-to-label site is not in the table. This moves detection from
  "owner walks seven screens" to "new producer without a closed case fails CI".
- Update the finding `closed-market-label-time-from-frame.json`: its detection is `unguarded`; add this occurrence (30 Oct,
  seven surfaces) and the new guarding test names. Add REQ-114 AC-7 clause: "a closed market is its own health state
  `closed`, never `stale`", with the owner approving the wording change per spec-first R4/ADR-177 if the browser word changes.
- Process: a walk at a closed-market clock (pre-open) is a standing step of every surface-touching brief (builder-brief
  standing item), and the verifier runs the seven-endpoint grep from 5 on any PR touching `quote.health`.
- Friction-log row (improve-proactively I1): same class, second occurrence.

Not run: the full test suite and a live ofo_dev walk (desk task). Only the probe above and read-only greps/counts were run.

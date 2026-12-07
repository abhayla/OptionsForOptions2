# Defect answer: closed-market "stale" labels on seven screens (30 Oct 2026, ofo_dev)

Spec basis: ADR-200 (2) and (4) (`spec/decisions/ADR-200.md`): a closed-market label time is the quote's own price time, never a frame or arrival time; outside hours the answer shows the ADR-177 "Market closed. Prices are from <time>." banner and no "stale since" text. REQ-072 AC-2 is cited in code comments; I did not open its text.

## Step 1: findings search

`python .../find_similar_findings.py stale closed market label` (run from REPO):
top match `closed-market-label-time-from-frame` [unguarded], score 18. A second word set (`frozen as of stamp time label`) returns the same finding first (score 15). `staleness-by-last-change-age` [guarded] scores 7 but is a different mechanism (a fixed age on quiet contracts), so it is not the match.

## Root cause (one sentence)

The engine's spot reading is built from the quote's arrival time and its STALE health with no market-closed input (`backend/ofo/scenario/spot.py`, `spot_reading`, line 23: `SpotReading(level=quote.ltp, at=quote.timestamp, health=quote.health)`), so `backend/ofo/engine/model.py` `data_label` turns every closed-market read into "stale since <arrival time> IST", while `backend/ofo/outcome/service.py` `_closed_output_label` and the leg-label branch near line 850 (inside a function I did not name) and `backend/ofo_app/index_push.py` `_row` and `backend/ofo_app/chain_push.py` (line 438) already apply the ADR-200 closed rule, so the divergence is the scenario/engine path and the chain health pass-through.

Observed reproduction (real function, real clock values, Friday 30 Oct 2026 08:30 IST, quote arrived 07:52 IST, the market closed until 09:15):

```
$ PYTHONPATH=backend python .../with_skill/outputs/repro_closed_label.py
quote.health = DataHealth.STALE
spot_reading.at = 2026-10-30 07:52:00+05:30 health = DataHealth.STALE
data_label = stale since 07:52 IST
```

This matches the owner's item 1 ("stale since 07:52 IST; estimated from spot") and the item 2 Greeks label "stale since 08:17 IST" (same mechanism, a later frame).

## Class and size

Population: every call site that turns a quote's time or health into a user-facing label or time, reached without a market-closed input.

Command (run from REPO, this turn):

```
grep -rn "SpotReading(\|spot_reading(\|data_label(" backend --include=*.py | grep -v "def \|import" | wc -l
-> 13
```

The 13 lines are: `engine/model.py:163, 187` (label on expiry_model and model_inputs), `engine/chain_values.py:137, 162` (chain label, pushed as `greeks_label` at `ofo_app/chain_push.py:465`), `scenario/spot.py:23` (the producer), `outcome/service.py:394, 572, 737, 856, 882`, `tracking/paper_decay.py:71, 97`, `tracking/paper_greeks.py:64`. Label-emitting and ungated: model.py:163, model.py:187, chain_values.py:162, reached from spot.py:23. Outcome lines 394 and 856 are gated by the caller's `closed` check (checked by reading service.py lines 380-402 and 843-860).

Climb one level, same mistake in sibling surfaces (each listed by a command; each opened):
- Chain cells: `ofo_app/chain_push.py:372` sends `health=quote.health.value, at=quote.timestamp` with no closed branch (owner item 2, "Stale" on every LTP). Not ungated for the time: line 438 uses `price_at` only for the spot.
- Paper price: `tracking/paper.py` `price_of` (lines 98-103) maps any non-AVAILABLE quote to state "stale" with no price, which is the '-' on paper positions (owner item 7). The frontend path from state to '-' was not traced.
- Index rows: `ofo_app/index_push.py:81-82` maps closed + available to "stale" on purpose (owner items 3 and 4). This is a health word, and it conflicts in tone with ADR-200 (2). See the owner question below.
- Not opened: the strike drawer "as of" (owner item 6), and Live Strategies "NIFTY level ... at <time>" (owner item 5). `ofo_app/live_market.py` was grepped only; the claims for these two are unverified.

Count after the fix: not measured (desk task, no edit). The same grep is the proof command to rerun after the fix.

## Failing test first

New file (not written into REPO): `tests/scenario/test_closed_market_spot_label.py`.
- Asserts, for a STALE spot quote stamped 07:52 IST on Fri 30 Oct 2026, read at 08:30 IST (calendar closed): `spot_reading(q)` plus `data_label` gives no "stale since" text; the scenario `output_label`, the chain `greeks_label` and `ModelInputs.data_label` are each either None or the ADR-177 banner text `Market closed. Prices are from 29 Oct 2026, 15:30 IST.` (the session close, from `market_calendar.last_close`).
- Parametrised over the seven surfaces' producers (one case each: scenario, chain model, model inputs, expiry model, paper price), per E5.
- Red today: the repro output above, `data_label = stale since 07:52 IST`, fails `assert label is None`. The test would print `AssertionError: 'stale since 07:52 IST' is not None`.

The repro script itself is at `with_skill/outputs/repro_closed_label.py`. It is a probe, not a test, and lives outside REPO.

## Fix for the class

One path, no detector: give the closed-market state to the one function that builds a reading. Concretely:
1. `spot_reading(quote, *, market_closed: bool)` takes the state from the same `market_state` read the outcome, chain and index answers use (`ofo_app/routes/outcome.py` `market_state`), and sets `at = quote.price_at` when closed.
2. `data_label` returns None for a closed reading, so the "stale since" wording cannot be produced outside hours by any caller. The four engine callers then need no edit of their own.
3. `chain_push.py:372` and `paper.py price_of` take the same closed-adjusted health from one helper, so cells and positions follow the one path. These two need their own edit, which is a sign the health mapping is not yet one path (note for the finding).

## Real-data proof

Fixtures: `tests/fixtures/ui_data_check/closed_s54/chain_after_2026-11-03.json` and `closed_s54/outcome_at_expiry.json` are recorded closed-market responses (names found by `grep -rln "stale since\|data_label\|price_at" tests`; contents NOT opened in this run). Expected to show: no "stale since" key in `greeks_label`, and `last_price_at` equal to the session close. Command to run after the fix: `python -m pytest tests/scenario -k closed` plus `grep -c "stale since" tests/fixtures/ui_data_check/closed_s54/chain_after_2026-11-03.json`, expected `0`. Fallback if the fixture disagrees: the owner's own walk on the real app, outside hours.

## Detection change

Extend `knowledge/findings/closed-market-label-time-from-frame.json` with a new `occurrences` entry (30 Oct, owner's ofo_dev walk, the seven surfaces) and extend `detection.checks` with the new test file once it lands. `detection.status` stays `unguarded` until that test is green. Proposed `occurrences` text: `{"date": "2026-10-30", "where": "owner user test, real app ofo_dev, market closed", "evidence": "scenario spot_reading at=quote.timestamp, health STALE -> data_label 'stale since 07:52 IST' (repro output above)"}`. Then `python scripts/orchestrator/regen.py . --only build_findings_index.py` and `python tools/build_findings_index.py --check` (not run: this is a desk task and the output would change REPO).

Next time: the closed-market input is required by `spot_reading` (a structural guarantee, C3), so a caller cannot build a label without it. Add the grep count above as a test that fails when a new `data_label(` or `SpotReading(` call appears without a `market_closed` argument.

## Owner question (spec, not decided here)

Spec basis: ADR-200 (2) says no "stale" wording outside hours; `index_push.py:81-82` shows closed rows as "stale" by design citing REQ-072 AC-2. Do the index and home strip tags (owner items 3 and 4) stay "stale" when closed, or follow ADR-200 (2) and show the banner only? Recommendation: banner only, a health word of "stale" is the same mistake.

## E4 claims table

| Claim | Evidence (command run this turn + result line) |
|---|---|
| Closest finding is `closed-market-label-time-from-frame`, unguarded | `find_similar_findings.py stale closed market label` -> `score 18 closed-market-label-time-from-frame [unguarded]` |
| Engine label is "stale since 07:52 IST" with the market closed | `PYTHONPATH=backend python repro_closed_label.py` -> `data_label = stale since 07:52 IST` |
| Spot reading takes arrival time and health with no closed input | Read `backend/ofo/scenario/spot.py` line 23: `at=quote.timestamp, health=quote.health` |
| Class size before the fix: 13 call lines | `grep -rn "SpotReading(\|spot_reading(\|data_label(" backend --include=*.py \| grep -v "def \|import" \| wc -l` -> `13` |
| Nearest existing tests are green, and none reaches the closed branch | `python -m pytest -q tests/marketdata/test_price_at.py tests/engine/test_chain_values.py tests/scenario tests/marketdata/test_health.py` -> `101 passed in 3.54s` (log in `with_skill/outputs/pytest-near.log`) |
| Existing tests touching these labels (none opened in full; none is known to drive spot_reading with a closed clock) | `grep -rln "stale since\|data_label\|price_at" tests --include=*.py` -> 11 files, incl. `tests/test_chain_model.py`, `tests/marketdata/test_index_health.py`, `tests/errors/test_outcome_slots_closed.py`, `tests/marketdata/test_price_at.py` |
| The failing test: red today | Repro output above; the test is designed, not run |
| Real-data proof | Designed, not run (fixture contents not opened) |
| Detection change | Proposed text above; the regen and check commands were not run |

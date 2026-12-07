2026-11-24 00:20 IST (from the owner's message). Handover after the day's work on the seven critical issues of the 23 Nov live iron condor test. Branch `fix/ic-live-test-1123`, head `e1b210d8` (23 Nov 23:50), 47 commits over main, in a separate work folder. NOTHING IS PUSHED. Standing-direction: this is "a real defect in what is already built" (iron condor freeze, rule 2); no new approach, wording round or decision row beyond the defects.

## Read first: the state in five lines
- Seven critical issues (class 1): D-01, D-02, D-03, D-04, D-05, D-59, D-60. Six have code on the branch. **D-59 has no commit, no review, no test: it is not started** (the commit list never names it).
- The 00:17 whole-branch check is NOT green: front end 2360 of 2361; one failure, `tests/option-chain.test.js` "row 33: a strike range change ..." (expected strikes_each_side 5, got 15). Run alone it passes (27 of 27). Cause not found (see PENDING 1).
- Other 00:17 lines: `python tools/ci_local.py` 16 passed, 0 failed, 5 skipped; "DB files touched 189 of 189"; "D-60 paper duplicate 2 of 2". The record does not say which head they ran on, and it does not say the database line means 189 passed (unverified; read the log before relying on it).
- Four fix rounds have no review after them (table below). A "PASS" for those items does not exist yet.
- Push only on the owner's explicit words.

## Status per issue (what the branch holds; last review verdict; what is open)
| Issue | Code on branch (test-first commit, then fix) | Last review | Open after it |
|---|---|---|---|
| D-01 stop on the wrong side of the market | 48040b55, 17836744 (leg stop judged on its own price), 383d57ed | PASS WITH FINDINGS on 48040b55 only (review-d01) | The MAJOR (leg stop with no feed key compared with the index spot) is the target of 17836744 / 383d57ed; NOT re-reviewed. Minor test gaps (no test for ctx None, market closed, read raising, stale leg price) not known to be closed. The leg sentence is not owner-approved (only the exit sentence is, 23 Nov 17:12). |
| D-02 unsafe order, naked short between fills | 7f649dbb (paperOrdersFor), 5f3b84aa (paper batches recorded buys first in the writer, Exit button buys first) | Opus review-order-fix and review-d02: PASS WITH FINDINGS | Minors only: stop-out alert lists prices in contract-id order; two SELL adds still unprotected between fills; no test through `paper_limit.place_checked`. NOT covered: real orders (the order of a list is not guaranteed, finding `publisher-basket-order-not-guaranteed`; do not cite this as covering ADR-117). Buys-first raises the cash needed before the first SELL on real orders. |
| D-03 armed stops not refitted after an adjustment | 0a26b488, 3696188d, 11754f63, ec873c24 | review-d03-r2: PASS WITH FINDINGS; both earlier MAJORs closed | Open minors: shorts pooled across expiries and a call exit named when only the put side changed; same-instant `created_at >= latest` tie; a failed armed-exits read shows no line (should say "could not check armed exits"); a full exit says nothing about armed exits; Keep after a persistent mark failure re-stores the row each press. Keep on another user's strategy: no test seen. |
| D-04 2-adjustment limit | 0713b6ef, 340155a6, 2915daf6 (server accepts reducing baskets at the maximum), 6972d3d7 (fall back to the current shape when the entry shape cannot be classified) | review-d04 and review-d04-p2: PASS WITH FINDINGS | Both MAJORs were aimed at by 2915daf6 and 6972d3d7; those two commits are NOT reviewed. Not addressed by any commit I can see: entry shape from one `placed_at` breaks when an entry is split over two confirms (hedges first), giving a wrong rule set and maximum (not verified that the builder ever splits confirms). Owner calls open: Reduce at the limit shows "2 of 2" but would be "3 of 2"; A-26 / A-27 are still offered at the limit; Exit all now ties "fewest adjustments" with No change. Strategy 164 shows "1 of 2" after deploy (no migration; ADR-318 (4) intends it). |
| D-05 stop save never silent | d8e93758, c65bc5e0, e3ea2b37, ef733f08 | review-d05-r3: REVISE (one MAJOR: confirm dialog stayed open after a 2xx unreadable refresh) | ef733f08 is the fix for that MAJOR; NOT re-reviewed. Backend concurrency tests (21d30cd0: two connections, cancelled/fired do not block, 25720 vs 25720.00) were committed "NOT yet run" (role `ofo_app` at its 10-connection limit); the "lock removed turns it red" run was never shown. Open minors: refusal line omits "To close now, use Exit."; the timeout line may be untrue (server may have stored it); stale comments in PaperStrategies.vue and usePaperRefresh.js claim a guarantee that is gone; no test for the unreadable-shape dialog. |
| D-59 index stops removed at expiry settlement of a two-expiry trade | none | none | NOT STARTED. Owner question still open: keep index stops after part of a two-expiry trade settles, or remove them with a visible note? Evidence: C9 164 after the 23 Nov legs settled at 15:45; stops Below 25,359 / Above 25,728 gone, no alert, spread unprotected overnight. |
| D-60 duplicate or fifth leg | 813fec2f, 1a81d59e (one door `legDoor.js`, Increase obeys the lots limit, modal with Escape = Cancel, ADR-319), e1b210d8 (Add to Paper refuses a kept duplicate with the gate sentence) | review-d60: REVISE (4 MAJORs, on the first commit only) | Round 2 aims at three of the four; NOT re-reviewed. Still open or unchecked: the warning key is instrument + action while the backend gate key ignores action (BUY + SELL of one contract shows no warning, blocked later at execution); Option Chain "Add Selected", ReadyMade + extra leg and the strike stepper (confirm they go through `legDoor.js`); drafts-mode netting (REQ-109 AC-9) never examined; same-token weekly/monthly ambiguity in the gate; a null `instrument_id` matches other null legs. |

## DONE (on the branch, nothing pushed)
- D-02 and D-03 reviewed to PASS WITH FINDINGS (minors only, above). D-01, D-04, D-05, D-60: code and tests-first commits exist; the table says what review is missing.
- Decision rows: ADR-317 (spec digest regenerated, cf8a0077), ADR-318, ADR-319. No digest regeneration commit follows ADR-318 or ADR-319: the digest is probably stale for them (unverified; check `views/spec-digest.md`).
- `fix/ic-live-test-1123-order` was merged into the branch (fcc7a7fe): basket buys first; the Compare row never shows a count above the plan maximum.

## PENDING (do in this order)
1. The one red front-end test: option-chain row 33 passes alone and fails in the full run (5 vs 15). That reads like state shared between test files, but I did not look; do not assume it is old or new. Run the file alone, then with its neighbours, and check whether main has the same failure. If the branch causes it, repair on the branch.
2. Run the database files for this branch one file at a time (the host serves other data), starting with `tests_app/test_paper_triggers_routes.py` (the concurrency tests). Then take the lock line out in a scratch copy and show the concurrency test turn red. Command form: `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/<file>.py`.
3. Review the unreviewed rounds (Tier B, read-only, one review each): D-01 fix (17836744, 383d57ed); D-04 (0c9dde44..6972d3d7); D-05 (bd9339db, ef733f08); D-60 round 2 (8006e7f1..e1b210d8). D-60 needs the full REVISE list re-checked.
4. D-59: test first. Needs the owner's answer to the question above (or a recorded spec-conformant default under rule B2 if he is away).
5. Run `python tools/ci_local.py` and the front-end suite again, then the full local check on the final head. Record the head sha with the result.
6. Live-prices session (tomorrow's plan): check the exchange calendar first (not verified here whether 24 Nov is a trading day). On screen: D-01 refusal sentence with real index and leg prices, including a leg with no feed key; D-03 armed-exit marks after an adjustment; D-05 Saved / Already set / Not saved lines and the paused figures when a refresh fails; D-04 rows at the maximum; D-60 question dialog from the Option Chain.

## Ten loose follow-ups (none has an issue number yet; open one `deferred` issue each, or fold into the review round named)
1. D-59: not started (above).
2. Front-end option-chain row 33 order-dependent failure.
3. D-05 concurrency tests never run; lock-removed proof missing.
4. Four unreviewed fix rounds (PENDING 3).
5. D-04: entry shape wrong when an entry is split over two confirms (review-d04-p2 MAJOR, no fix seen).
6. D-60: action-blind warning key vs the gate; Option Chain / ReadyMade / stepper paths; drafts-mode netting not examined.
7. D-02 on real orders: list order is not a guarantee, and the cash needed rises before the first SELL; stop-out alert prices in contract-id order.
8. D-03 minors: pooled expiries and wrong-side exit naming; failed armed-exits read shows no line; full exit silent on armed exits.
9. D-05 minors: "To close now, use Exit." not shown; timeout line may be untrue; stale comments; Zerodha-leading reasons lowercased in `PaperStops.vue` notSaved (the 17836744 message says names keep their capital; confirm it covers Zerodha, Kite, Sensibull).
10. Spec housekeeping: digest for ADR-318 and ADR-319; ADR-317 header still says "PENDING OWNER READ"; `tests/errors/template_pins.json` pin for `paper_trigger_already_crossed` (L4244) can move to reviewed, the leg-stop pin (L4248) stays pending.

## Waiting on the owner
(a) D-59: keep index stops after part of a two-expiry trade settles, or remove them with a visible note. Recommended: keep them and note which expiry settled (otherwise the remaining spread is unprotected overnight).
(b) Read the leg-stop refusal sentence (only the exit sentence is approved).
(c) D-04 wording at the limit: Reduce row "2 of 2" vs the true "3 of 2"; whether A-26 / A-27 stay offered at the limit (Business call).
(d) The words "push" for this branch, once the check is green. Not before.

## Lessons (short)
- Every fix round landed without its review: queue the review the moment the fix commit lands, not at the end.
- A test committed "NOT yet run" is a claim without a command; run it the same night or park it in the handover.
- A fix for a defect class needs its sibling paths listed first (the stop-out, settlement and tracking placers were not BUY-first; one writer fixed all).

## NEXT
1. Option-chain row 33, then the database files one at a time (PENDING 1, 2).
2. The four reviews (PENDING 3); in parallel D-59 test first once the owner answers.
3. Gates, then the live-prices walk-through, then ask for the push words.

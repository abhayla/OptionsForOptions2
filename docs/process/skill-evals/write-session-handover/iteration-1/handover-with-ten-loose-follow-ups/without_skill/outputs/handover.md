2026-11-24 00:20 IST. Handover for the 24 Nov session (live prices available). Branch `fix/ic-live-test-1123`, head `e1b210d8`, in a separate work folder. NOTHING IS PUSHED. Sources: the 23 Nov issue list (71 defects), the 11 review notes, the branch's commit list over main, the check results recorded at 00:17.

## Read first: where this stands
- The live test left SEVEN class-1 defects (can lose money or a position): D-01, D-02, D-03, D-04, D-05, D-59, D-60.
  The branch has fixes for SIX. **D-59 (index stops silently removed when one expiry of a two-expiry trade settles; seen on strategy 164) has no commit and no test. It is not started.** Do not report "seven fixed".
- "Fixed" below means: fix + red test first + at least one review. Three of the six have a fix commit no reviewer has read yet (D-04 server change, D-05 dialog guard, all of D-60 round 2). Those are NOT closed.
- Whole-branch checks as recorded at 00:17 (this note re-ran none of them):
  - DB files touched: 189 of 189.
  - D-60 paper duplicate: 2 of 2.
  - `python tools/ci_local.py`: 16 passed, 0 failed, 5 skipped.
  - Front end: 2360 of 2361. One failure: `tests/option-chain.test.js` "row 33: a strike range change ..." (expected strikes_each_side 5, got 15). Run alone it passes (27 of 27), so it fails only in the full run; cause not found (loose item 9).
  - Not in the record: the full local check that ends in a pass marker. Treat it as NOT run on this head.
- Nothing here has been seen on a live-price screen. All proofs so far are tests and reviews.

## DONE (sha = fix; its red "Tests first" commit sits just before it)
| Defect | What is on the branch | Reviews | Review state |
|---|---|---|---|
| D-02 unsafe order, naked short between fills | `paperOrdersFor` lists BUY exits, BUY adds, SELL exits, SELL adds (7f649dbb); every paper batch is recorded buys first, in the one writer `paper_store.place` (5f3b84aa; covers the stop-fire, settle and tracking-exit placers); Exit button lists buys first | review-order-fix, review-d02 | PASS WITH FINDINGS, class covered |
| D-04 2-adjustment limit | Compare row shows the stored count at/over the max (6c516c9c); at the max only risk-cutting routes offered, true count shown (0713b6ef); rules and max from the shape at entry (340155a6); server accepts reducing baskets at the max, refuses adds (2915daf6, ADR-318 (5)); unclassifiable entry shape falls back to the current shape (6972d3d7) | review-d04, review-d04-p2 | Both PASS WITH FINDINGS. 2915daf6 and 6972d3d7 are the fixes for their MAJORs and are UNREVIEWED |
| D-01 stop on the wrong side | Crossed level refused with the approved sentence (d25c3d73, 48040b55); every no-price state still saves; leg stop judged on its own live price, capitals kept (17836744, 383d57ed) | review-d01 | PASS WITH FINDINGS. 17836744 fixes its MAJOR (no-feed-key leg stop compared with the index spot); not re-reviewed |
| D-03 stops not refitted after an adjustment | Armed index exit stays armed and is marked with the new short strike, "Keep this level" (0a26b488); marked after any change to the open legs incl. stop/settle, Keep ends in a visible line, never re-arms a fired exit (3696188d); paper confirm list names each armed exit (11754f63) | review-d03, review-d03-r2 | r2 closed both MAJORs; PASS WITH FINDINGS (minors open, loose item 1) |
| D-05 silent / double / lost save | Already set / Not saved / Saving... (d8e93758, ADR-317 (3)(5)(6), ADR-318 recorded); a failed refresh keeps the list and pauses figures, no orders from stale prices (c65bc5e0, e3ea2b37); doExit refuses while paused, an unreadable refresh closes the confirm dialog (ef733f08) | review-d05, r2, r3 | r3 REVISE (one MAJOR: dialog stayed open on an unreadable 2xx). ef733f08 is the fix; NOT re-reviewed |
| D-60 duplicate leg | Asks Increase quantity / Keep separate / Cancel on every builder path (813fec2f); one door `legDoor.js`, Increase obeys the lots limit, modal with Escape = Cancel (1a81d59e); Add to Paper refuses a kept duplicate with the gate's sentence (e1b210d8, ADR-319) | review-d60 (REVISE, four MAJORs) | Round 2 (8006e7f1..e1b210d8) UNREVIEWED |
- Decision rows: ADR-317, ADR-318, ADR-319. The spec digest was regenerated for ADR-317 (cf8a0077); whether it is current for ADR-318/319 was not checked: run the CI gate.

## PENDING (ordered)
1. **D-59.** Core first: the strategy 164 shape (23 Nov + 1 Dec legs, index stops Below 25,359 / Above 25,728). After the 23 Nov legs settle, the armed stops must not vanish silently. Owner question is open: keep, or remove with a visible note? Recommended: keep and mark, as D-03 does (the D-03 review names "one expiry settling in a two-expiry trade" as a case whose mark test is still missing). Red test, fix, Tier B review.
2. Read-only reviews of the unreviewed fix commits: 2915daf6 + 6972d3d7 (D-04), ef733f08 (D-05), 8006e7f1..e1b210d8 (D-60 round 2), 17836744 + 383d57ed (D-01).
3. Open MAJORs from reviews that no later commit shows closed:
   - D-60 key mismatch: the builder warns on same instrument AND same action; the backend gate ignores action. BUY + SELL of one contract shows no warning in the builder and is blocked only at execution. ADR-319 (1) words it "with the same action", so this may be a decision, not a bug: ask the owner.
   - D-60: drafts-mode netting (REQ-109 AC-9) was not examined by the review.
   - D-04 p2: entry shape = the orders with equal `placed_at`. An entry confirmed in two baskets (hedges first, shorts later) reads the hedges only and picks the wrong rule set. Not verified that the builder ever splits confirms: check that first.
4. Live-price proofs (paper only, no real order, ADR-281 stands): D-01 a wrong-side stop is refused with the approved sentence and a right-side stop saves; D-05 Save line states, a double Save stores one row; D-03 an armed exit is marked after a roll; D-04 at 2 of 2 only Reduce / Close tested spread / Exit all, and the server accepts a Reduce; D-02 the Orderbook of a roll and of a stop-out shows buys first; D-60 the question on Option Chain "Add Selected". The exchange calendar for 24 Nov was not checked; check it first.
5. D-05 concurrency test (two connections, 21d30cd0): the commit says NOT run (role `ofo_app` at its 10-connection limit). The 00:17 line "DB files touched 189 of 189" does not say that this file ran, or that a run without the lock turned it red. Run that file alone (`python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_paper_triggers_routes.py`) and do the lock-removed run.
6. The front-end failure (row 33, passes alone): find which test it leaks from, or show it fails on main too. No push on a red full run.
7. The full local check (ending in a pass marker) on the final head, after any new commit. Anything committed after 00:17 needs its own gate run.

## LOOSE FOLLOW-UPS (no issue opened for any; open them before or with the push)
1. D-03 minors: shorts pooled across expiries, so a far-expiry short can be named; a call exit is named when only the put side changed; same-instant `created_at >= latest` tie; a failed read of armed exits shows no line (should say "could not check armed exits"); a full exit does not say armed exits will be cancelled; Keep on a persistent mark failure re-stores the row each press. Test gaps: leg stop and settle marks, mark-read failure, two expiries, ratio shape, another user's strategy, Keep racing the monitor.
2. D-02 minors: the stop-out alert lists prices in contract-id order (the Orderbook is buys first); an entry is stored as sent, so SELL before its hedge BUY is still possible on entry; two SELL adds (covered put: future + put) have no protection rule; re-entry after a full exit is reordered and does not record entry facts; no test through `paper_limit.place_checked`. Do not cite this fix as covering real orders (finding `publisher-basket-order-not-guaranteed`, ADR-117). Buys-first raises the cash needed at the peak (paper: no effect).
3. D-04 minors: A-26 and A-27 stay offered at the limit and leave a long wing (confirm intended); Exit all, Take profit and Time exit now tie with No change on "fewest adjustments" (3 test expectations changed); a Reduce row shows "2 of 2" while taking it makes "3 of 2" (wording is the owner's); the deploy changes existing plan-less rows (strategy 164 shows "1 of 2", no migration); on a put spread the condor rule S-02 may fire (not measured).
4. D-05 minors: a timeout shows "Not saved" though the server may have stored it; the refusal line omits "To close now, use Exit."; stale comments in `PaperStrategies.vue` head and `usePaperRefresh.js` header; the stale note sits under the banner, not by the figures; `Number("29,990.00")` is NaN; leg-stop saves get no mixed line; "Add orders" / "Open in Builder" stay live while paused (harmless). Not shown closed by any later commit.
5. D-01 minors: test gaps (ctx None, market closed, read raising, stale leg price); the leg sentence is not owner-approved.
6. D-60 minors: Cancel on a second dialog discards the first Increase; same-token weekly/monthly share an expiry date at the gate; a null instrument id matches other null legs.
7. The other defects are untouched by this branch: D-06 to D-08, D-12, D-21, D-22, D-36, D-71 are the rest of the "top fifteen". D-36 (adjustment check 15-65 s, then 503) can block live proofs on some strategies; expect slow checks.
8. The 18 owner questions of the issue list are unanswered apart from the ones listed under Decisions (D-21 Reduce at a loss of max, D-25 Take profit at a loss, D-33 paper funds, and others). Not blocking.
9. Front-end row 33 failure (see top).
10. After the push: remove the work folder with the removal tool; this note knows of no stash entry there (not checked).

## Decisions on record (do not re-ask)
- Owner rule 14 Nov: "whenever you have question, go with your recommendation".
- 23 Nov 17:12: exit sentence for a crossed stop approved. 17:20: ADR-318 (1)-(3), (5). 23:20: ADR-318 (4), rules and maximum come from the shape at entry (strategy 164 keeps the condor rules and "of 2").

## Waiting on the owner
(a) The words to push. Recommended only after PENDING 1, 2, 3, 7.
(b) Read ADR-317: its header still says PENDING OWNER READ; the leg-stop sentence and its pin in `tests/errors/template_pins.json` (about L4248) stay "pending owner read".
(c) Read ADR-319 point (3): a kept duplicate blocks Add to Paper (PENDING OWNER READ); and answer the same-action question (PENDING 3).
(d) D-59: keep, or remove with a visible note.
(e) Wording of a Reduce row at the limit ("2 of 2" or "3 of 2").

## NEXT (in order)
1. Name the standing-direction step before starting (this note does not name one; see `docs/process/standing-direction.md`). In the work folder: `git log --oneline -1` must show `e1b210d8`, `git status` clean.
2. D-59 core proof (red test on the strategy 164 shape).
3. Live proofs (PENDING 4) while the market is open; then the reviews (PENDING 2); then the checks (PENDING 5 to 7).

# Session handover 2026-11-24 (written 00:20 IST): fix/ic-live-test-1123

Goal: fix the seven class-1 (can lose money or a position) defects of the 23 Nov 2026 live iron condor test: D-01, D-02, D-03, D-04, D-05, D-59, D-60 (`ic-live-test-2026-11-23-issues.md`, "Class 1").
Branch: `fix/ic-live-test-1123`, head `e1b210d88729f37a0e94740d443815d8e7c8720a` (23 Nov 23:50). Nothing is pushed. It lives in a separate work folder whose path is not in my inputs: find it with `git worktree list` from the main checkout. Work tree had no changes at the head (`git status --short` printed nothing; `git rev-parse HEAD` gave the id above). Open pull requests: not looked up (no tracker access this turn).

## Read first (what this note does NOT claim)
- Six of the seven defects have code on the branch (D-01 to D-05, D-60). **D-59 has no commit at all.** No row below is "fully fixed": every one still has review findings open or unreviewed fix commits.
- The whole-branch check (record `check-results-00-17.txt`, 00:17, after the last commit at 23:50, so no commit touched code after it) is NOT all green: front end **2360 of 2361**, one failure, see PENDING 1. The record carries no commit id; I take it to be head e1b210d8 because no later commit exists.
- Reviews were read from `ic-live-test-2026-11-23-reviews.md`. Several fix commits came after the last review of their defect: marked "unreviewed" below.

## DONE (code committed and covered by a check line; none of it is reviewed to a clean PASS)
| Item | Commits (full ids in `branch-commits-over-main.txt`) | Evidence on record |
|---|---|---|
| D-02 buys first: `paperOrdersFor`, Exit button list, server records batches buys first | 53dfc568, 7f649dbb, 268c81ab, 5f3b84aa | review-d02: PASS WITH FINDINGS (5 MINOR open, see PENDING 6); no failing check recorded |
| Compare "adjustments used" never above the plan maximum | 391cec9c, 6c516c9c | review-order-fix: PASS WITH FINDINGS; MINOR wording left to the owner (BLOCKED) |
| D-03 armed index exits marked after any leg change; Keep; confirm list of armed exits | e523ad71 to 11754f63 | review-d03-r2: PASS WITH FINDINGS (3 MINOR + 2 older STILL OPEN, PENDING 5) |
| D-01 crossed stop refused; leg stop on its own price; capitals kept | f026a598, 48040b55, 57a6c387, 17836744, 383d57ed | review-d01 (first three only): its MAJOR (leg with no feed key judged on the index price) was fixed by 17836744/383d57ed, which **no one has re-reviewed** |
| D-04 plan maximum: risk-cutting only, true count, from the entry shape, reducing baskets accepted at the limit, fallback to current shape | e7319797 to 6972d3d7 | review-d04 and review-d04-p2 covered up to 340155a6. Their MAJORs "server still refuses Reduce/Close" and "no fallback when entry type is None" are fixed by 2915daf6 and 6972d3d7, **unreviewed** |
| D-05 stop save never silent; already set; lock; paused figures; no exit after unreadable refresh | 7d83b78a to ef733f08 | review-d05-r3: REVISE (one MAJOR: dialog stays open after an unreadable 2xx). Fixed by ef733f08, **unreviewed** |
| D-60 held contract asks Increase / Keep separate / Cancel on every builder path, modal, lots limit, Add to Paper refuses kept duplicate | 9d7a007a to e1b210d8 | check line "D-60 paper duplicate 2 of 2" (00:17). review-d60 was REVISE (4 MAJOR) and was written BEFORE round 2 (8006e7f1 to e1b210d8); no re-review exists |

Checks recorded at 00:17 (the only results I have; I ran nothing this turn): `DB files touched 189 of 189`; `D-60 paper duplicate 2 of 2`; `python tools/ci_local.py: 16 passed, 0 failed, 5 skipped`; front end 2360 of 2361.

## PENDING (what is left, who, trigger)
1. **Front end failure**, next session, first thing, no market needed: `tests/option-chain.test.js` "row 33: a strike range change ..." expected strikes_each_side 5, got 15; it passes alone (27 of 27). Not diagnosed: order-dependence or a real leak between tests is not known. Not shown to come from this branch: not run on main. Trigger: before any push.
2. **Backend concurrency test never run.** `tests_app/test_paper_triggers_routes.py`, commit 21d30cd0 says "NOT yet run: role ofo_app at its 10-connection limit". The 00:17 line "DB files touched 189 of 189" does not name it, so I do not count it as run. review-d05-r2 also said the lock-removed mutation was claimed, not shown. Run that file alone (NEXT 2), then remove the lock line and see it go red.
3. **Unreviewed fix commits** (next session dispatches reviews; Tier B, read-only): D-01 17836744+383d57ed; D-04 0c9dde44, 2915daf6, 47944cd1, 6972d3d7; D-05 ef733f08; D-60 8006e7f1 to e1b210d8 (round 2). review-d60's 4 MAJORs (key instrument+action vs gate key; paper path never runs the gate; uncovered paths Option Chain / ReadyMade / stepper; Increase without lots recheck) are claimed fixed by commit titles only. Rule B1 (2 rounds then park): D-05 already had 3 review rounds, D-03 and D-60 two each.
4. **D-59 not started** (armed index stops silently removed when one expiry of a two-expiry trade settles, strategy 164). Blocked on the owner question below. Commit 3696188d marks exits after a settle (D-03) but does not keep them: it is not D-59.
5. D-03 open: shorts pooled across expiries (a call exit may name a far-expiry short; a call exit named when only the put side changed); same-instant `created_at >= latest` tie; a read failure in the confirm dialog shows no line (should say "could not check armed exits"); full exit does not say the armed exits will be cancelled; Keep on a persistent mark failure re-stores the row each press. Another user's strategy on the armed-exits endpoint untested.
6. Open MINORs: D-02 stop-out alert lists prices in contract-id order (`paper_monitor.py` ~231-236); two SELL adds have no protection rule between them; a re-entry on a flat book is reordered without entry facts; no test of recorded order through `paper_limit.place_checked`. D-04: A-26 / A-27 stay offered at the limit (review asks "intended?"); Exit all now ties No change on "fewest adjustments" (3 test expectations changed); a split-confirm entry (hedges first, shorts later) gives the wrong entry shape (not verified that the builder ever splits confirms); condor rules on a put spread give NotChecked and S-02 may fire (not measured). Real orders: a list's order is not a guarantee (finding `publisher-basket-order-not-guaranteed`), so the buys-first fix is paper only. D-05: stale comments in `PaperStrategies.vue:7` and `usePaperRefresh.js` header; "Not saved: could not get an answer" shown on timeout though the server may have stored it; leg-stop saves get no mixed line; no tests for unreadable-shape keep, Exit from a stale list, save with armed list null.
7. Not measured: the DB order of the 23 Nov stop-out as the review assumed; whether the instrument master keeps expired rows (D-04 fallback); whether stop fire, settlement and tracking exit (`paper_monitor.py:222,231`, `paper_settlement.py:166-178`, `routes/tracking.py:533`) are buys-first now (5f3b84aa says "paper batches against an open position"; its title does not say all callers).
8. I ran no test or check this turn; every result above is the 00:17 record or a commit/review text. No size cap or budget was measured.

## BLOCKED (owner must act)
The 23 Nov test has no owner-questions file and `spec/open-questions.md` has no row for these questions; they sit in `ic-live-test-2026-11-23-issues.md` ("Questions for the owner"). The next session files `docs/process/owner-questions-2026-11-24.md` with every item below.
- **D-59**: keep index stops after part of a two-expiry trade settles, or remove them with a visible note? Nothing for D-59 can be built until answered. No answer is in my inputs.
- Wording reads still owed: ADR-317 (header "PENDING OWNER READ"; the leg-stop sentence is not owner-approved, pin `tests/errors/template_pins.json` ~L4248 stays pending; the exit-sentence pin ~L4244 can move to reviewed); ADR-319 point 3 (a kept duplicate blocks Add to Paper) "PENDING OWNER READ". ADR-318 was decided by the owner on 23 Nov 17:20; its point (4) by the owner on 23 Nov.
- Owner call from review-order-fix and review-d04: a Reduce on the Compare row shows "2 of 2" though taking it makes "3 of 2" (wording is the owner's); ADR-318 (4) changes open owner trade 164 to "1 of 2" on deploy.
- Questions of the issue list for the seven: D-01, D-04, D-60 are answered by ADR-317, ADR-318, ADR-319 (D-60 reading pending); D-02: no answer recorded, the branch went with buys first.
- Not answered in my inputs, not for this branch, still open: D-21, D-25, D-33, D-61, D-62, D-34, D-35, D-41, D-48, D-51, D-54, D-55, D-56, D-68. Each stays as it is until the owner answers.

## PARKED
Nothing is parked with an issue number. A tracker was not reachable this turn (desk run, no `gh`), so each row says "no issue yet"; the next session files them (rule B1) with `python scripts/orchestrator/gh_issue.py app deferred "<title>" <body-file>` and writes the numbers here:
- no issue yet: D-03 minors (PENDING 5). Title: "D-03 follow-ups: pooled expiries, read-failure line, full-exit note".
- no issue yet: D-02 minors and real-order order not guaranteed (PENDING 6).
- no issue yet: D-04 split-confirm entry shape and A-26/A-27 at the limit (PENDING 6).
- no issue yet: D-05 stale comments, timeout wording, missing tests (PENDING 6).
- no issue yet: front end failure in `tests/option-chain.test.js`, if not fixed (PENDING 1).
- no issue yet: any D-60 path the re-review finds not closed (PENDING 3).
Rows with a parked remainder stay PARTIAL: D-01 to D-05 and D-60 are PARTIAL; D-59 is NOT STARTED.

## NEXT
Decision first (owner, before any D-59 code): the D-59 question above.
1. `git worktree list`, then `git -C <work folder of fix/ic-live-test-1123> rev-parse HEAD`: must print `e1b210d88729f37a0e94740d443815d8e7c8720a`. Anytime, no market needed.
2. `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_paper_triggers_routes.py` (from the work folder; one file only, the host serves prod). Anytime. Settles PENDING 2.
3. `cd frontend && npx vitest run tests/option-chain.test.js`, then `npx vitest run`. Anytime. Diagnoses PENDING 1.
4. Dispatch the reviews of PENDING 3, then `python tools/ci_local.py` before any push.
5. Live-price walk of D-01, D-03, D-05, D-60 on the branch: only on an exchange trading day, from 09:15 IST; check the exchange calendar first. `scripts/live/probe.py` is read-only and needs the owner's stored Kite session (the owner logs in). I did not find the app start commands for a live walk; the next session confirms them in `docs/process/runbook.md`.
- Push only on the owner's explicit words.

## Armed timers, jobs, lanes
None known: I started none and the inputs list none. Not verified against the running machine.

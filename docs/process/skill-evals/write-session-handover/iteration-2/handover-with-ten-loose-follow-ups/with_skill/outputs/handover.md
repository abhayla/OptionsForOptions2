# Session handover 2026-11-24 00:20 IST: fix the seven class-1 defects of the 23 Nov live iron condor test

Written 24 Nov 2026 00:20 IST. Nothing is pushed. The owner's words "push ..." have not been given.

- Goal: the seven class-1 defects of `ic-live-test-2026-11-23-issues.md`: D-01, D-02, D-03, D-04, D-05, D-59, D-60.
  Six have commits. D-59 has none.
- Branch: `fix/ic-live-test-1123`, in a separate work folder. Its path is not in the material I was given; run
  `git worktree list` and take the folder that lists this branch.
- Tip, full id: `e1b210d88729f37a0e94740d443815d8e7c8720a` (23 Nov 23:50 IST, "D-60 r2: Add to Paper refuses a kept
  duplicate with the gate's own sentence ...").
- Base: `d387d4cda73dc6c180b49ef946ff533c2d439e91` (merge of PR #721, 17 Nov), the parent of the first branch commit
  `53dfc568b807b09493101c02ff2d1fd644b705a4`. The branch holds 46 commits over it (`git rev-list --count 53dfc568^..HEAD`
  gave 46, equal to the 46 lines of `branch-commits-over-main.txt`). One of the 46 is the merge
  `fcc7a7fe93ad5f9e8be340c804f1635ea1cb947f` of `fix/ic-live-test-1123-order`. I had no `main` ref to count against; the
  base is inferred from the commit list.
- Documents of the test: the issue list `ic-live-test-2026-11-23-issues.md` and the review notes
  `ic-live-test-2026-11-23-reviews.md` (13 review sections). Where they live is not stated in my material; ask the owner.

## Status of the check (read first)
The whole-branch results as recorded at 00:17 (not re-run by me; this note was written without a database or node):
- `python tools/ci_local.py`: 16 passed, 0 failed, 5 skipped. The 5 skipped are not named in the record.
- DB test files touched: 189 of 189. D-60 paper duplicate: 2 of 2.
- Front end: 2360 of 2361. ONE FAILURE, not diagnosed: `tests/option-chain.test.js` "row 33: a strike range change ..."
  (expected strikes_each_side 5, got 15). Run alone it passes (27 of 27). That looks order-dependent; it is a guess,
  nobody has looked, and I did not diff the branch against option-chain files.
- The record does not name the commit it ran on. The last commit is 23:50 and the check 00:17, so I take it to be the tip;
  confirm before relying on it.
- The FULL pre-push check (`python scripts/orchestrator/prepush.py --full`, which writes the marker `git push` needs, see
  `docs/process/runbook.md` "Before a push") has NOT been run. `ci_local.py` is the fast part only.

## DONE
Only rows whose last commit was reviewed with no later commit on the same code, and which the 00:17 check followed.
"PASS WITH FINDINGS" means the review left no open MAJOR for that row.
- D-02 order of adjustment orders (REQ-159 AC-6): paper batches are listed and recorded buys first, an entry is recorded as
  sent, the Exit button lists buys first. Commits `53dfc568`, `7f649dbb`, `268c81ab`, `5f3b84aa` plus merge `fcc7a7fe`.
  Reviews: `review-order-fix` (PASS WITH FINDINGS; its two MAJORs, the Paper-tab `exitRowsFor` and the server writer, are
  answered by `5f3b84aa`, which sorts inside the one writer `paper_store.place`, judged from the commit title) and
  `review-d02` (PASS WITH FINDINGS, covers `53dfc568..5f3b84aa`, minors only). Caveat in PARKED: paper only.
- D-03 armed index exits after an adjustment: kept armed, marked with the new short strike, "Keep this level", armed exits
  listed in the paper confirm list. Commits `e523ad71`, `0a26b488`, `e31c98cb`, `3696188d`, `740cc394`, `ec873c24`,
  `11754f63`. Review `review-d03-r2` of `e31c98cb..11754f63` (PASS WITH FINDINGS, both earlier MAJORs closed; its "STILL
  OPEN" items are in PARKED, so D-03 is PARTIAL).
- The Compare "adjustments used" count never shows above the plan maximum: `391cec9c`, `6c516c9c`, reviewed in
  `review-order-fix` (defect 2, "covers the class: PARTLY"; the open part is the D-04 work below, still in PENDING).

## PENDING
Each row: what is left, who, and the trigger.
1. Re-review of fix rounds nobody has reviewed. Who: a Tier B reviewer, read-only. Trigger: now, no live prices needed.
   - D-01: the fix of the reviewed MAJOR (a leg stop with no feed key was judged against the index) is `17836744` plus
     `383d57ed`; `review-d01` covered `d25c3d73 / f026a598 / 48040b55` only, and its verdict was "fix the MAJOR before merge".
   - D-05: `review-d05-r3` says REVISE (one MAJOR: the confirm dialog stays open after an unreadable 2xx refresh). The fix
     is `bd9339db` (test) and `ef733f08`; no later review. Rounds so far: review, r2, r3, so rule B1 (at most 2 rounds)
     is already passed: after this re-review, ship with the findings listed or park; no further round.
   - D-04: `review-d04-p2` covered up to `340155a6`. Unreviewed: `2915daf6` (server accepts reducing baskets at the
     maximum, which answers the MAJOR of `review-d04`) and `6972d3d7` (fall back to the current shape when the entry shape
     cannot be classified, which answers one of the two p2 MAJORs). The other p2 MAJOR is in PARKED.
   - D-60: `review-d60` says REVISE (4 MAJORs). Round 2 is `1a81d59e` (one door `frontend/src/lib/legDoor.js`, Increase
     obeys the lots limit, modal) and `e1b210d8` (Add to Paper refuses a kept duplicate with the gate sentence); no review
     of it. A further round would be the third (B1).
2. D-59 (armed index stops silently removed when one expiry of a two-expiry trade settles) has NO commit and no test.
   ADR-317 (4) says an index exit stays armed while any leg is open, but a search at the tip for "D-59" finds it only in
   `.claude/kit/CHANGELOG.md`, nowhere in code or tests. Who: next session. Trigger: a failing test first, in `tests_app/`,
   on the settlement path `backend/ofo_app/paper_settlement.py`. First real case: strategy 164 (23 Nov and 1 Dec legs).
3. Live-price check on the branch, 24 Nov 2026 (a Tuesday; I did not check the NSE holiday list), from market open
   09:15 IST. Who: the next session with a live feed. On a paper iron condor: (a) a crossed stop is refused with the approved
   sentence and a no-price state still saves, (b) a second save says "Already set", (c) after a roll the old index exit is
   marked, (d) at the plan maximum rolls are withheld and Reduce is accepted, (e) a held contract asks Increase quantity /
   Keep separate / Cancel. Nothing in the 00:17 record covers live prices.
4. The one failing front-end test: diagnose it before any push. Who: next session. Trigger: before the full pre-push run.
5. Name the 5 skipped tests of `ci_local.py` and check they were also skipped on the base `d387d4cd`. Who: next session.
6. The full pre-push check and the push: only on the owner's explicit words. Who: the owner says, the next session runs it.

## BLOCKED
The owner must act. The 23 Nov decisions are `spec/decisions/ADR-317.md`, `ADR-318.md`, `ADR-319.md`. The repository has no
owner-questions file for 23 Nov (the newest is `docs/process/owner-questions-2026-11-13.md`) and `spec/open-questions.md`
has no row for them (searched "live test", "23 Nov", "D-59", "D-21": no hit). The next session writes
`docs/process/owner-questions-2026-11-24.md` with the items below, each with a recommendation, and holds them there.
1. ADR-317 header says "PENDING OWNER READ" for the wording; its point (4) (triggers follow the legs) "still awaits the owner".
   The leg-stop sentence was never approved: only the exit sentence was (17:12). `tests/errors/template_pins.json`
   holds 10 entries marked "pending owner read" at the tip (not split by branch). Open until read: those pins stay pending.
2. ADR-319 point (3) (a kept duplicate blocks Add to Paper): "PENDING OWNER READ", decided by the lead only.
3. Questions of the issues list with no answer in anything I was given (16 of its 19): D-59, D-02, D-21, D-25, D-33, D-61,
   D-62, D-34, D-35, D-41, D-48, D-51, D-54, D-55, D-56, D-68. Answered on the record: D-01 (17:12), D-04 (17:20, and
   point 4 at 23:20; ADR-318), D-60 (lead decision, owner read pending). D-02 was built with no owner answer I can see.
   Open until answered: the matching defects stay unbuilt.
4. From `review-d04`: A-26 "Buy back the decayed untested short" and A-27 "Buy back cheap shorts" are still offered at the
   limit (ADR-318 names only Reduce and Close tested spread). Confirm intended.
5. From `review-d04-p2`: a plan-less strategy that was already reduced switches playbook on deploy (strategy 164 shows "1 of
   2" instead of "1 used; no plan maximum set"). Intended by ADR-318 (4); the owner should know before a deploy.

## PARKED
No issue exists for any item below yet; I could not file them (no tracker access in this session). The next session files
them first with `gh issue create`, label `parked`, titles as written, and writes the numbers here. Rule B1 applies.
- D-03 leftovers (no issue yet). Title: "D-03: marks pool shorts across expiries and name a call exit when only the put side
  changed; same-instant created_at tie; confirm dialog shows no line when the armed-exit read fails; a full exit does not
  say exits will be cancelled; Keep on a persistent mark failure re-stores the row". Source `review-d03-r2`. D-03 is PARTIAL.
- D-04 entry shape (no issue yet). Title: "D-04: an entry placed in two confirms (hedges first) gives a wrong entry shape;
  re-entry after a full exit keeps the old first shape; condor rules run on a put spread (S-02 can fire)". Source
  `review-d04-p2` (a MAJOR and two MINORs; "not verified that the builder ever splits confirms"). D-04 is PARTIAL.
- D-05 leftovers (no issue yet). Title: "D-05: stale comments claim a removed guarantee (PaperStrategies.vue:7,
  usePaperRefresh.js header); concurrency test never shown red with the lock removed and can leak rows if setup fails;
  leg-stop saves get no mixed line; the timeout line says not saved though the server may have stored it". Source
  `review-d05-r2`, `review-d05`. D-05 is PARTIAL until the re-review in PENDING 1.
- D-02 leftovers (no issue yet). Title: "D-02: stop-out alert lists prices in contract-id order; no test through
  paper_limit.place_checked; two SELL adds can leave a put unprotected between fills; entry docstring". Source
  `review-d02`. Also from `review-order-fix`: real-order batch order is not guaranteed (finding
  `publisher-basket-order-not-guaranteed`), so this fix must not be cited as covering ADR-117 or REQ-058 Q238.
- D-60 leftovers (no issue yet). Title: "D-60: warning key is instrument_id plus action but the gate ignores action (BUY and
  SELL of one contract: no warning, blocked at execution); drafts-mode netting (REQ-109 AC-9) not examined; same-token
  weekly/monthly and null instrument_id matching". Source `review-d60`, which predates round 2: first re-check which items
  round 2 closed. D-60 is PARTIAL.
- D-59 not started (no issue yet). Title: "D-59: index stops removed silently when one expiry of a two-expiry trade settles".
  The next session files it even though PENDING 2 works on it, so it cannot be lost.
- Test flake (no issue yet). Title: "front end: option-chain.test.js row 33 fails in the full run, passes alone".
- The other 64 of the 71 consolidated defects (classes 2 to 5) are untouched by this branch; their list is
  `ic-live-test-2026-11-23-issues.md`. No issue is filed from this note for them.

## NEXT
No owner decision is needed before the first step; take BLOCKED 1 and 2 to the owner when he is on.
1. Find the work folder and confirm the branch: `git worktree list`; then in that folder `git rev-parse HEAD` must print
   `e1b210d88729f37a0e94740d443815d8e7c8720a` and `git status --short` must print nothing. No market needed.
2. File the PARKED issues with `gh issue create`, then do PENDING 1 (the four re-reviews).
3. Write the D-59 failing test first. Run the neighbouring file once to see it green:
   `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_paper_triggers_routes.py`
   (DB tests one file at a time; the host serves prod). Then add the settlement case.
4. From 09:15 IST on 24 Nov (market open, live prices) run the live checks of PENDING 3 on a paper iron condor.
5. Front end, to diagnose the failure: `npm run test:run` in `frontend/`. Before any push, only when the owner says so:
   `python scripts/orchestrator/prepush.py --full`.

## What I did not measure
- Nothing was re-run: the figures above are the 00:17 record. I read no code; what a commit does comes from its title
  and the review notes. The reviews' file:line positions may have moved.
- The real work folder was not inspected: "nothing pushed" and the tip come from your words and the commit list. In a
  checkout at the same tip `git status --short` printed nothing and the commit count was 46.
- No edit of a rule file or the instruction file is recorded for this session, so I ran no size check. `cf8a0077`
  regenerated the spec digest for ADR-317; the digest is not an always-loaded rule file.
- Not checked: the NSE calendar for 24 Nov, whether `main` moved after 17 Nov, open pull requests.

## Armed timers, jobs, lanes
None known. I was told of none; the work folder's process list was not checked.

# Session handover: iron condor live test 2026-11-23 fixes (written 2026-11-24, 00:20 IST)

Goal: fix the seven critical defects of the 23 Nov 2026 live iron condor test: D-01, D-02, D-59, D-03, D-60, D-04, D-05. Nothing pushed.

Branch: the name fix/ic-live-test-1123 is NOT a ref in the checkout this note was written from (REPO is detached, `git branch -a` shows only `(no branch)`). The work is the 46 commits below, reachable from HEAD.
Full commit id (HEAD): e1b210d88729f37a0e94740d443815d8e7c8720a (committed 2026-11-23 23:50:01 +0530).
Base: d387d4cda73dc6c180b49ef946ff533c2d439e91 (parent of the first branch commit 53dfc568b807b09493101c02ff2d1fd644b705a4; merge of PR #721). The input list names main as the base, but no `main` ref exists in this checkout, so the base is inferred from the first commit's parent, not confirmed against main.
Count: `git rev-list --count 53dfc568b807b09493101c02ff2d1fd644b705a4^..HEAD` prints 46. The input file branch-commits-over-main.txt has 46 lines.

Evidence for the header (commands run this turn):
- `git -C <REPO> log --oneline -5` shows e1b210d8 at the top.
- `git -C <REPO> status --short` prints nothing (clean).
- `git -C <REPO> for-each-ref` prints nothing (no refs at all).
- `git -C <REPO> rev-list --count 53dfc568...^..HEAD` prints 46.
- `git -C <REPO> merge-base --is-ancestor 1b37fde5...` exits 0 (the oldest listed commit is in HEAD's history).

Checks: the whole-branch check results were recorded at 00:17 on 24 Nov (input check-results-00-17.txt). They were NOT re-run for this note. HEAD is older than that record, so the record covers HEAD.

## DONE
- Nothing in the seven critical defects is closed end to end. Each has a fix commit, and each fix's review verdict is PASS WITH FINDINGS or REVISE (see PENDING and PARKED).
- Recorded, not re-run: `python tools/ci_local.py` 16 passed, 0 failed, 5 skipped (check-results-00-17.txt, 00:17 on 24 Nov). This is a result on the whole branch, not a per-defect proof.
- Recorded, not green: front end 2360 of 2361 passed, one failure in frontend/tests/option-chain.test.js "row 33 ..." (expected strikes_each_side 5, got 15); run alone it passes 27 of 27. Listed under PENDING.

## PENDING
- D-01 re-review on HEAD. The review of d25c3d73, f026a598, 48040b55 (review-d01) said PASS WITH FINDINGS with one MAJOR: a leg stop whose contract has no feed key was compared with the index spot. Commits 57a6c387, 17836744 and 383d57ed came after that review and address it, but no review has run on them. Who: a Tier B reviewer. Trigger: the review's verdict has no MAJOR on e1b210d8.
- D-04 re-review on 2915daf6..6972d3d7. The reviews (review-d04 and review-d04-p2) found: a MAJOR where the Reduce and Close offers at the plan maximum were refused by the server (commit 2915daf6 makes reducing baskets pass; the review predates it), and a MAJOR where a None entry type had no fallback (commit 6972d3d7). A second MAJOR, an entry split across two confirms gives the wrong rule set, has no commit. Who: a Tier B reviewer, then the owner for the split-confirm case. Trigger: review verdict with no MAJOR.
- D-05 test run and re-review. Commit 21d30cd0 says the backend concurrency test was "NOT yet run: role ofo_app at its 10-connection limit". No later commit records a run. Commit ef733f08 (doExit refuses while prices are paused; unreadable refresh closes the confirm dialog) fixes the one MAJOR of review-d05-r3 but has no review. Who: the next session runs the test (see NEXT); a Tier B reviewer re-reviews ef733f08. Trigger: test passes on the DB host and the review has no MAJOR.
- D-60 round 2 re-review. Commits 1a81d59e and e1b210d8 (the round 2 fix) follow the review-d60 review, which had four MAJORs: the warning key (instrument id plus action) differs from the gate's key (expiry, type, strike); the paper path never runs the duplicate gate; the Option Chain add path is silent; and Increase onto a held leg has no max-lots check. Round 2 claims one door (legDoor.js) and that Increase obeys the lots limit, but no review has checked this against the four MAJORs. Who: a Tier B reviewer. Trigger: review verdict with no MAJOR.
- D-02 and D-03 remainders are in PARKED (PARTIAL).
- Whole-branch re-check after the items above: `python tools/ci_local.py` and the front-end run that failed at 00:17. Who: the next session. Trigger: all four re-reviews done.

## BLOCKED
- Owner, D-59 (issues file, question line 41): keep the armed index stops after part of a two-expiry trade settles, or remove them with a visible note? No commit exists for D-59, so it stays open until the answer.
- Owner, D-01 (issues file line 39): reject a stop on the wrong side of the market, or ask first? The code refuses a crossed stop with the approved sentence (commit 48040b55), which reads as the reject choice. The owner has not recorded this as an answer in the inputs. The leg-stop sentence is not owner-approved: only the exit sentence is (ADR-317; pin in tests/errors/template_pins.json line 4248 stays pending).
- Owner, D-02 (issues file line 42): block, reorder or warn on adjustment orders? Commit 5f3b84aa reorders (buys first). Owner to confirm.
- Owner, D-04 (issues file line 43) and the Reduce/Close at the plan maximum question (review-d04): relax the server for risk-cutting baskets, or word the offer differently. Commit 2915daf6 relaxes it; owner to confirm. Also whether a third adjustment may be offered.
- Owner, D-60 (issues file line 40): refuse, merge or warn on a duplicate or fifth leg? Round 2 makes it a question. Owner to confirm.
- Owner, missing-feature questions from the issues file (lines 44 to 57), none answered in the inputs: D-21 hide Reduce when it raises max loss; D-25 Take profit only when in profit; D-33 block paper trades on short funds; D-61 note after buying back one short; D-62 close-one-leg route; D-34 profit-target amount; D-35 notification channels; D-41 P&L and health on cards; D-48 change expiry of existing legs; D-51 Strategy Chart for paper trades; D-54 playbook Test and delete confirm; D-55 chain filters and Change/OI columns; D-56 Home overview; D-68 day total P&L.
- Owner, Compare wording (review-order-fix Defect 2): a REDUCE at the limit is counted, but the row shows "2 of 2". The owner decides the wording.
- Owner, ADR-317 leg-stop sentence read (review-d01 MINOR): the leg sentence wording needs the owner's read before its pin moves.

## PARKED
- D-03 remainder (PARTIAL). Still open per review-d03-r2 (range e31c98cb..11754f63): pooled shorts across expiries and a call exit named when only the put side changed (`_adjustment_marks`); a same-instant `created_at >= latest` tie; three MINOR (a read failure shows no line in PaperConfirmDialog askArmedExits; a full exit does not say the armed exits are cancelled; Keep on a persistent mark failure re-stores the row). No issue yet; the next session files it as "D-03 remainder: pooled shorts, same-instant tie, Keep and read-failure lines".
- D-02 remainder (PARTIAL). Five MINOR in review-d02 (stop-out alert lists targets in contract-id order, not buys-first; entry-as-sent only in a docstring; re-entry on a flat book reordered; two same-side SELL adds keep sent order; no test through paper_limit.place_checked). The Opus review (review-order-fix) also said stop fire, settlement and tracking exit are not buys-first, and exitRowsFor in paperList.js builds its own order; the D-02 review says the exit list matches the server key, but not the other placers. No issue yet; the next session files it as "D-02 remainder: placers outside paperOrdersFor and five MINOR".
- D-05 remainder. review-d05-r3 MINOR: no test for the unreadable-shape confirm case; links stay live while paused. review-d05 MINOR: the lock is held across the live-price read; a timeout shows "could not get an answer" although the server may have stored it; no test for cancelled/fired triggers. Number() compare of "29,990.00" gives NaN (review-d05-r2). No issue yet; the next session files it as "D-05 remainder: test gaps and timeout line".
- D-01 MINOR. The lowercasing regex in PaperStops.vue notSaved turns "Zerodha ..." reasons into lowercase (commit 48040b55). Test gaps: no test for ctx None, market closed, read raising, stale leg price. No issue yet; the next session files it as "D-01 remainder: notSaved casing and no-price test gaps".
- Top-15 defects not in the seven, with no commit in the 46: D-06, D-07, D-08, D-36, D-21, D-22, D-71, D-12. No issue yet; the next session files one issue per defect, titled with the defect's line in ic-live-test-2026-11-23-issues.md.

## NEXT
1. Owner first: answer the D-59 question (BLOCKED, issues file line 41). It decides whether the D-59 fix is built.
2. Then, from any clone: `git checkout e1b210d88729f37a0e94740d443815d8e7c8720a`, and confirm `git rev-list --count 53dfc568b807b09493101c02ff2d1fd644b705a4^..HEAD` prints 46.
3. Run the concurrency test that has never run, one file only (CLAUDE.md: the DB host serves prod): `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_paper_triggers_routes.py`. Expect the role's 10-connection limit to matter; if it does, record the count and stop.

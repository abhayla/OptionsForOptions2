# PC round 2 plan (written Sat 28 Nov 2026, 14:15)

Spec basis: `.claude/rules/project/cloud-first-testing.md` (T1 to T7), `docs/process/runbook.md` "Test rounds"; round 1 record (PASS 15, FAIL 8, PARTIAL 41, BLOCKED 11 of 75; 16 of 33 FAIL/PARTIAL rows were plan or set-up faults; free memory fell to 1.7 GB at 13:37).

## 1. What went wrong in round 1 (waste, by class)
| Class | Round 1 examples | Cost |
|---|---|---|
| A. Plan named a thing that does not exist | W-04 strategy 155; W-21 table `actionable_alerts`; TC-5 and T2-17 wrong address; W-32 "Change expiry" select; W-20 B-N1 shape; T4-03 fixtures C5-C9; W-29 fixtures | about 8 rows |
| B. Plan asked the impossible or wrong thing | W-01 (Reset keeps levels; no figure printed), W-14 (linked boxes), W-15 (leg-order sentence), T3-09 (no reason chosen), T1-16 (needs exactly one unpriced trade; PC has 9) | about 5 rows |
| C. Stale set-up | vite not restarted after checkout (404 on 3 routes until 11:37; W-26 void); stale tabs polluted W-31; seed refused 15 of 17 rows; `db_run.py` ran an old test copy at revision 0030 | rows void, hours lost |
| D. Run on the PC what the cloud can prove | 75 checks incl. closed-market logic, wording, dialogs | memory, time |
| E. Steps skipped | W-06, W-25 (B, D, E), T3-13, T3-15, T4-01 | PARTIAL with no answer |
| F. Blocked by missing data | W-30, W-33, W-09, W-10, W-11, W-17, W-19, T1-14, T2-19, T2-21, T4-04 | 11 BLOCKED |
| G. Known D-1 (no stored Zerodha session) | W-05, W-35, W-28, TC-2, W-07, T2-06, T3-01, T3-12, T3-17 | 9 rows that can only fail |

## 2. Scope: PC ONLY list plus at most 10 cloud-proven samples (rule T2 to T4)
Class each check CLOUD or PC ONLY with a one-phrase reason (T1) in a table before the round; that table is the round's checklist.
- PC ONLY (real link to his database, his real rows, his machine, a broker session, the live feed): W-02 and W-03 (24 s reads, expiry list failure), W-13 (6 s "Answered alerts" give-up), W-34 (confirm the worker defect on his data), W-25 B/D/E (feed or API stopped), W-06 steps 2 to 5 (his 17 closed / 9 not-live strategies), W-31 after a clean restart, the 2028 expiry data pull, the migration 0059 DB test on a fresh test database.
- Not run (known D-1, needs the stored session): W-05, W-35, W-28, TC-2, W-07, T2-06, T3-01, T3-12, T3-17. List as "KNOWN D-1, not run" instead of failing again.
- Not run (cannot be created with the market closed, Monday only, needs owner approval, or the browser cannot do it): W-30, W-33, W-09, W-10, W-11, W-17, W-19, T1-14, T2-19, T2-21, T4-04. Put in a "Monday" list with the missing precondition named. W-10's stop is not saved without owner approval (it would change a running trade).
- Cross-check sample: at most 10 of the 11 round 1 PASS checks (W-12, TC-1, W-16, W-18, TC-3, W-22, W-24, TC-4, EXTRA-2028, T1-18, T2-09), preferring those that touch real data. A failure in the sample means the cloud method is at fault; find the root cause the same day (T4).
- Everything else (wording, dialogs, counts, refusals): proven in the cloud against the same build, not repeated on the PC.

## 3. Before the round: fix the plan in the cloud, not on the PC (rule T5)
Walk every PC ONLY step once in a cloud browser with seeded data. Fix each round 1 plan fault and name the real object:
1. W-04: use an existing strategy id; select by strategy id, never by name.
2. W-21: use the tables `paper_alerts` and `strategy_alert_style`.
3. TC-5, T2-17: open each address through the screen server and confirm it.
4. W-32: do not use the "Change expiry" select; write the control that exists.
5. W-01: Reset keeps typed levels, so expect that; take the plan-block check from a strategy that prints a stop or target figure (O-R-09), or drop it.
6. W-14: Target and Target (Rs) are linked; change the step to what typing can reach.
7. W-15: the sentence orders legs by leg number; state the expected sentence per leg order and how to flip the side badge for the same-side variant.
8. W-20: describe B-N1's current shape; the sentence exists on #209.
9. T3-09: add "choose a reason before dismissing".
10. T1-16: needs exactly one unpriced trade; seed one in the cloud copy, or mark it not possible on the PC (9 unpriced).
11. T4-03, W-29: create the fixtures (C5 to C9, a real row, a SENSEX trade, a bought call) in a named set-up step, or remove the check.
12. Every check ends with an explicit expected result and a recording line (PASS / FAIL / BLOCKED plus one sentence and the id).
Gate: no check goes to the PC unwalked; a check that shows a plan fault is corrected or removed first.

## 4. Set-up on the PC (in this order; write each result line)
1. Fetch and check out the build commit; write the sha at the top of the results (round 1 was `5fc6b102`).
2. Restart the screen server (vite) after the checkout, then open one new route through it (`/api/plan-watch`, `/api/monitoring-state`, `/api/market/exit-state`) and see it answer, not 404. Anything run on a stale server is void.
3. Database tunnel up (confirm with a trivial query). Migrations applied (0059 and later). Test migrations on a fresh test database; do not use the written `db_run.py` command against the old test copy at revision 0030.
4. Seed with the seed command's mapping for a real snapshot (the snapshot `name` holds the trading symbol); expect "written 17", rerun "unchanged 17".
5. Close all old browser tabs; one browser window only.
6. Memory: write free memory at start. One helper at a time. Stop below 3 GB free. Never run the full push check on the PC.
7. API log "paper settlement: no broker session" is the known D-1; do not log it as a finding.

## 5. How the round runs
- Order: set-up checks; W-02 and W-03 first on a fresh start with nothing else running (they may be inflated by load; note free memory beside the time); then the shorter PC ONLY checks; W-25 B/D/E last (they stop the feed or API); then the sample.
- Time box 5 minutes per check. If no answer, record PARTIAL with the step reached and move on; never leave steps unrun without naming which and why.
- Close tabs after each check. Record free memory every 10 checks.
- Round 1 product findings (W-02, W-13, W-34) are checked once on the new build, not retried.

## 6. Recording and close
- Per check: id, class (PC ONLY or CLOUD sample), result, proof level (cloud test, cloud browser, PC, live market; T7), one sentence of evidence.
- Each FAIL or PARTIAL gets a cause tag: product, plan fault, set-up fault, known D-1, unclear. Target for plan and set-up faults: 0.
- Close with counts, the not-run list with reasons, lowest free memory seen, and minutes per phase.

## 7. Success measures
- About 30 checks or fewer on the PC (round 1: 75).
- Zero checks that name a missing object; zero known-D-1 checks run.

## 8. For the owner
- Approval to save W-10's stop on a running trade.
- Whether a stored Zerodha session (D-1) is arranged before round 2.

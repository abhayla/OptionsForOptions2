# PC round 2 plan, Sat 28 Nov 2026 (written 14:15 IST)

Standing-direction step: clean-up D-13. Basis: rule cloud-first-testing T1 to T7; round 1 record (PASS 15, FAIL 8, PARTIAL 41,
BLOCKED 11 of 75; 16 of 33 FAIL/PARTIAL rows were plan or set-up faults; free memory 1.7 GB at 13:37).
Paper only. A submitted order is not an executed order; no automatic retry. This plan starts nothing; it is the order of work.

## What went wrong in round 1 and the fix
| Waste in round 1 | Fix in round 2 |
|---|---|
| 75 checks all run on the PC, 16 of 33 non-pass rows were plan faults | Register classed CLOUD / PC ONLY (T1); CLOUD walked in a cloud browser first (T5); PC list = PC ONLY rows + at most 10 CLOUD sample rows (T4) |
| Memory fell to 1.7 GB; API, worker, feed stopped at 13:37 | One browser window, one helper at a time, tabs closed after each check, stop below 3 GB free, no full push check (T6) |
| vite read the API route list once; `/api/plan-watch`, `/api/monitoring-state`, `/api/market/exit-state` 404 until restart at 11:37 | Restart vite after the API is up and prove the three routes before row 1 |
| Slow rows (W-02 24 s, W-13 about 6 s) possibly inflated by load | Run alone, one tester, server time read from the API log |
| Seed refused 15 of 17 rows (name column holds trading symbol); tunnel down 09:51; db_run.py ran an old copy at revision 0030 | Set-up checks below, before any row |

## Part A: before the PC (cloud, now until the PC starts)
1. Build ONE register from the 75 rows of round 1 (record in round1-record-28nov.md). Edit the existing plan table; do not
   rebuild it. Columns: id, source, steps as a user on screen, expected, needs, money path yes/no, `Class`, `Proof level`,
   status, evidence. Class is `CLOUD` or `PC ONLY: <reason in one phrase>`.
2. Run `python docs/process/skill-drafts/run-live-market-test-day/scripts/check_register.py <register file>`; fix every row it
   names; send nothing to the PC before exit 0 and `PASS`. (Not run here: the register is not built yet.)
3. Walk every CLOUD row once in a cloud browser against build `5fc6b102` plus fixes; correct plan faults before the round (T5).
   Set Proof level (cloud test, cloud browser, PC, live market).
4. Write the PC start message for a FRESH PC session: build, database revision (0059 applied 09:59), rows already done
   (the PASS 11), open paper trades to keep (the 9 unpriced trades; strategies 207, 209, 220), the order of the day, the rules,
   the finish line. Name this coordinator session so the PC can reply.

### Class of the rows round 1 named
| Row | Class | Reason / action before the PC |
|---|---|---|
| W-26, W-01, W-32, W-04, W-14, W-15, W-20, W-21, W-29, TC-5, W-31, T1-16, T2-17, T3-09, T4-03 | CLOUD | Plan faults, correct first: W-26 raise-lots step, fresh screen server; W-01 Reset keeps typed levels and #209 prints no stop/target (O-R-09), change the expectation; W-32 not the "Change expiry" select; W-04 strategy 155 does not exist, pick a real one; W-14 Target and Target (Rs) are linked, redesign step; W-15 legs ordered by leg number, fix same-side variant; W-20 B-N1 changed shape, sentence is on #209; W-21 table `actionable_alerts` does not exist, name the real one; W-29 build fixtures (real row, SENSEX trade, bought call) or drop; TC-5 and T2-17 correct address; W-31 close stale tabs; T1-16 needs exactly one unpriced trade (PC has 9), build that case in cloud; T3-09 choose a reason before dismissing; T4-03 create long-name fixtures C5 to C9 or drop |
| W-34 | CLOUD | Real worker defect: failing test first, fix, then cross-check |
| W-06, T3-13, T3-15, T4-01 | CLOUD | Steps not run; run in the cloud browser (W-06 steps 2 to 5; T3-13 user playbook; T3-15 single delete then Undo; T4-01 Live card leg table) |
| W-02, W-03, W-13 | PC ONLY: real link speed to his database | Slow-answer rows; see Part C |
| W-25 parts B, D, E | PC ONLY: needs the feed or API stopped on his machine | Run last. Other parts CLOUD |
| W-05, W-35, W-28, TC-2, W-07, T2-06, T3-01, T3-12, T3-17 | PC ONLY: needs a stored Zerodha session (known D-1) | Run only if a stored session exists at the start; else record BLOCKED D-1, no retry |
| W-30, W-33, W-09, W-10, W-11, W-17, W-19, T1-14, T2-19, T2-21, T4-04 | Not runnable today | Kept out: market closed (no monthly Iron Condor trade or "R2 test" playbook), D-1, owner approval needed, no alert with an opportunity row, no throttle/resize in that browser, Monday only, no plan on a draft, saving a stop would change a running trade |
| PASS 11 (W-12, TC-1, W-16, W-18, TC-3, W-22, W-24, TC-4, EXTRA-2028, T1-18, T2-09) | already PC-proven | Not repeated. The cross-check sample (at most 10 CLOUD rows) is drawn from the corrected plan-fault rows after their cloud pass |

PC list: 3 slow rows + W-25 B/D/E + up to 9 D-1 rows if a session exists + sample of at most 10, about 23 rows at most, against 75.

## Part B: set-up on the PC before row 1
5. Stack (API, feed, worker, Redis) detached from the PC session, own log files, `python -u`. The feed needs `FEED_MODE`,
   `REDIS_URL`, `LIVE_MARKET`, `DB_POOL_SIZE`: copy from the running process or `scripts/orchestrator/dev_run.py`. Keep the start
   lines in one file on the PC.
6. Read each process's `ParentProcessId` (PowerShell `Get-CimInstance Win32_Process -Filter "ProcessId=<pid>"`). If a parent is the
   PC Claude session, note open paper trades, restart detached, wait one minute, confirm the worker lists every open paper trade,
   tell the owner the gap. Two reads a minute apart.
7. Database: tunnel up (it was down at 09:51); revision 0059; `db_run.py` must run the CURRENT test copy (read the revision it
   reports; last time revision 0030). The 22000 vs 23514 failure in `test_migration_0059_last_close.py` is a test defect (Lane N), not a
   product fault. Seed with the renamed-key copy (set-up step 5b): a rerun must say "unchanged 17".
8. Restart vite AFTER the API is up. Route check before row 1: request `/api/plan-watch`, `/api/monitoring-state`,
   `/api/market/exit-state`; each non-404; repeat one minute later. Any 404 stops the round until fixed.
9. Memory: read free memory now and write the figure down. Close every old browser tab (W-31). One browser window.

## Part C: during the round
10. Before EACH block of rows read free memory and write the figure with the time (`TZ=Asia/Kolkata date`). Below 3 GB: stop, close
    tabs, do not start the next block. (Round 1 reached 1.7 GB at 13:37 with no stop figure.)
11. One tester, one helper at a time, no full push check on the PC, tabs closed after each check.
12. Slow rows (W-02, W-03, W-13) run first in a block, alone, nothing else running. For each: time pressed, exact words on screen,
    and the SERVER time from the API log for the same request, not the stopwatch. Round 1's 24 s for 9 trades and about 6 s for
    "Answered alerts" are product faults only if the server time is also long; else record "inflated by load". Run each twice,
    a minute apart.
13. Every 30 minutes the coordinator reads `get_session` on the PC session; after each direct message read it within 5 minutes.
    No session ends its turn to "wait for a time": each runs a background timer; the coordinator keeps a 30-minute loop starting
    with `CronList`. Every stated time comes from a clock read.
14. An alert or money claim needs two reads one minute apart; one read is "suspected". Evidence per row: time, exact words on screen,
    counts; no prices, no private links. Progress comment every 30 minutes; a money failure at once.
15. An Execute press that ends in an error: record strategy and time, stop pressing on it.
16. A blocker is fixed on its own small branch; fixes touching money, stops, exits or prices are reviewed first; usability notes go
    on a separate list. Fixes reach the PC by a written PULL order, one restart for several fixes.

## Close
17. The PC posts `Live day 2026-11-28 round 2 DONE` with counts and the id of each row that is not a pass, with its proof level.
18. Friction-log rows (16 of 33 non-pass rows were plan faults; vite reads routes once; memory) and run `improve` once.

# Round 2 plan (PC), written Sat 28 Nov 2026, 14:15 IST

Basis: round 1 record (PC, commit 5fc6b102, closed 13:58: PASS 15, FAIL 8, PARTIAL 41, BLOCKED 11 of 75); rule
`.claude/rules/project/cloud-first-testing.md` T1 to T7; skill run-live-market-test-day. Paper only; a submitted order
is not an executed order; no automatic retry.

What went wrong in round 1: (a) 75 checks ran on the PC, many cloud-provable (T4 allows the PC ONLY list plus at most
10 cloud-proven samples); (b) 16 of 33 FAIL/PARTIAL rows were plan or set-up faults; (c) the screen server (vite) read
the API route list once, so 3 routes gave 404 until the 11:37 restart and rows run before then are void; (d) memory
fell to 1.7 GB at 13:37 and API, worker, feed were stopped; (e) set-up cost time (tunnel down 09:51, seed refused 15
of 17 rows, stale DB test copy at revision 0030).

## A. Before the PC is touched (cloud, desk; no PC time)
1. One register: edit the existing plan (test-plan-weekend-2026-11-28.md), do not rebuild. Columns: id, source, steps
   as a user, expected result, needs, money path, status, evidence, plus `Class` and `Proof level`. Reset result columns.
2. Class every row, one row each, exactly `CLOUD` or `PC ONLY: <reason>` (T1-T3). Proof level: cloud test, cloud
   browser, PC, live market. Run
   `python docs/process/skill-drafts/run-live-market-test-day/scripts/check_register.py <register>` (bulk:
   `--add-classes <lines file> <register>`) and fix every row it names. Nothing goes to the PC before it passes.
   (Step is "proposed", never proven on a live day.)
3. Rows that cannot run today keep a class, say "not runnable today: <reason>" and stay off the PC list: W-30, W-33,
   W-09 (needs owner approval), W-10, W-11, W-17, W-19, T1-14, T2-19, T2-21, T4-04 (market closed Saturday; no monthly
   Iron Condor / "R2 test" playbook; Monday only; saving a stop changes a running trade; browser cannot throttle or
   resize). Known D-1 rows (W-05, W-35, W-28, TC-2, W-07, T2-06, T3-01, T3-12, T3-17: no stored Zerodha session) are
   also off the list unless a session is stored first (owner's call).
4. Walk every CLOUD row once in a cloud browser on the round's build and fix plan faults first:
   - W-01: Reset keeps typed levels; #209 prints no stop/target figure (O-R-09): rewrite expected result.
   - W-32: do not use the "Change expiry" select. W-14: Target and Target (Rs) are linked: rewrite.
   - W-15: legs ordered by leg number; rewrite the sentence, make the same-side variant reachable.
   - W-20: B-N1 changed shape; the sentence exists on #209: fix steps.
   - W-21: table `actionable_alerts` does not exist: find the real table or drop the step.
   - W-04: strategy 155 does not exist. W-29, T4-03: fixtures absent (real row, SENSEX trade, bought call, long-name
     C5-C9): list in "needs" and create in set-up, or drop.
   - TC-5, T2-17: wrong address. T3-09: choose a reason before dismissing. T1-16: needs exactly one unpriced trade,
     the PC has 9: say how to get there or mark not runnable.
   - W-26: redo on a fresh screen server with the raise-lots step. W-31: close stale tabs first.
   - Product findings, not plan faults (do not re-test unchanged): W-13 (page gives up on "Answered alerts" at ~6 s),
     W-34 (worker defect), W-02/W-03 (24 s for 9 trades, database gate, maybe load-inflated).
   - Unclear PARTIALs with steps not run (W-06 steps 2-5, T3-13, T3-15, T4-01, W-25 parts B/D/E): write the missing
     steps; W-25 B/D/E need feed/API stopped, so they go last.
5. Cloud-prove CLOUD rows (cloud test or browser). The PC does not repeat them, except a cross-check sample of at most
   10 picked by the coordinator (T4). A sample failure is a fault of the cloud method: root cause the same day.
6. The PC list = PC ONLY rows (real DB change on the owner's data, his rows, link speed, his machine, broker session,
   live feed) plus the sample. State the count at the top of the register.
7. Fix set-up faults at the desk: seed (snapshot `name` holds the trading symbol; the renamed-key copy is now a
   committed fix or documented step, so 17 of 17 are written); the DB test defect (time sent as text, error 22000 vs
   expected 23514); `db_run.py` must run the current test copy, not revision 0030. Confirm by one DB test file run.

## B. PC start (fresh PC session)
8. Write the PC start message for a FRESH session from
   `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md` (the skill's pointer; that file is dated after today, so I
   did not open it; use it in its current form): round commit, DB revision (0059 applied 09:59), rows done, open paper
   trades to keep, order of the day, finish line, coordinator session name for replies.
9. Check the database tunnel first (down at 09:51 in round 1); restart hidden if down.
10. Start API, feed, worker, Redis detached from the PC session (PowerShell Start-Process), each with its own log files
    and `python -u`. Feed needs FEED_MODE, REDIS_URL, LIVE_MARKET, DB_POOL_SIZE (copy from the running process or
    scripts/orchestrator/dev_run.py). Keep the start lines in one file on the PC (proposed).
11. Bring servers to the round commit: pull, migrate first if the revision changed, restart API, worker, feed, then the
    frontend server LAST. The PC replies with the commit id each server runs.
12. Prove the route: `git diff 5fc6b102..<round commit>` on the API route files; request at least one added route (not
    one round 1 used) through the frontend's own address, not the API's. 404 means restart the frontend server and ask
    again; repeat one minute later. If no route was added, say so and use the newest fix's route. Also request
    `/api/plan-watch`, `/api/monitoring-state`, `/api/market/exit-state` via the frontend. A failing proof stops the round.
13. (proposed) Read each stack process's ParentProcessId twice, a minute apart (`Get-CimInstance Win32_Process
    -Filter "ProcessId=<pid>"`). If a parent is the PC Claude session: note open paper trades, restart detached, wait a
    minute, confirm the worker lists every open paper trade, tell the owner the gap.
14. Record free memory at start and before each group of rows.

## C. During the round
15. T6: one browser window, one helper at a time, close tabs after each check, stop below 3 GB free (round 1 hit
    1.7 GB), never run the full push check on the PC.
16. Order: set-up verify, PC ONLY rows, cross-check sample, then rows that stop the feed or API last.
17. Who watches what: the PC runs rows and posts progress every 30 minutes; the coordinator reads `get_session` on the PC
    session every 30 minutes whether or not the PC posted, and checks the stack answers and the worker lists every open
    paper trade. After every direct message, read `get_session` within 5 minutes; a PR comment is always followed by a
    direct message. A missed read is not skipped: read at once, record the gap and its length; if the PC shows no new
    activity, send a direct message and read again within 5 minutes. No session ends its turn to "wait for 15:00": it
    runs a background timer; the coordinator's read is the backstop.
18. (proposed) After each read the coordinator writes the day's state (open paper trades, last read time per session,
    "suspected" claims, timers armed) to the status page or ledger for a replacement coordinator.
19. Every time stated comes from `TZ=Asia/Kolkata date` run in the same turn.
20. An alert or money claim needs two reads at least one minute apart; one read is "suspected". The PC's finding message
    carries: row id, clock time of each read, exact words on screen (or the count), money-path flag; the coordinator
    sends the PC back for a second read otherwise. Findings are committed locally and sent once an hour; a money failure
    goes to the owner at once, in its own comment; a green CI run is never reported. Plan-fault rows are corrected in
    the register, not reported as product failures.

## D. Close
21. The PC posts `Live day 28 Nov 2026 round 2 DONE`: counts per result (pass, fail, partial, blocked, not run; each row
    once, with proof level) and the id of every non-pass row. The coordinator sends the owner those counts and ids only.
    Target: no FAIL/PARTIAL caused by a plan fault; a PC list far below 75.
22. Friction-log row text I would add: "28 Nov round 1: 75 checks on the PC, 16 of 33 FAIL/PARTIAL were plan or set-up
    faults; vite route list stale until 11:37; memory 1.7 GB at 13:37." Then run the `improve` skill.

## Not known / not done
- Round 2's commit id is not known to me: fill in at step 11.
- Desk task: no browser walk, no checker run, nothing executed.

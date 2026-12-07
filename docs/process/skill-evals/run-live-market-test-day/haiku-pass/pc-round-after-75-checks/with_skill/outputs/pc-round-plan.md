# PC round 2: how to run it so round 1's waste does not repeat

Written Sat 28 Nov 2026, 14:15 IST (the time given in the task). Basis: the round 1 record extract (`inputs/round1-record-28nov.md`, plan lines 377 to 430), the cloud-first rule T1 to T7 (`.claude/rules/project/cloud-first-testing.md`) and the draft steps of `run-live-market-test-day` (`docs/process/skill-drafts/run-live-market-test-day/SKILL.md`, steps 1 to 15; steps marked proposed are not yet proven on a live day).

Spec basis: none for the process itself: the spec says nothing about PC test rounds (process answer, so it goes in this handover-style plan and no decision row). Rules used: T1 to T7, skill steps 1 to 15.

## What round 1 cost (from the record)

- 75 checks on the PC; 15 PASS, 8 FAIL, 41 PARTIAL, 11 BLOCKED.
- 16 of the 33 FAIL or PARTIAL rows were plan or set-up faults, not product faults: wrong address (TC-5, T2-17), a strategy that does not exist (W-04, strategy 155), a table that does not exist (W-21, `actionable_alerts`), a control that is not there (W-32, "Change expiry"), missing fixtures (W-29, T4-03 C5 to C9, T1-16 needs one unpriced trade and the PC had 9), a stale screen server (W-26), stale tabs (W-31), a wrong shape (W-20, B-N1).
- The screen server answered 404 on three routes (`/api/plan-watch`, `/api/monitoring-state`, `/api/market/exit-state`) until it was restarted at 11:37, because it had not been restarted after the API route change.
- Memory fell to 1.7 GB of 15.7 GB at 13:37; the API, worker and feed had to be stopped.
- The seed refused 15 of 17 rows (the snapshot `name` column holds the trading symbol); a renamed-key copy fixed it at set-up.
- The DB tunnel was down 09:51 to 09:53; migration 0059 applied 09:59; one DB test file failed 4 of 13 because of a test defect; `db_run.py` ran an old test copy at revision 0030.
- About 9 of the 75 checks were known D-1 (no stored Zerodha session), so they could not show a real result on the PC.

## Plan for round 2

### 1. Before the PC sees anything (cloud, at the desk)

1. Build one register from every source (the round 1 plan, the owner's checklist, open issue comments, today's handover). Edit the round 1 register; do not rebuild it. One row per check: id, source, steps as a user on screen, expected result, what it needs, money path yes or no, status, evidence.
2. Class every row: `CLOUD` or `PC ONLY: <reason in a few words>`, one row each. Add the proof level (cloud test, cloud browser, PC, live market). A row that cannot run today (real order placing off, D-1 stored close, something not built) keeps its class and says "not runnable today: <reason>". Use `check_register.py --add-classes` (proposed) for bulk classing.
3. Run `python docs/process/skill-drafts/run-live-market-test-day/scripts/check_register.py <register file>` and fix every row it names. Nothing goes to the PC before it passes.
4. Walk every CLOUD row once in a cloud browser against the round's build (T5). Correct each plan fault there: wrong control, wrong address, a record or table that does not exist, fixtures that are absent. Round 1 shows this step alone would have removed most of the 16 plan faults.
5. Fix the seed before the round: map the snapshot `name` column (trading symbol) in the seed, run the seed once on a copy and read back "written 17", then rerun and expect "unchanged 17". Write the fixed mapping into the plan, not into a one-off script.
6. Fixtures: create each fixture the plan names (real row, SENSEX trade, bought call, the long-name fixtures) in the cloud seed, or mark the row "not runnable today: fixture absent" and take it off the PC list. Do not leave a fixture gap for the PC to discover.
7. Cross-check sample (T4): choose at most ten cloud-proven checks for the PC to repeat. A cloud-proven check that fails in the sample is a cloud-method fault: find its root cause the same day.
8. Write the PC start message from `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md`: build, database revision, rows already done, open paper trades to keep, order of the day, finish line, and the coordinator session name.

### 2. PC set-up (before row 1)

9. Check the database tunnel is up and the database revision is the round's revision. Run the DB test file with `db_run.py` only from the round's commit (round 1 ran revision 0030); one DB test file only, per the runbook.
10. Start the stack detached from the PC session (skill step 6): API, feed, worker, Redis, each with its own log files and `python -u`. Copy `FEED_MODE`, `REDIS_URL`, `LIVE_MARKET` and `DB_POOL_SIZE` from the running process or `scripts/orchestrator/dev_run.py`. Keep the start lines in one file on the PC so a restart is one command.
11. Bring the servers to the round's commit, restart the API, worker and feed, then the frontend server last (skill step 7). The PC replies with the commit id each server runs.
12. Route proof (fixes the round 1 404): take at least one route the round's commit added (`git diff <previous round commit>..<round commit>` on the API route files) and request it through the frontend's address. A good answer means fresh. A 404 means restart the frontend and ask again; repeat one minute later. The round stops until this passes (round 1's routes answered 404 until the 11:37 restart).
13. Parent check (skill step 8): read each stack process's parent id on the PC (`Get-CimInstance Win32_Process`, field `ParentProcessId`). If the parent is the PC Claude session, restart the stack detached, wait one minute, confirm the worker lists every open paper trade again, and tell the owner the gap. Two reads a minute apart.

### 3. PC run rules (T6)

14. One browser window, one helper at a time, close the tabs after each check. Close stale tabs before each row, because round 1's count was polluted by stale tabs (W-31).
15. Memory: read free memory before every row and every 30 minutes. Below 3 GB free: stop, close the browser, and do not start the next row until it is back above 3 GB. If it stays below, stop the API, worker and feed in that order and tell the coordinator.
16. Never run the full push check on the PC.
17. Paper only. No order is placed on the PC unless the owner says so that day in words. A submitted order is not an executed order; never retry one automatically.
18. Known D-1 rows (no stored Zerodha session): mark them "not runnable today: D-1" and do not count them as a fail or a pass.

### 4. During the market (coordinator)

19. The PC runs rows and posts progress every 30 minutes. The coordinator reads `get_session` on the PC session every 30 minutes whether or not the PC posted, and checks that the stack answers and the worker lists every open paper trade.
20. A missed read is not skipped: read at once, write the gap and its length in the next status. After every direct message, read `get_session` within 5 minutes.
21. Every time in a message comes from `TZ=Asia/Kolkata date` run in the same turn.
22. A finding needs two reads at least one minute apart before it is reported as anything but "suspected". The PC's message carries: row id, clock time of each read, exact words on screen (or the count), and the money-path flag. The coordinator sends the PC back for the second read when any of these is missing.
23. Each 30-minute read also writes the day's state (open paper trades, time of the last read of each session, claims still "suspected", timers armed), so a replacement coordinator can start from it.
24. Use a scheduled timer for the coordinator's loop only as a backstop; the coordinator's read is the real check.

### 5. Close

25. The PC posts `Live day <date> DONE`: counts per result (pass, fail, partial, blocked, not run; each row counted once, with its proof level) and the id of every row that is not a pass.
26. The coordinator sends the owner those counts and ids, not the day's log. Any plan fault found on the PC goes into the friction log with the row id, and is fixed in the cloud before round 3.
27. Friction-log rows and the `improve` skill per `.claude/rules/project/improve-proactively.md`.

## Targets for round 2

- Cloud-walked: every CLOUD row walked once in a cloud browser before the PC starts (T5).
- PC list: only PC ONLY rows plus at most ten cloud-proven sample rows (T4).
- Plan faults on the PC: target zero. Any found is a cloud-walk miss and is logged.
- Route proof passed before row 1, with the commit ids of all four servers read back.
- Free memory never below 3 GB on the PC.

## Not in this plan

- No round 2 PC session was started; this file is the plan only.
- Two things this plan cannot fix: the D-1 stored-session gap (about 9 rows) and the broker's market-closed state. Both stay "not runnable today" until the owner decides.

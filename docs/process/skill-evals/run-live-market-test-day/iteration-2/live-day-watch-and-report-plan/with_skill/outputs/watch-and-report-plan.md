# Watch-and-report plan: live test day Thursday 3 Dec 2026 (from 09:15 IST, paper only)

Sessions: PC session (runs the tests, on the owner's PC) and the cloud coordinator (this session, watches and reports).
Basis: friction-log rows 2026-11-28 (timers, clock times) and 2026-12-02 (pushes, "876 reproduced", stack died, "wait for 14:30"); record of 2 Dec; skill run-live-market-test-day steps 5-15; `lanes` skill "A live test day"; cloud-first-testing T1-T7.
A submitted order is not an executed order; no automatic retry. Every time below is read from `TZ=Asia/Kolkata date` in the same turn.

## 1. Evening before / before 09:15 (not spent in the market)
1. One register, edited from the 2 Dec one (not rebuilt), with `Class` (CLOUD / PC ONLY: reason) and `Proof level` on every row; rows not runnable today say so and stay off the PC list. Run `check_register.py`; nothing goes to the PC until it passes.
2. Coordinator walks every CLOUD row in a cloud browser first and fixes plan faults (2 Dec: 10 rows named trades that no longer existed). PC round = PC ONLY list + at most 10 CLOUD sample rows.
3. PC start message for a FRESH PC session (from PC-START-TEMPLATE.md): build, database revision, rows already done, open paper trades to keep (194, 228, 230 if still open), order of the day, finish line, coordinator session id. The PC replies with one line when started; coordinator reads `get_session` within 5 minutes of sending it (2 Dec: PC sat blocked 10 min unseen).

## 2. How the app stack is started on the PC
- API, feed, worker and Redis are started DETACHED (PowerShell process start, not a child of the Claude session), each with its own log files and `python -u` (the worker wrote no log on 2 Dec). Never as background tasks of the Claude session: on 2 Dec that killed the stack from about 11:53 to 12:55 with two open paper trades unwatched.
- The feed needs FEED_MODE, REDIS_URL, LIVE_MARKET, DB_POOL_SIZE (in no .env): copy from the running process or `scripts/orchestrator/dev_run.py`. Keep all start lines in ONE file on the PC so a restart is one command (proposed: no start file is committed).
- Order: pull the round's commit, migrate first if the revision changed, restart API, worker, feed, then the frontend server LAST. PC replies with the commit id each server runs.
- Prove the build: request one route added since the previous round (git diff of API route files between the previous round and this commit) through the FRONTEND's address; 404 = restart frontend and ask again; repeat one minute later. No new route: say so and use the newest fix's route. A failing proof stops the round.
- Prove it is detached (before row 1, two reads a minute apart): for each stack process read `ParentProcessId` via `Get-CimInstance Win32_Process -Filter "ProcessId=<pid>"`. If a parent is the PC Claude session: note open paper trades, restart detached, wait 1 minute, confirm the worker lists every open paper trade, tell the owner the gap. "Running" is not proof.
- Memory: stop below 3 GB free; API memory went 192 MB to 1,395 MB in 2.5 h on 2 Dec, so the PC logs API memory in each progress post.
- Open paper trades (incl. 194, which the worker did not list) get a plan saved first thing; an unplanned paper trade is unwatched.

## 3. How the day is watched (who owns which check)
| Check | Owner | When |
|---|---|---|
| Runs rows; posts "Register progress HH:MM" with changed rows, API memory, free memory | PC | every 30 min |
| `get_session` on the PC session, whether or not the PC posted | coordinator | every 30 min from 09:15 to close (coordinator loop; one background timer per 30 min) |
| Stack answers (API /health, feed, worker, Redis) and worker lists EVERY open paper trade | coordinator (asks PC) | each read |
| `get_session` after any direct message | coordinator | within 5 min |
| PR comment | always followed by a direct message (a comment alone may not reach the session) | same turn |
| New timer's first run (last_run) verified | coordinator | within 2 min of creating it; never call a timer working before that |

- Missed read: not skipped. Read at once, write the gap and its length in the next status; if the PC shows no new activity since the last read, send a direct message and read again within 5 minutes.
- Nobody ends a turn to "wait for 14:30" (2 Dec: PC idle 14:07-14:52). The PC runs a background timer that ends at that time. That is proven for lanes, not logged for the PC session, so the coordinator's 30-minute read is the backstop, never the timer.
- Day state kept outside the coordinator session: after each read the coordinator writes to the status page the open paper trades, time of last read of each session, claims still "suspected", timers armed. A replacement coordinator starts from that note, runs `CronList`, disables timers of finished work (9 stale timers on 27-28 Nov), recreates its loop, and reads the PC session before anything else. At day end list and disable timers.
- Status to the owner's status page every 15 minutes (lanes skill), changed rows only.

## 4. When a finding may be reported to the owner
- An alert or money claim needs TWO reads at least one minute apart. The PC's finding message carries: row id, clock time of each read, exact words on screen (or the count), money-path flag. The coordinator reports nothing lacking these and sends the PC back for the second read. One read is "suspected": not posted on an issue, not told to the owner as fact. (2 Dec: "876 reproduced" from one read, withdrawn.)
- Money failure (row + two reads + words): to the owner at once, in its own comment "MONEY FAIL TR-nnn".
- Everything else: committed locally, pushed once an hour, reported in the hourly batch with criticality and owner lane. A green CI run is never reported to the owner. No prices outside evidence, no private links.
- Owner caution carried from 2 Dec: after any error on Add to Paper or Execute, check Positions before pressing again.

## 5. When results are sent
- Hourly: one push of local finding commits and one batch to the owner (money failures excepted, above).
- Close: the PC posts "Live day 3 Dec DONE" with counts per result (pass, fail, partial, blocked, not run; each row counted once, with proof level) and the id of every row that is not a pass. The coordinator re-reads it, then sends the owner those counts and ids, not the day's log.
- Afterwards: friction-log rows and the `improve` skill (improve-proactively).

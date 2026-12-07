# Watch-and-report plan: live market test day, Thursday 3 Dec 2026 (paper only, from 09:15 IST)

Two sessions: the PC session runs the test rows on the owner's machine; the coordinator session (cloud) watches,
reads, and reports. Paper only, unless the owner says otherwise in words that day. A submitted order is not an
executed order; nothing is retried automatically.

Spec basis: the live-day steps of `run-live-market-test-day` (skill draft, steps 1 to 16), `cloud-first-testing.md`
(T1 to T7), `improve-proactively.md`, and the friction-log rows dated 28 Nov and 2 Dec 2026 (the two days' failures
set the rules below). No product decision is made here; see section 6.

All times in messages, comments and reports come from `TZ=Asia/Kolkata date` run in the same turn. Estimated times
have been off by 3 to 9 minutes (friction row, 28 Nov).

## 1. Before the open (Wednesday 2 Dec evening and Thursday before 09:15)

1. Build one test register from every source: the last plan, the owner's checklist, the open issue comments, and the
   2 Dec record. Edit the existing register; do not rebuild it. Columns: id (`TR-###`), source, steps as a user on
   screen, expected result, what it needs, money path (yes/no), status, evidence.
2. Class every row `CLOUD` or `PC ONLY: <reason>` (written exactly so, one row each). Add the proof level (cloud test,
   cloud browser, PC, live market). Rows that cannot run Thursday keep a class and say `not runnable today: <reason>`.
   Per T2 and T3, anything a cloud test or cloud browser can prove is CLOUD and is not repeated on the PC.
3. Run the checker before anything goes to the PC:
   `python docs/process/skill-drafts/run-live-market-test-day/scripts/check_register.py <register file>`.
   Classes for many rows go in as `TR-001<TAB>CLOUD`, then `check_register.py --add-classes <file> <register file>`.
   Fix every row the checker names. Nothing is sent to the PC while it fails.
4. Walk every CLOUD row once in a cloud browser against the build (T5). Correct plan faults (wrong control, address,
   or a record that does not exist) at the desk. On 2 Dec, 16 of the 33 fail or partial rows in the 28 Nov round were
   plan faults; that cost is avoided only if this walk happens.
5. Write the PC start message for a FRESH PC session from `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md`:
   build, database revision, rows already done, open paper trades to keep (on 2 Dec: 228, 230 and 231 were open at
   close), order of the day, finish line. Name the coordinator session so the PC can reply.
6. Read the PC's open paper trades and the start lines for the stack. No start file is committed.

## 2. Starting the app stack on the PC

Spec basis: skill steps 6 to 8. The 2 Dec outage (about 11:53 to 12:55) happened because the stack ran as background
children of the PC Claude session; the session's run ended and the stack died with it.

1. Start API, worker, feed and Redis detached from the PC session: PowerShell `Start-Process`, each with its own log
   file, and `python -u`. Keep the start lines in one file on the PC so a restart is one command.
2. The feed needs `FEED_MODE`, `REDIS_URL`, `LIVE_MARKET` and `DB_POOL_SIZE`. They are in no `.env`. Copy their values
   from the running process or from `scripts/orchestrator/dev_run.py` (not checked for this plan; the first restart
   on 2 Dec failed for this reason).
3. Bring the servers to the round's commit: pull the commit, restart the API, worker and feed (migrate first if the
   database revision changed), and restart the frontend server last. The PC replies with the commit id each server
   runs.
4. Prove the new route. List the routes the round's commit added with `git diff <previous round commit>..<round
   commit>` on the API route files. Request at least one added route through the frontend's address, not the API's.
   A 404 means restart the frontend and ask again; repeat one minute later. If the diff adds no route, say so and use
   the newest fix's route. A failed proof stops the round.
5. Before row 1, read each stack process's parent id on the PC (`Get-CimInstance Win32_Process -Filter
   "ProcessId=<pid>"`, field `ParentProcessId`). If a parent is the PC Claude session, the stack is not safe: note the
   open paper trades, restart detached, wait one minute, confirm the worker lists every open paper trade, and tell the
   owner the gap. Take two reads one minute apart.
6. Record the API process memory (working set in MB) at start and at every 30-minute read. On 2 Dec it grew from 192
   MB at 09:25 to 1,395 MB at 11:52, and the slow-server findings after 14:00 may share that cause. The alarm level is
   not set in any source; the owner sets it (section 6).

## 3. Watching the day

Spec basis: skill step 9 and 10; friction rows 37, 93 and 94 (2 Dec and 28 Nov).

1. The PC runs rows and posts progress every 30 minutes.
2. The coordinator reads `get_session` on the PC session every 30 minutes, whether or not the PC posted. At each read it
   checks that the stack answers, that the worker lists every open paper trade, and the API memory figure.
3. Timers: the coordinator runs one background timer per 30 minutes during market hours (09:15 to 15:30). A timer's
   first run is checked by its `last_run` status within 2 minutes of creation; the coordinator never reports a timer as
   working before that check. No session ends its turn to "wait for a time"; a background timer that wakes it is used.
4. After every direct message, the coordinator reads `get_session` within 5 minutes. A PR comment is always followed by
   a direct message, because a comment alone may not reach the session.
5. A missed read is not skipped. The coordinator reads at once, writes the gap and its length into the next status, and
   if the PC shows no new activity since the last read, it sends a direct message and reads again within 5 minutes.
6. At each read the coordinator writes a state note: open paper trades, time of the last read of each session, claims
   still marked "suspected", and timers armed. A replacement coordinator starts from that note, lists its timers
   (`CronList`), disables timers for finished work, re-creates its loop, and reads the PC session first.
7. At each handover, list all timers and disable the finished ones (on 28 Nov nine stale one-off timers stayed armed).

## 4. When a finding may be reported to the owner

Spec basis: skill step 13 and 14; `cloud-first-testing.md`; evidence rule E4 (another agent's report is a claim until
the artifact is re-read); friction rows 89, 92 and 93 (2 Dec).

1. An alert or money claim needs two reads at least one minute apart before it is reported or posted. One read is
   reported as "suspected", never as a fact. The 2 Dec case: a single read of an alert was reported as a reproduced
   issue, and withdrawn about 8 minutes later.
2. Every finding the coordinator reports carries: the row id, the clock time of each read, the exact words on screen
   (or the count), and the money-path flag. If any of these is missing, the coordinator sends the PC back for the second
   read and reports nothing yet.
3. Money-path failures (a stop, alert, exit, P&L figure or confirmation that is wrong on a live trade) are reported to
   the owner at once, in their own comment, once the two reads are in.
4. Other findings: committed locally and pushed once an hour, as one batch. No push per finding (on 2 Dec, seven
   docs-only pushes each ran full CI on PR 722 and woke the coordinator).
5. A green CI run is never reported to the owner.
6. P&L differences between screens during a moving market are not a money claim by themselves. A difference is
   reported only after a frozen-price read (legs stamped at one time, all screens read after that). On 2 Dec the morning
   gaps of Rs 126 to Rs 317 were prices moving between reads; the frozen read at 15:36 agreed to the paisa.
7. A status "not live" or "no price" shown to a user during a slow server is a finding, with the timing of the slow
   calls recorded alongside it.

## 5. When results are sent

Spec basis: skill steps 15 and 16; friction row 89.

1. During the day: the PC posts progress every 30 minutes. The coordinator sends the owner only what section 4 allows.
2. At the close, the PC posts `Live day 2026-12-03 DONE`: counts per result (pass, fail, partial, blocked, not run),
   each row counted once with its proof level, and the id of every row that is not a pass.
3. The coordinator sends the owner those counts and ids. It does not send the day's log; the log is linked from the
   issue or the status note.
4. After close, the coordinator re-reads any frozen-price or after-close P&L check and reports it before the counts are
   sent, because some rows (for example 228, 230 and 231 on 2 Dec) need the after-close read to decide.
5. Friction-log rows and the `improve` skill are run after the close, per `improve-proactively.md`. Each repeated
   sequence gets a log row and a drafted fix; the owner approves each skill.

## 6. Owner decisions (not decided here)

These came up on 2 Dec and are business or product calls. The plan does not settle them. Each goes to the owner as a
question with a `Business call:` line and a `Spec basis:` line. If two owner rules clash, the item stops and the question
is asked (`conflicting-business-requirements.md`); no one picks the newer rule.

1. Leg stops raise an Information row only, never an Active alert or the bell. The 2 Dec record marks this as "open for
   the owner (design)".
2. The arming-time sentence "If this stop fires, max loss becomes Rs X" was not checked on 2 Dec.
3. The alert-memory level for the API (section 2, step 6) and whether the day stops at a set level.
4. Whether a missing Zerodha connection on the Home screen (2 Dec, 14:56) is a finding to fix before the next day.

## 7. What this plan does not cover

- It does not check the PC's own memory (T6 limits: one browser window, stop below 3 GB free).
- It does not read `scripts/orchestrator/dev_run.py`; the four environment values are to be copied from there or from
  the running process, and this has not been verified.
- It does not start the stack, place an order or post anything. Those happen on Thursday, not in this plan.

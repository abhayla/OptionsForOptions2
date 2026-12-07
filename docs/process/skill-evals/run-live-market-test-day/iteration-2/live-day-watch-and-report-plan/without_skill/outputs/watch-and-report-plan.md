# Watch-and-report plan, live market test day Thu 3 Dec 2026 (paper only, from 09:15 IST)

Written by the cloud coordinator on the evening of Wed 2 Dec. Based on the 2 Dec day record and friction rows 37, 38, 39, 44, 89, 92, 93, 94, the runbook (supervise_worker, line 196-198) and the 2 Dec PC start template. Rules cited: cloud-first-testing T1-T7, evidence-and-proof E4, run-discipline E1/E2.

Spec basis: ADR-016/017 (submitted is not executed), ADR-008 (one P&L engine), ADR-330 (no-answer sentence); none of them is changed by this plan. This plan is process only. No spec change.

## 0. What went wrong on 2 Dec that this plan prevents
| 2 Dec event | Rule below |
|---|---|
| App stack died with the PC Claude run (11:53-12:55, 1 hour lost, 2 open trades unwatched) | Section 1 |
| PC session ended a turn to "wait for 14:30", idle 45 min | Section 2, rule W3 |
| Coordinator missed both (found at 12:27 and 14:52) | Section 2, W1 |
| About 7 docs-only pushes by 10:45, each a full CI run and a wake-up; each CI result sent to the owner | Section 3 |
| "Issue 876 reproduced" sent from ONE read, withdrawn 8 minutes later (also M2, M5, M4 later withdrawn) | Section 3, R2 |
| Scheduled timers at the coordinator were refused on 27 Nov; stale timers re-armed (rows 37, 38) | Section 2, W4 |
| Times stated by estimate, 3 to 9 min off (row 44) | W5 |

## 1. Starting the app stack on the PC (before 09:00)
Owner of this step: the PC session. The coordinator confirms it.

1. The start is a file in the repo (one script, written today, reviewed by the coordinator before tonight ends). It must: start Redis, the feed, the API and the worker each DETACHED (Windows `Start-Process`, or a Windows service), never as a child of the Claude session or of a background task of its run.
2. Each process gets its own log file with unbuffered output (`python -u`, or `PYTHONUNBUFFERED=1`), so worker lines exist (on 2 Dec worker output was buffered to empty files and went to a console window).
3. The worker runs under `python scripts/orchestrator/supervise_worker.py` (restarts on death, backoff 1 to 60 s, gives up after 5 restarts in 10 min so the heartbeat reads "stopped"), started detached. To stop it: `taskkill /PID <pid> /T /F` (the /T is needed, runbook line 198).
4. The environment the stack needs is written INTO the start file: FEED_MODE, REDIS_URL, LIVE_MARKET, DB_POOL_SIZE plus the project `.env` keys (on 2 Dec these were in no .env and the first restart failed). The database is `ofo_dev` through `dev_run.py` or the test database the owner names; never print a secret.
5. Proof the stack survives: before 09:00 the PC session ends one full turn (and, if possible, the coordinator reads get_session showing it idle) and the four processes are still alive (PID list, `/health` answers, worker heartbeat "active", worker lists the open trades). Only then are rows started. If this fails, no row runs; the coordinator is told by send_message.
6. Memory: API was 192 MB at 09:25 and 1,395 MB at 11:52 on 2 Dec (suspected leak). Record API memory at start and every 30 min in the progress comment; restart the API detached (one minute wait, worker lists trades again) if it passes 1 GB and tell the coordinator. Stop below 3 GB free on the PC (T6).
7. Carry-over trades: 228, 230 (no plan) and 194 (unwatched since 27 Nov) are open. Before the first row, each open paper trade gets a plan saved or is noted "unwatched by design", and the worker is read to list it (about 30 to 70 s after save). A paper trade with no plan is not watched.
8. Cloud first (T1-T4): each register row is classed CLOUD or PC ONLY before 09:15. The PC runs the PC ONLY list (live feed, real stop firing, stack stops, link speed, Zerodha link state) plus at most 10 cloud-proven cross-check rows. Wording rows (TR-075, TR-022, TR-031 and similar) go to the cloud, not the PC.
9. The PC session posts one line to the coordinator by send_message when the stack is up and rows start.

## 2. How the day is watched
Clock: every time written or stated by either session comes from `TZ=Asia/Kolkata date` run in the same turn (W5).

- W1 Coordinator heartbeat: during 09:15-15:45, one background timer per 30 minutes (started inside the coordinator's own run, not a scheduled trigger). On each tick the coordinator reads get_session of the PC session and a `/health` result in the PC's last progress comment. Evidence for "alive": a session state with activity in the last 30 minutes AND a "Register progress HH:MM" comment not older than 35 minutes. Else: send_message to the PC session at once; if no reply in 5 minutes, tell the owner (stack or session down, number of open trades unwatched).
- W2 PC progress: a "Register progress HH:MM" comment every 30 minutes: rows done, non-passes, API memory, worker lists open trades (yes/no), stack processes alive (yes/no).
- W3 PC never ends a turn to wait for a time. For any wait (a stop window, 15:30 frozen read, a restart minute), it runs a background timer that wakes it. Windows planned: stop API/feed rows 13:30-14:00 (not at 12:30), frozen-price read 15:31-15:45 on all open trades and all P&L surfaces, close-out 15:45.
- W4 Timers: a new timer's first run is verified (last_run status) within 2 minutes and is not called working before that. If timers at the coordinator are refused again, fall back to the in-session 30-minute loop (owner starts it), and say so in the first progress line. At end of day, list timers and disable the finished ones (stale re-armed timers were a near miss). No claim "timer works" without that read.
- W5 Honest clocks: see above.
- W6 Stack watch by the PC between rows: before every row, check processes alive and worker lists the trade under test; after any send_message wait, check again. If anything is down: restart detached from the start file, one comment, then continue; the coordinator logs the gap start/end times from the log files.
- W7 Evidence: row id, time, exact screen words, counts, and for money rows two reads one minute apart (R2). Worker log lines are captured from the log files (they exist now).
- W8 Pre-set watches the coordinator carries from 2 Dec: issue 876 (27 Nov shape, plan newer than trade; mechanism "alert_already_open" to check for strategy 207), M2 bell/pop-up on a leg stop, F-a Add to Paper no-answer (4 of 4 presses on 2 Dec: after ANY error on Add to Paper or Execute, check Positions before pressing again), TR-049 API slowness (260 "not live" answers), Option Chain "connecting", Zerodha link state, TR-052 plan watch speed.

## 3. When a finding may be reported to the owner
Two classes, with different rules. Money path = an order, a stop, a P&L number, an alert about a position, or protection shown wrongly.

- R1 Findings are written locally first (commit on the fix branch, no push). Nothing is pushed per finding.
- R2 An alert or money claim needs TWO reads one minute apart (single read: label it "suspected" in the notes; never "reproduced", "confirmed" or "FAIL" in a message to the owner or on a public issue). A P&L difference across screens is only a finding after the frozen-price read (the 2 Dec M4 gap was moving prices).
- R3 Report at once to the owner (one short message, plain words, evidence rows, the two reads, the time):
  a. a CONFIRMED money fail (two reads) that loses or hides an order or a stop (example class: orders stored while the screen says "Nothing was changed", a stop that did not act, a position unwatched while the screen says watched);
  b. the stack or the PC session down for more than 5 minutes with an open trade (the coordinator reports this as soon as W1 finds it);
  c. anything where the owner must decide before the next row (like his 09:45 caution on 2 Dec).
- R4 Everything else goes into the hourly digest (R5), never into a separate message: wording fails, screen-only PARTIALs, speed numbers, passes, oddities, test-data faults.
- R5 Hourly push and digest: at most one push per hour (on the hour, 10:00, 11:00 ... 15:00) of the locally committed findings to PR 722 or the fix branch, one comment per hour. A single push means one CI run. The coordinator never reports a green CI to the owner. A red CI is reported only if it touches money code or blocks the push; docs-only pushes should be skipped by CI (long-term fix; until then, keep hourly).
- R6 A money fail the owner has to know already goes in R3, and its push still waits for the hourly slot; only the message is immediate.
- R7 Withdrawals: if a finding is withdrawn (like 876, M4, M5 on 2 Dec), the correction is one line in the next digest plus the same line where it was posted; never leave a withdrawn claim standing.
- R8 The coordinator does not reply to every PC comment. It replies when a decision is asked or a row is blocked.

## 4. When results are sent
1. Hourly digest to the owner (R5): rows done / passed / non-pass IDs / open money suspects, stack status, API memory. Three to six lines.
2. 13:15: one status line for the stop-window rows (API/feed stops 13:30-14:00).
3. 15:31-15:45: frozen-price read of all P&L surfaces for every open trade (Home, Positions, builder, P&L Table, My Strategies, strategy page), once each, with times; Home total vs Positions total.
4. 15:45: PC posts "Live day 3 Dec DONE": counts (pass / fail / partial / not run) and the ID of every non-pass, plus rows still needing the market (Thursday leftovers from 2 Dec: TR-033, 061, 064, 066, 084, 020 live steps, Option Chain).
5. By 16:30: the coordinator re-reads that artifact (comments, files; not just the report, per E4) and sends the owner ONE end-of-day report: table `| Claim | Evidence |`, the list of confirmed money fails with two reads each, the withdrawn claims, the stack gap log (start/end of any outage), the open owner decisions (design questions such as "leg stops raise Information only, no Active row or bell"), the fix-list order (F-a first).
6. End-of-day clean up: list and disable finished timers; record friction-log rows for any workaround used or any repeat (I1), and open `harvest`/`deferred` issues for defects outside the item's list.
7. Close: the pushed branch carries all findings (final push after the report), then the status page is updated once.

## 5. If something fails
- Stack down: restart detached from the start file, one comment, resume; gap logged.
- PC session gone: coordinator tells the owner at once (R3b); open trades have no watcher until restored.
- Coordinator timers refused: in-session 30-minute loop (owner starts it).
- Owner away: nothing waits for an answer; decisions go to the dated owner-questions file with a recommendation.

## 6. What I could not verify from the desk
- Whether the start file exists in the repo; I did not find a script for the stack start other than `supervise_worker.py` (worker only). The plan therefore asks for it to be written tonight.
- The task's exact time of day on 2 Dec; I treated the evening as the time.

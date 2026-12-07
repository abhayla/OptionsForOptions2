# Sweep, Sunday 29 Nov 2026, 16:30 IST (desk task: nothing sent, nothing started, nothing pushed)

The master plan I was given is 16 h 45 min old (written Sat 23:45 IST). The repo shows it is stale: after it came
wave 3 (build 3f0c90a00, CI failure found 10:11), a freeze review round 2 (build e2ab69bc0, about 13:00), lane F1c
(it exists although the plan said "no new work"), ADR-330 (74) at 10:18, (75) and (76) at about 13:00, and a CI infra
failure at 14:44 (friction log). So every lane state below is "last known, NOT looked at today". I state no lane's
status in the owner message that I have not read this minute. Times in the table are the plan's, not facts.

## Order of the sweep (skill: coordinate-parallel-sessions, "Every sweep, in order")
| # | What I look at | Call / command | What I do now, depending on the answer |
|---|---|---|---|
| 0 | My own loop job (a restart kills it silently; no sweep ran 19:47 to 23:44 on 28 Nov, gaps of 80, 64, 180 min today) | `CronList` | Job ca440406 (minutes 17 and 47) missing: re-create it, tell the owner in one line. Present: carry on. This sweep is at 16:30, the job fires at :17/:47, so it is running by hand or late: find out why. |
| 1 | My own size | `get_session` with no id, read `context_usage.used_tokens` (once an hour) | Above 300,000: unasked, one Sonnet helper writes the start file (at most 250 lines); start the new coordinator at a quiet point, not mid-wave or mid-freeze. Below: nothing. |
| 2 | Branch heads and commit times | `git fetch --prune` / `git ls-remote` of all heads; read commit times, not lane clocks (F3 wrote 23:20 at 22:40). This checkout has no remote, so I cannot run it here. | Build head and last-wave status; each lane's last push time. A lane is called silent only after its commit time AND its last message were read. |
| 3 | **PC session session_01QaT8YGvTk8cS2G7qtuoCeb (not a child lane: no branch, speaks only through PR 722 comments)** | `get_session session_01QaT8YGvTk8cS2G7qtuoCeb` FIRST, before any lane | It holds work: PC round 3 (PC ONLY list) was due 12:00 "if CI is green". Its round 2 finished 22:50 Sat and its PR watch stopped on low memory earlier (known case). If idle, or no sign of life after a PR comment: send ONE direct message now with its next step (text below). A PR comment is not delivery. The plan has no ledger row for it past 23:45; that row is past its verify time, so I check its state this sweep, not "carry". |
| 4 | Build lane (Z3's replacement Z4; session id NOT in my table: look it up, do not guess) | `get_session <Z4 id>`; last event or message; head vs pull 881 | Idle with a decision waiting: send the decision now (an owner decision goes to EVERY lane that waits on it, same step; the build lane sat idle about 3 h at 05:30 and 50 min at 11:31 today). Freeze was due by 10:00 and has slipped. Name the real freeze commit (candidate e2ab69bc0 or later) only after reading CI on pull 881. |
| 5 | Pull 881 CI | read the runs on the last push | Red job goes the same sweep to the lane that owns the file (money path = MUST). The 14:44 browser-job infra failure (runner apt mirror, no test ran): re-run that job ONCE through the Actions API if not already done; a second failure goes to the owner. The server job takes 80 min: a push after about 15:10 has no CI result before 17:30. |
| 6 | Lane F1c (branch fix/r3-positions-stale-1129) | `get_session <F1c id>` (id not in my table) | Its review findings 1 and 2 were settled by ADR-330 (75), (76) at 12:59/13:02. Check it got both and acknowledged them (an instruction counts only once the lane's next line acknowledges it). If not, send both now. |
| 7 | Every other working lane in the 23:06 table: B1b, B2, B3, F2, F3, T, W2, W3, X2, R1, R2, CC | `get_session` on each OPEN lane only (never the full list); last push time from step 2 | One row per lane in the sweep file. Under the wind-down order each finishes what it holds and closes. B3, T, W3 were not heard by message (device trust): read origin STATUS lines; do not call them stalled from silence alone. |
| 8 | Finished lanes to archive in THIS sweep | `git ls-remote` final commit on origin; `get_session` unpushed_work false (or RESULTS names what was left); SAFE TO CLOSE seen; not-done list recorded; no question outstanding | Plan lists closed: RA, FJ, TG, Z2, FD5, FE4, RA2 (940fb2240), FJ2 (d93fce449), TG2, F1b (1dc16d39f). The plan holds NO session ids for them: look each up once before `archive_session`; never guess. Do NOT archive: a lane with unfinished work, the build lane before freeze and pull order are done, a device-bound lane (owner does that). Tell the owner which were archived. |
| 9 | Board and ledger | Work Board (lane-tasks.json, gen_lane_tasks.py) | Every open item must name a live lane; items under a closed lane with no successor are written "found, not assigned" (wind-down). Republish if a status changed. Recount burn-down: MUST open / proven on the build / net; all items open / proven / added (last known: 31 MUST open, 8 proven; 118 tasks at 23:44). |
| 10 | Monday readiness | the files the plan names | Still PENDING at 23:45 and not in this checkout: the Monday 09:15 checklist (who watches which log line in the first 15 min; Execute door; issue 876; real-same-screens decision), and the pull order naming each migration for the LIVE database (the db_run.py line aimed at the test database must not appear in it), rehearsed on a copy. Migration chain 0062/0063/0064 (+0065 only if R1/R2 entered). P0-only window 16:00 to 19:00 is open now. No pull and no migration Monday morning. |

## Message to send NOW to the PC (direct message to session_01QaT8YGvTk8cS2G7qtuoCeb, if step 3 shows it idle or unchanged)
"Coordinator, 16:30 IST Sunday. Please run PC round 3 now on build <commit read from origin and CI at this sweep;
candidate e2ab69bc0 or later>: the PC ONLY list (round 3 page by X2, results on PR 722). Set-up first: backup,
migrations 0062, 0063, 0064, restart, free-memory check; stop the round 2 app if still up. Reply in this chat with ONE
line when you start and one STATUS line per finished block. If memory is low, close browsers (owner approved this on
28 Nov) and say so."
Then the same text as a PR 722 comment, as record only. At the 17:00 sweep I must see its state change or its reply;
no sign by then means not delivered and the owner is told.

## Message to the owner (phone, plain words, bad news first)
Sunday 16:30 IST. I have not yet read the live state of any lane; "last known" below means the Saturday 23:45 plan or
today's records in the repo.

Bad news first:
1. The plan I woke to is 17 hours old and its times slipped: wave 2 (01:45), the last code wave (05:30) and the
   freeze (10:00) did not happen as written. The repo shows a third wave and a second freeze review today, so I am not
   naming a freeze commit until I read CI.
2. The PC is the actor I trust least right now. Round 3 was due at 12:00. Last time its watch stopped and it sat idle
   about 4 hours until I wrote to it directly. I am checking it and sending a direct message now, not a comment on
   the pull request.
3. The build lane and lane F1c each sat idle today while a decision of yours waited (3 hours, then 50 minutes). I am
   checking both have your two 13:00 answers about the Positions page.
4. The browser tests in CI failed at 14:44 on the runner's software mirror, not on a test. I re-run it once.
5. Cloud lanes lack the Python package lupa, so six tests fail and a lane's check is blocked. I need your yes to add it
   to the cloud set-up script (outside the repo).

Count (last known 23:44 Saturday; today's numbers replace these in the next report): money-path items open 31, proven
on the build 8; all items open 77, proven 10; 16 found, not assigned.

I do without asking: re-check my loop, read every open lane, message idle ones, archive finished ones and tell you
which, update the plan. Stops for you: the lupa change; any question on what the product says (14 are in the questions
file); merging into main (after Monday).

Monday 09:15 is 16 h 45 min away and the 16:00 to 19:00 fixes-only window is open now. I cannot find the Monday
checklist or the live pull order written anywhere I can read; I will give each a named lane today. Next report 17:00.

## Not done in this desk run
CronList, get_session on the PC, Z4, F1c and each lane, git ls-remote, the CI read, archive_session and every message
above: none made or sent. Session ids of Z4, F1c and the closed lanes are not in the plan; they must be looked up, not
guessed.

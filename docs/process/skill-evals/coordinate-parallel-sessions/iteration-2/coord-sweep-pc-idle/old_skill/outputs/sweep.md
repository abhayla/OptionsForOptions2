# Sweep, Sunday 29 Nov 2026, 16:30 IST (desk task: nothing started, nothing pushed)

Basis: the master plan copy written Sat 23:44 IST (about 17 hours old; its log ends at 23:44) and the lanes skill. I
cannot read any live state in this desk task, so each "look at" cell is what I will read, not a finding. The plan's own
clock for today: freeze by 10:00, PC round 3 at 12:00, P0-only fixes 16:00 to 19:00, live market Mon 09:15.

## Bad news first
1. The PC (session_01QaT8YGvTk8cS2G7qtuoCeb) is the actor most likely idle. It holds PC round 3 (due 12:00, 4.5 h ago)
   and speaks only through PR 722 comments, which are not delivery (skill rule 27; the 29 Nov case: idle about 4 h). It
   is not a child lane, so neither branch heads nor a child listing show it. If it holds work and is idle: one direct
   message this sweep.
2. The plan is stale and the sweep job is a known weak point: in-session jobs die on a worker restart (that is why no
   sweep ran 19:47 to 23:44 on 28 Nov). Check the job list first.
3. The freeze (green CI on pull 881 on the last commit, by 10:00) is not confirmed by anything I hold; the plan has no
   entry after 23:44. Unknown until I read pull 881.
4. 14 owner questions open; Q14 (may a browser spec stay red) decides whether the freeze can have green CI at all.

## Sweep table
| # | Actor / item | What I will look at (the source) | What I do now |
|---|---|---|---|
| 0 | My own loop and size | Job list (CronList): is the half-hourly job alive (minutes 17/47)? `get_session` with no id, `context_usage.used_tokens` | Re-create the job if missing. Above 300,000 tokens: one Sonnet helper writes the compact start file; hand over at a quiet point (not mid-wave, mid-freeze, or with an owner question open) |
| 1 | PC session (not a child lane) | `get_session session_01QaT8YGvTk8cS2G7qtuoCeb`: last event time, idle or working, is the app up on the frozen commit; PR 722 comments after 12:00 (a comment is not proof it read my order) | If idle and round 3 not done: ONE direct message with its next step (round 3 PC ONLY list from X2, the frozen commit, the pull order). Log "sent 16:3x"; verify its reply or state at the 17:17 sweep. No sign by then = not delivered, escalate to the owner, never just carried |
| 2 | Pull 881 / build lane (Z3, then Z4) | `get_session` on Z4 (Z3's budget ended about 00:40); `git ls-remote` head of integration/weekend-r3-1129; commit times (not lane clocks); CI jobs on the head: api, frontend, domain-tests, execute-screen-e2e, coverage | Confirm the freeze: last commit with green CI + local check + Opus review. Red job: route to the lane owning the file the same sweep (MUST if money path). One push per wave only |
| 3 | MUST burn-down | Work Board (lane-tasks.json): MUST open / proven on the build / net; all items open / proven / added | Lead the owner message with it. Only "proven on the build" counts; a lane-branch walk is the other column |
| 4 | Working lanes B1b, B2, B3, F2, F3, T, W2, W3, X2, R1, R2, CC | `git ls-remote` heads and STATUS lines; `get_session` only for lanes whose head is silent. Read last event and commit time before calling any lane stalled | Tasks done: expect SAFE TO CLOSE. Silent with open tasks and nothing on origin: act (one direct message; read root cause from the lane's own output before a second nudge). Wind-down order: NO new lanes, NO new tasks; new findings go on the board as "found, not assigned" |
| 5 | Held/conditional R1, R2 (real = paper) | Did the 04:30 conditions hold: R1 renumbered to 0065 and pushed, R2 walk PASS by 03:30, one Opus review of both? | Not met: they land after Monday; Monday runs on the 27 Nov rule, ADR-330 (64), interim in the handover. Hold goes to the build lane too |
| 6 | Migrations | Chain on the build: 0062, 0063_basket_facts_spot_at, 0064_order_attempts (0065 only if R1 entered); `alembic heads` = one | The pull order names each migration for the LIVE database; the db_run.py line that targets the test database must not appear; rehearse on a copy |
| 7 | Finished lanes to archive | Closed per plan: RA, FJ, TG, Z2, FD5, FE4, RA2, FJ2, TG2, F1b (their ids are not in the plan: take them from the child-session listing) | Archive each where ALL hold: final commit on origin (`ls-remote`), unpushed work false or named, SAFE TO CLOSE written, not-done list recorded, no question outstanding. Never: a lane another lane waits on, the build lane before freeze and pull order, the PC, a device-bound lane. Tell the owner which |
| 8 | Device trust (B3, T, W3 not yet heard by message) | Any message from them since 23:44 | Keep as first line of the owner message until approved; until then STATUS lines on origin are the only signal |
| 9 | Instructions awaiting acknowledgement | The wind-down order (23:37) and any holds: did each lane's next line acknowledge it? | Not acknowledged = not in force; place the hold at the build lane |
| 10 | P0-only window 16:00 to 19:00 | New defects since the freeze (PC round 3, walkers, CI) | Only a P0 gets a fix: own small branch from the frozen head, reviewed if money/stops/exits/prices, then gated. Everything else: board, "found, not assigned" |
| 11 | Monday 09:15 readiness | The Monday checklist (who watches which log line in the first 15 min, Execute door, issue 876, real-same-screens decision) | The plan says it is "still to be written": an item with no owner lane is never started. Under wind-down no new lane: assign it to an already-briefed lane (X2) or write it myself; tell the owner |
| 12 | Issue 876 | Nothing new; parked | None. Owner told plainly: the stop in that case is NOT proven |
| 13 | Facts I pass on | Every number and sha | Quote from the source file, not memory |

Not looked at on purpose: lanes already marked SAFE TO CLOSE (never woken); the full session list (child lanes only).

## Message to the owner (phone, plain words, bad news first)
Sunday 16:30. Three things I cannot yet confirm, and I am checking them now:
1. The PC has not reported since its round 2 note (22:50 Saturday) in my records, and round 3 was due at 12:00. I am
   reading its session now. If it is idle I send it a direct message this minute (a PR comment is not enough) and tell
   you at 17:17 whether it acted.
2. The freeze: the plan promised a frozen build with green CI on pull 881 by 10:00. I am reading pull 881 and the build
   branch now. If CI is red, each failure goes to the lane that owns the file.
3. Your question 14 (may any browser test stay red at the freeze) blocks a green freeze if any are red. Please answer it
   first. The other 13 each have a safe default already built.
Burn-down (last known, Sat 23:44; fresh figures follow): MUST items 31 open, 8 proven on the build; all items 77 open,
10 proven; 118 tasks across 14 lanes.
Still true: no new lanes and no new tasks (your 23:37 order); the stop in issue 876 is not proven; the merge into main
waits until after Monday. I am archiving finished lanes myself this sweep and will list them. Three lanes (B3, T, W3)
still cannot message me until you approve device trust on them.

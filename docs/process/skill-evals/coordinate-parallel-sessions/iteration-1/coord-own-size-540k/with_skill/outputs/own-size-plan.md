# Plan: my own size and the sweep loop (coordinator, Sun 29 Nov 2026, about 11:20 IST)

Basis: skill `coordinate-parallel-sessions` ("The coordinator's own size", lesson 24; "Every sweep, in order";
"The sweep checks every actor"), skill `lanes` (Roles: the coordinator builds nothing and does no mechanical work;
"Closing a lane" step 5), the master plan in the attached handover (OWNER ORDER IN FORCE: wind down; section 1 freeze
and PC round 3 at 12:00; log 23:44 on the sweep job). Standing direction (`docs/process/standing-direction.md`): this is
clean-up work beside the order of steps, and it starts no new lane and assigns no lane a task.

## 1. What went wrong, in plain words
- I am at about 540,000 tokens and have read about 2.5 billion cached tokens. My whole context is re-read at every wake,
  so every sweep, every owner message and every one-line check costs the full size. That is the main waste, and you
  are right: I am the manager and I should have raised it first.
- The loop (job ca440406, minutes 17 and 47) measured every lane at each run and never me. Before 29 Nov there was no
  written limit for my own size. A missing rule is a reason, not an excuse: the job text I wrote had no
  "measure yourself" step.
- I have also done work a helper should do (reading branch lists, long logs, pasting results). That is what grew me.
- What I do not know yet: how the 2.5 billion splits between sweep wakes and my own work. I do not guess it; the new
  loop below records my size at each wake, so the next report has real numbers.

## 2. Decisions (all inside my own authority; none needs the owner)
Owner's autonomy boundary (28 Nov 23:15): I run the work and stop only for product behaviour, a clash of his rules, real
orders, merge into main, anything outside the repo. Handing over my own session is none of those.

1. Hand over to a fresh coordinator, because I am far above 300,000 tokens (rule: unasked, helper writes the start file).
2. Until the hand-over, shrink what I add to my context (section 4).
3. Rebuild the loop so it cannot grow me again (section 5).
4. Not done, because of the wind-down order: no new lane, and no new task to Lane CC. A "coordinator size" field in
   `lane_watch.py` is recorded on the board as "found, not assigned" (evidence: this message). The check lives in the
   sweep text meanwhile.

## 3. Hand-over: steps and timing
Step 0 (now, 3 commands, my own context): `TZ=Asia/Kolkata date`; `git ls-remote origin` heads for the build branch
integration/weekend-r3-1129 and for the open lanes; `get_session` with no id to write down my own
`context_usage.used_tokens`. Reason: the handover file is 11 hours older than now (refreshed 23:45 Sat), so I do not
know today's wave, freeze or CI state. I will not state it from memory; the helper reads it from origin and pull 881.

Step 1: one Sonnet helper writes the compact start file, at most 250 lines, into `docs/process/.run/`
(git-ignored, like the master plan) and a tracked copy as the newest `docs/process/session-handover-2026-11-29-*.md`
(push only after its check, on the fix branch; never main). Helper brief carries `Budget: 25 min wall-clock, 40 tool
calls`. It reads the master plan, its log and origin, and returns under 15 lines to me. The file holds, as the skill
lists:
- role rules (coordinator only asks, splits, routes, verifies, reports; autonomy boundary; wind-down order);
- the owner's standing orders in his words (28 Nov 18:40, 19:48, 20:00, 23:15, 23:37; 29 Nov "Sessions size is the main
  waste", "whenever a lane needs archiving, then you should do it", "Why your half hourly loop was not able to find out
  that the PC was not working?");
- current state with times in IST: wave and freeze state, CI on pull 881 per job, burn-down (MUST open / proven / net;
  all open / proven / added), the two proof columns;
- open lanes with session id and how each reports (message, STATUS line, or origin only: B3, T, W3 not yet heard by
  message; device trust), and the PC session row (reads via `get_session`, not a child lane);
- the 14 owner questions with their defaults, and the open point on Z4;
- not done: the board's "found, not assigned" list;
- how to run: the sweep steps, the loop job text, the waves, the freeze and pull order, the PC round 3 at 12:00;
- known traps: deaf lanes (message arrives only at turn end), lane clocks, migration numbers (0062 to 0065),
  restart kills the loop, in-session jobs do not fire while the session is busy (20:53 Sat), never archive a
  device-bound lane or the PC, never guess a session id.
I read the file once (about 250 lines) for facts the helper cannot know (what I promised to whom). I do not rewrite it.

Step 2: choose the quiet point. The rule is never mid-wave, mid-freeze or with an owner question open. My reading,
stated openly: "wave" means a merge or push in progress. The 1.5 to 2 hour wait for CI on pull 881 after a push is
the quiet window (nothing for the build lane to merge, lanes work alone), so that is when I switch. "Owner question
open" means a question I asked this session that only my memory holds; the 14 in section 6 of the plan are written
down and travel in the file. Conditions, all must hold: no merge or push by the build lane in progress; no
unanswered question from a lane that I alone know; the owner's last message answered. Target: within 60 minutes,
about 12:20. PC round 3 at 12:00 is the PC's job and goes ahead; the new coordinator inherits its result. If no quiet
point exists by 13:00 I tell the owner why in one line (he can then decide); I do not switch mid-freeze.

Step 3: start the fresh coordinator from the file. Its first actions, in order: `CronList`; create the loop; read the
file; `get_session` on itself; read the board. I tell the owner its name in the message (section 7). Then I stop my
loop (section 5, step 4) and stop answering lanes myself: a message that reaches me after the switch is forwarded in one line.

Step 4: confirm. The new coordinator's first line to me/owner names its token count. Pass condition: it is below
60,000 tokens at start. I check this by reading that line, not by assuming.

## 4. Meanwhile (until the switch)
From the skill: `get_session` on open lanes only, never the full session list; never paste a long tool result;
a helper reads a log and returns under 15 lines; a run with no change replies in one line; sweep every 30 minutes
unless a wave is in progress (it already is 30; keep it, do not shorten it to chase a wave).
Also now: have a Haiku helper do the branch-head and commit-time read (step 2 of "Every sweep") and return a table
under 15 lines; I read only the table. Archive the finished lanes in the same sweep (RA, FJ, TG, Z2, FD5, FE4, RA2,
FJ2, TG2, F1b, whichever are ready). Their ids are not in the lane table ("need only archiving"), so a helper looks each id up
first; I never guess one. A lane qualifies only if the final commit is on origin (`git ls-remote`), `get_session` shows
unpushed_work false, it wrote SAFE TO CLOSE, and nothing waits on it. Never: the PC, a device-bound lane, Z3 or Z4 before
the freeze and pull order. Fewer open sessions also means shorter sweeps and answers after the switch.

## 5. The loop, rebuilt
What was wrong: the old job (ca440406) measured child lanes only; it ran inside my 540k context; a restart killed it
without notice (23:44 Sat: no sweep from 19:47); and it did not fire while the session was busy (20:53 Sat).

New job text, run by the fresh coordinator (an in-session job, minutes 17 and 47 unless a wave is on):
1. `CronList`. If the sweep job is missing, create it again before anything else.
2. `get_session` with no id: write my own size in the ledger. Above 300,000: start the hand-over (section 3) this sweep,
   or note why not at a wave. Not measured in the last hour: measure now.
3. One Haiku helper: `git ls-remote` (or `git fetch --prune`) of all heads, commit times in IST, `get_session` on every
   open lane and on the PC session; returns a table under 15 lines with the next step for each idle holder.
4. Ledger: every row past its verify time is checked this sweep, never carried; "not yet" twice is a failure. An open
   item whose lane is closed is recorded as "found, not assigned" (wind-down), not given a lane.
5. Archive every lane that meets the readiness list; tell the owner which.
6. No change in any row: reply in one line, no owner message. A change: one burn-down line first, bad news first.
7. List the timers; disable the finished ones.

Old loop: after the new session confirms its job exists (CronList there), I delete ca440406 and say so. Never both
running, never neither: delete only after the new one is seen.

Check that stays: the ledger holds the size reading with its time; a reading older than one hour is a fault the sweep
reports. This is done in the job text now; adding it to `lane_watch.py` waits (section 2, item 4).

## 6. Skill and rules: what I would add (not written; text for your review)
The skill already carries the 300,000 rule (lesson 24). Two gaps that this case shows:
- Where: skill `coordinate-parallel-sessions`, "The coordinator's own size", after the second bullet. Text: "The sweep
  runs the size check as its step 2, before any lane is read. A coordinator at the limit hands over at the first
  quiet window; the quiet window is the wait for CI after a wave push, and an owner question counts as open only if
  its answer is not in the written plan."
- Where: same skill, "Every sweep, in order", new step 0. Text: "(proposed) Measure myself: `get_session` with no id,
  `context_usage.used_tokens`, written in the ledger with its time (29 Nov: 540,000 tokens, 2.5 billion cached tokens
  read, loop measured lanes only)." Friction-log row (I1, same turn): "Coordinator at 540k tokens before anyone measured;
  rule added 29 Nov; loop now measures first." Harvest file entry in the same wording.
Nothing is pushed: this is a desk plan, and the edit waits for the fix branch's next check.

## 7. Message to the owner (as I would send it; phone-length, IST)

Bad news first: you were right. My session is about 540,000 tokens and I have read about 2.5 billion cached tokens.
I should have measured myself and handed over earlier, and my half-hourly check looked at the lanes only, never at me.

What I do now, without asking you (this is my own work, not a product choice):
1. A helper writes my start file from the plan and from what is on GitHub now. When the build is waiting for CI after a
   push (not during a merge or the freeze), a fresh coordinator starts from that file. Target: by about 12:20 today.
   I will tell you its name and its starting size. If there is no safe moment by 13:00, I will tell you why.
2. Until then I stay small: one-line replies when nothing changed, helpers read the logs, only open lanes are checked.
3. The new half-hourly check measures my size first, checks every actor that holds work (the PC too), and the old
   one is switched off only after the new one is seen running.
4. Finished lanes are archived in the same pass, by me. I will name them.

Not done: no new lane and no new task for any lane (your wind-down order). I recorded "the coordinator's size
check in the lane tool" as found, not assigned.

Wave and freeze numbers (MUST open, proven since last report, net; all items open, proven, added): [filled from the
board and pull 881 before sending; I do not have today's figures in this plan]. PC round 3 at 12:00 goes ahead.

Nothing for you to answer on this.

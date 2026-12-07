# Plan: my own size and the loop that runs my sweeps (coordinator, Sun 29 Nov 2026, about 11:20 IST)

Basis: the lanes skill, sections "The coordinator's own size" (measure once an hour; above 300,000 tokens a Sonnet helper
writes a start file of at most 250 lines; a fresh coordinator starts from it at the next quiet point; the old loop is
stopped) and "The sweep checks every actor"; lessons 24 and 25; the 28 Nov evening handover and master plan (log entry
23:44: the sweep is the in-session job ca440406, minutes 17 and 47; in-session jobs die with a restart).

## What went wrong (bad news first)
- I am at about 540,000 tokens, 1.8 times the 300,000 line my own rule sets. I have read about 2.5 billion cached
  tokens: every wake re-reads my whole context, so each sweep costs more than the last. The owner is right, and he had
  to raise it; the rule says I act unasked.
- The loop measured every lane each run and never me. The rule exists (lesson 24) but nothing in the loop enforces it.
  A rule with no check is not learned (the Lane CC principle).
- The loop lives inside my session (job ca440406). It dies with a restart (it did once, 19:47 to 23:44: no sweep for
  four hours) and it wakes my 540,000-token context twice an hour.
- I did work a coordinator should not do (long results, pasting plan text, rebuilding the board myself). The skill
  says I only ask, split, route, verify and report.

## What I do now (in order; none of it starts a lane or a task, so the wind-down order of 23:37 is kept)
1. Now (11:20): record the breach in the plan top and in `docs/process/friction-log.md` (rule I1: anything the owner had
   to ask for). Read no more than needed from here; paste no long tool result.
2. Now: one Sonnet helper, Budget 20 min / 40 tool calls, writes `docs/process/.run/COORDINATOR-START-<date>.md`
   (git-ignored like the master plan; at most 250 lines): role rules; the owner's standing orders in his words
   (wind-down 23:37, "run the work, not decide for me", "small core now", "you are the manager here"); the state with
   times in IST; every open lane with its session id and how it reports (B3, T, W3 not yet heard by message); the PC
   session; what is not done (14 owner questions, the 16+ findings "found, not assigned", issue 876); how to run (the
   sweep recipe below); known traps (a message reaches a lane only when its turn ends; lane clocks drift; clock from
   `TZ=Asia/Kolkata date`; after any restart run CronList and re-create the loop). Facts are quoted from the source
   files, not memory (lesson 10). A second, independent Haiku reader checks every lane id and head against origin
   (lesson 20).
3. Quiet point for the swap. The skill forbids it mid-wave, mid-freeze or with an owner question open. On a weekend
   that is all waves and a freeze, so I define it. The swap is allowed when ALL hold: no wave push is being made and no
   local combined check is mid-run (a CI run in flight on pull 881 is fine: it is read from GitHub by anyone); no
   instruction to a lane is waiting for its acknowledgement; no owner question I asked is open. Target: before 12:00
   (PC round 3), so the new coordinator owns that round. If a wave push is in flight at 11:50 I finish that push and
   swap right after. Latest: 12:30. It does not slide to "after Monday": the cost per hour is the whole complaint.
4. The swap: the new coordinator starts from the start file plus the master plan and the newest handover only. I tell
   the owner its session name in the same message, and send one message to each open lane and the PC: "coordinator is
   now <name>" (a change goes to every waiting actor in the same step, lesson 25). Order on the old session: delete the
   loop job first (CronList, then CronDelete), then leave it idle; the new coordinator confirms by CronList that
   exactly one loop exists. Two loops would double every message to the lanes.
5. If the helper fails or the start file fails the reader check, I do not swap on a bad file. I run the cheap mode
   below and retry once within 30 minutes (two rounds at most, then park and tell the owner).

## The loop, rebuilt (this is where the waste was)
Cheap mode applies to me from now and to my successor:
- The sweep does not wake me to think. A Haiku helper reads: `git ls-remote` of the lane heads, `get_session` on OPEN
  lanes and the PC only (never the full session list), and the state-file ledger. It returns under 15 lines: new heads,
  lanes past their push time (by commit time, not my look time), unacknowledged instructions, the CI result on pull
  881 if a run finished, and own size. I act only on what those lines flag.
- A run with no change replies in one line ("11:47 no change, size NNNk"). I never read a lane transcript.
- Interval 30 minutes (minutes 17 and 47) as now; shorter only to read a pushed wave's CI; after the freeze 60 minutes
  while any lane is open.
- Own size becomes a check: the helper calls `get_session` with no id each run and prints `used_tokens`. Above 250,000
  the line starts `SIZE WARNING`, above 300,000 `SIZE BREACH`. The same figure goes in every report to the owner.
- Finished lanes are archived in the same sweep that verifies them (lesson 23): final commit on origin by `ls-remote`,
  unpushed_work false, SAFE TO CLOSE seen, not-done list recorded, nothing waiting on it. Never the build lane before
  the freeze and pull order, never a lane another lane waits on, never the PC. Closed lanes are never woken, which also
  shortens what `get_session` reads.
- Every wake starts with CronList and re-creates the job if missing. The ledger of who owes what lives in the state
  file, not in my head; "not yet" twice is a failure and gets a direct message the same sweep. The PC is checked
  every sweep by `get_session`, and a PR comment is never counted as delivery.
- Lane CC's `lane_watch.py` and `coordinator-state.json` are not in this checkout (searched scripts, tools and
  docs/process/.run: nothing). Until CC pushes it, the helper does the same checks by hand against the lane table. I
  add no new tooling now ("small core now, rest after Monday"). When it lands the helper's job becomes "run it,
  return its output".

## What I will not do
- Start a lane or give a lane a task to fix this (wind-down order). The start file and the loop change are mine.
- Merge, push to main, or move the freeze or the 12:00 round to suit my swap.
- Decide a product question. None is involved.

## Rule changes after the swap (fix branch, small, checked; pushed in a window with no wave push)
1. Lanes skill, "The coordinator's own size": the size line is part of every sweep result (a check, not a promise); add
   the 250,000 warning; define "quiet point" on a wave weekend as in step 3.
2. Runbook: the sweep recipe (helper reads, one line per run, CronList first).
3. Friction-log row and harvest-file entry for 29 Nov 11:20: coordinator at 540k tokens and 2.5 billion cached tokens
   read; the rule existed and no check enforced it.

## Message to the owner (send from the phone-sized text below; bad news first)
You are right. I let myself grow to about 540,000 tokens, 1.8 times the 300,000 limit I wrote for myself this morning,
and my half-hourly loop re-read all of it on every run: about 2.5 billion cached tokens. The loop checked every lane
and never me, so nothing warned me. That is my failure, and you should not have had to raise it.

What I am doing now, starting at 11:20, with no new lane and no new task: (1) a helper writes a short start file with
my state, my rules and your orders, and a second reader checks it against the repository. (2) At the first quiet moment,
before 12:00 if I can (not while a wave is being pushed), a fresh coordinator takes over from that file. I will tell
you its name. The old loop is stopped first, so only one runs. (3) The loop changes: a small helper reads the lanes and
returns under 15 lines; a run with nothing new answers in one line; it now checks me too, prints my size every run and
flags anything above 300,000; and it archives finished lanes itself. It still checks the PC every sweep.

Not changed: the freeze, PC round 3 at 12:00, Monday 09:15 and your wind-down order. Risk: the swap costs a few
minutes; if the start file fails its check I will not swap on it, and I will tell you. Nothing is pushed or started yet.

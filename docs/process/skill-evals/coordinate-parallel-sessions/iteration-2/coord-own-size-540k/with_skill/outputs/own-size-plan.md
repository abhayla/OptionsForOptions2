# Own-size plan, coordinator, Sunday 29 Nov 2026, about 11:20 IST (desk plan, nothing started)

Spec basis: none for the product; this is process. Rests on the skill `coordinate-parallel-sessions` ("The coordinator's own size", "The sweep checks every actor", lessons 24, 25, 27, sweep steps 1, 2, 3, 9), the owner's order of 29 Nov ("Sessions size is the main waste ... You are the manager here"), and the master plan (copy in the handover of 28 Nov evening, last entry 23:44 Sat).

## 0. Bad news first (what I did wrong)
- I am at about 540,000 tokens and have read about 2.5 billion cached tokens. The rule is a handover above 300,000. I passed it by about 240,000 and never measured myself: the sweep measured every lane each run and never me.
- The loop is part of the cost. Each run re-reads my whole context and reads every lane in full, even when nothing changed. In-session jobs also die with a worker restart: the first sweep job (da9fc20d) silently vanished and no sweep ran from 19:47 to 23:44 on 28 Nov. Same failure class as the PC sitting idle about 4 h.
- The only record in front of me is the handover written 23:45 Sat, about 11.5 hours old. Everything about lanes below is "last known", not current.

## 1. What I do now, in order
1. Read what is true now, cheaply, before any claim. Time from `TZ=Asia/Kolkata date`. `CronList` first (does the sweep job exist?). Then `get_session` with no id: write down `context_usage.used_tokens`. Then one `git ls-remote` of all heads and commit times (not lane clocks). Then CI state of pull 881 on the build head, read by a helper that returns under 15 lines. I read no lane transcript myself.
2. Stop the waste at once, before the handover:
   - `get_session` on lanes that are still open only. Never the full session list. Closed lanes (RA, FJ, TG, Z2, FD5, FE4, RA2, FJ2, TG2, F1b) are archived by me this sweep (lanes skill, "Closing a lane" step 5), never woken. Session ids come from the lane table; where a row has none I look it up and say where it came from; I never guess.
   - No long tool result pasted into my context. A helper reads any log or CI output and returns under 15 lines.
   - A run with no change replies in one line.
   - Sweep every 30 minutes (minutes 17 and 47), no extra sweeps.
3. Judge the quiet point by the rule as written: not mid-wave, not mid-freeze, no owner question open. As last known: the last code wave (05:30) and the freeze (last commit with green CI on pull 881, by 10:00) are due before now; PC round 3 is at 12:00; the 14 questions of section 6 are unanswered but each has a fail-closed default built. So I do not call the quiet point reached until step 1 shows (a) the freeze commit named and its CI green, or the freeze declared, (b) no wave push running, (c) no new owner question that blocks a lane. If all hold, the window is now until 12:00 (before PC round 3 posts). If the freeze is not done, the point is the moment the freeze commit is named and PC round 3 has its pull; until then I apply step 2 only. I do not hand over mid-freeze, even at 540,000.
4. Start file, written by ONE Sonnet helper, at most 250 lines, as the next tracked handover in `docs/process/` (pushed with the next documentation push, not as an extra push). Contents:
   - role rules (release manager; autonomy boundary "run the work, not decide for me"; stops for product behaviour, a clash of two of his rules, real orders, merging into main, anything outside the repo);
   - the owner's standing orders in his words (wind-down order 28 Nov 23:37: no new lanes, no new tasks, new findings recorded as found, not assigned, board republished on each change; 29 Nov "Sessions size is the main waste"; archive finished lanes yourself; plain words, burn-down first);
   - current state with times (burn-down, heads, pull 881 CI, freeze, PC round 3 at 12:00, Monday 09:15 checklist);
   - open lanes with session ids and how each reports (message, or only a STATUS line on origin: B3, T, W3 not yet heard by message; device trust still open);
   - the loop ledger (below);
   - what is not done (Monday checklist; the pull order naming each migration for the live database, with the test-database line absent; R1 renumber to 0065 and R2 walk if still open; the 14 questions);
   - known traps (a message reaches a lane only when its turn ends; lane clocks drift; one draft pull request, never merged; paper only; never skip a test; issue 876 stop not proven);
   - how to run (sweep steps, CronList first).
5. Start the fresh coordinator from that file at the quiet point; tell the owner its name. Stop the old session's loop (job ca440406) only after the new one has created its own and written "first sweep done" in the ledger, so there is no gap and never two sweeps.
6. In the same step, list every lane that waits on an owner decision and send each the decision (lesson 25), because a lane cannot wake itself. As last known this is the question 14 default (red specs at the freeze) and the sentence questions.

## 2. The loop that runs the sweeps: what changes
- Fault 1, it measured children and never me. Fix: the sweep's first step is my own `get_session` read; above 300,000 it flags in the first line and starts step 4 above.
- Fault 2, a restart kills it silently. Fix: every wake starts with `CronList` and re-creates the job if absent; the ledger records job id, owner session and creation time, so stale jobs are found at handover and disabled.
- Fault 3, it covered only child lanes. Fix: one table row for EVERY actor that holds work, the PC session first (`get_session <id>`); a PR comment is followed the same sweep by a direct message; no sign by the next sweep means not delivered.
- Fault 4, stale facts. Fix: refresh heads first, read commit times, write the age of every table the sweep rests on.
- Fault 5, same cost when nothing changed. Fix: compare head shas with the ledger; no change and no row past its verify time gives one line and no further reading. A row past its verify time is checked the same sweep ("not yet" twice is a failure).
- Fault 6, one session carries it for ever. Fix: the loop belongs to the session that holds the ledger; handover moves it and the ledger names the new owner. Lane CC's `lane_watch.py` (small core) is the check for this; its full design stays after Monday per the owner's order. No new work on it now.
- A wave in progress does not tighten the 30 minutes.
- Ledger: `docs/process/.run/coordinator-state.json` (git-ignored; path already in the plan): job id, owner session, last sweep time, last heads, per-actor next verify time, my last measured size.

## 3. Hourly self-measure
Once an hour: `get_session` no id, read `used_tokens`, write it to the ledger. Over 300,000: step 4 the same sweep, unasked. The new coordinator starts low because it reads only the start file and the top of the master plan.

## 4. What I do not do
- No new lane and no new task (wind-down order). The fresh coordinator replaces this session; it is not a lane, and I say so to the owner in one line.
- No handover during a wave, the freeze, or with a blocking owner question open.
- No claim about a lane's state without reading its branch or session that minute.

## 5. Not run in this desk task
`CronList`, `get_session`, `git ls-remote`, the helper and the archive calls were not run; the plan says where each goes. The handover in front of me stops at 23:45 Sat, so the counts below are last known.

## 6. Message to the owner (phone, plain words)
"Bad news first: you are right. My session is at about 540,000 tokens and I should have handed over at 300,000. I measured the lanes every half hour and never myself, and my sweep loop is a second cause: it re-reads everything each run, and it died silently once on Saturday night.

What I do now: (1) I stop the waste at once: I read open lanes only, finished lanes get archived, and a run with nothing new answers in one line. (2) I check where the build stands (freeze, CI on the draft pull, the 12:00 round). (3) If the freeze is done and nothing is mid-push, a helper writes a short start file and a fresh coordinator takes over before 12:00; I will send you its name. If the freeze is not done I wait for that one point and tell you the time; I do not swap during the freeze. (4) The loop now checks itself first, checks every actor including the PC, and does nothing when nothing changed.

Last known counts, from 23:45 Saturday: must-fix 31 open, 8 proven on the build; all items 77 open, 10 proven; 16 new findings recorded, not assigned. These are old; fresh ones come with the next report.

I need nothing from you for this. The 14 questions are still open with safe defaults built; question 14 (may any browser spec stay red at the freeze) decides whether the freeze has green CI."

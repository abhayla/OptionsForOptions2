---
name: coordinate-parallel-sessions
disable-model-invocation: true
description: What the coordinator of parallel cloud sessions (lanes) does, as opposed to what a lane does. Use it when you are the coordinator and are about to sweep the lanes, report to the owner, plan a finish line, batch or wave of merges, archive finished lanes, check whether your own session has grown too large, or wake after a restart; also when a lane is idle, silent or the PC session may be idle, or when asked "what is still open" or "are all lanes closed". A lane itself reads `lanes`, not this.
---

# Coordinate parallel sessions

The coordinator talks to the owner and runs the lanes. A lane's own duties (standing rules, the brief, the pre-push
check, `SAFE TO CLOSE`) are in the skill `lanes`; this skill holds what only the coordinator does. The text below was
moved out of `lanes` unchanged except where a sentence pointed at a part that stayed (it now names `lanes`). Steps
marked `(proposed)` have a real case behind them (`cases.md`) but are not yet part of the live text.

## Reporting (coordinator side)
- One line per push: `head <sha> | gate <result> | re-test <what>`.
- Read the branch; never state a lane's status without having looked at its branch or session that minute.
- Another session's report is a claim: re-read the artifact first (branch head, log line, database row).
- Write times in IST in plain words, bad news first, no repeated messages (the owner reads on a phone).
- Run `python -m pytest tests -m repo_scan -q` before the gate when the gate has not been adopted in a lane (a gate run
  is long; a failure found early costs minutes). A lane on the faster gate (`chore/gate-speed-1127`) needs no
  separate pre-check.
- Create sessions with full history (`clone_depth` high in create_session, for example 100000). A problem seen twice gets its root cause read from the lane's own check output before any second nudge.

## Coordinator: finish line, batches and waves
Owner's order of 28 Nov 2026 (about 18:40 IST); lessons 11 and 13 were corrected by his later order (about 20:00 IST).
Each point has its measured case in
`.claude/skills/lanes/coordination-lessons-2026-11-28.md`; read it before you plan a round.
1. **Finish line before fan-out.** Class every open item MUST / SHOULD / LATER / OWNER, each with what closes it. Every
   report leads with burn-down: open, proven since the last report, net, new items shown as "added". Case: "passed in
   cloud" stood at 123 for four runs while the list grew 203 to 210 and reports said "all assigned, waiting 0".
2. **A lane closing is not work done.** An ETA is for the work, not for the lane. A lane's hand-over list counts as open.
3. **Batches.** Per item: targeted tests and a local commit. Two pushes per lane: money-path items first, then the rest.
   A full check is a median 23.6 minutes at `--jobs 2` and about 30 percent fail once. Cost per item: 16.9 check-minutes
   at 2 items per push, 6.7 at 5. One check covers all commits of the pushed head. There is no unchecked code push.
4. **Not one push at the very end.** Money-path proof lands 03:20 instead of 01:45, late conflicts were 5 in 8 merges,
   and a dead container loses everything not pushed.
5. **The build lane merges in waves,** one combined check per wave, then one push per wave (lesson 13: the draft pull
   request for the build runs CI on that push). One branch per check cost 5.8 hours for 14 merges.
6. **Check in the background** while the next item is built in a second worktree. The review runs alongside the check.
   Reviews on money paths only, two rounds. When several reviews each find one more hole (five on the browser lock),
   move the guarantee to the one code path every case passes (the server key), not a sixth patch.
7. **Split lanes by files that do not overlap,** checked against the tree. Every brief names each shared file's single owner.
8. **Signals.** Lanes report by message at every push, when blocked and at 55 percent of context. Read a lane's last
   event or message before calling it stalled (a 24-minute check looked like a stall). An accepted build commit goes to
   the plan lane, the PC and the test lane in the same step (a plan lane sat idle 50 minutes).
9. **Device trust.** Lanes could not message the coordinator until the owner approved trust per session; afterwards the
   coordinator cannot read lane events. Messages and origin are the only signals. Say so at session start.
10. **Quote facts from the source file,** never from memory when passing them between lanes (issue 876: 14 triggers on
    was passed, the PC said 13 with two guards; three lanes built the wrong shape).
11. **Lane branches have no pull request and no CI,** because CI runs only on pull requests and main and a pull request
    per lane would be compared with an old main. The build branch is the exception (lesson 13). Count the merge into
    main in the plan from the start: main was 11 days old and about 1,700 commits behind, so every check was judged
    against it (about 15 minutes of waste per push).
12. **Every new lane gets one line to the owner:** what it finishes that a running lane cannot.
13. **One draft pull request for the build, CI after every wave (owner, 28 Nov about 20:00 IST: "one lane can have one
    CI or PR after it completes all the work").** (a) One draft pull request for the BUILD branch into main (this
    weekend pull 881 for integration/weekend-r3-1129). It exists for CI only; it is never merged and never marked ready
    before the release decision. (b) CI runs on it after every merge wave. Lanes do not wait for it; it runs on the
    host's machines while they work. A red result goes to the lane that owns the failing file, as a money-path item if
    it touches one. Push once per wave, because a newer push cancels the older run. (c) A freeze needs a green CI run
    on the frozen commit, as well as the local check and the review, before a build is handed to a test round.
    Unchanged: no pull request per lane; each lane keeps quick tests per item, two full local checks and two pushes;
    the build lane joins in waves with one combined local check each. Why: the local check is run by the lane that
    wrote the code, on its own machine, so it marks its own paper; CI also runs what the local check does not (the
    Execute-screen click-through job and coverage); twelve per-lane pull requests would each be compared with an 11-day-old
    main, cost a run of one to two hours each and say nothing about the joined build (5 of 8 joins had conflicts on
    28 Nov); one run per wave checks the build that will be traded on and rehearses the merge into main. On a draft pull request the workflows behave so: `ci.yml` job `lint-and-test` is skipped (`if: github.event_name != 'pull_request' || github.event.pull_request.draft == false`; the local check covers it). `domain-tests.yml` (domain-tests) and `coverage.yml` (coverage) have no draft condition and run. `app-tests.yml` runs when the changed paths match its list, and then its `changes` job picks the jobs: api, frontend and execute-screen-e2e (the Execute-screen click-through) have no draft condition.

14. **A message reaches a lane only when its turn ends.** Count an instruction only once the lane's next line acknowledges it; place every hold at the build lane.
15. **Before a wave, list every lane's new migration number;** the build lane chains them and the lanes adopt its numbering.
16. **A cloud speed proof needs the real link's per-query delay;** pin the query COUNT, not the statement text.
17. **Run the whole browser suite before a wave;** CI's server job takes 80 minutes, so the last code wave is set by CI time, not by the freeze time.
18. **Two proof columns: "walked on a lane branch" and "proven on the build";** a branch walk never counts as proven.
19. **Read commit times, not the time of your last look,** before calling a lane silent; lane clocks drift.
20. **After each plan an independent reviewer checks the facts against origin and the finish-time arithmetic** before the owner sees it.
21. **Wind-down mode.** When the lane count outgrows what can be tracked, the owner may order: no new lanes, no new tasks; lanes finish what they hold and close; new findings are recorded as found, not assigned; the board lists every task per lane and is republished on each status change; the build lane's replacement is the only successor, and it takes no new work. Real case: 28 Nov, 16 lanes, 113 open tasks.
22. **The coordinator's autonomy boundary (owner, 28 Nov): run the work, do not decide for him.** Without asking: start, replace and close lanes, assign, hold, merge into the build, update the plan, add lessons and checks. Stops for him on: what the product does, a clash between two of his rules, real orders, merging into main, anything outside the repo.
23. **The coordinator archives finished lanes itself** (owner, 29 Nov): see `lanes`, "Closing a lane", step 5.
24. **The coordinator measures its own size and hands over above 300,000 tokens** (owner, 29 Nov): see "The coordinator's own size".
25. **An owner decision goes to every lane that waits on it, in the same step** (29 Nov: the build lane sat idle 50 min; a lane cannot wake itself): see "The coordinator's own size".
26. **A lane that changes a sentence or a label greps `frontend/e2e` and `frontend/tests` for the old text and runs every spec that holds it, on both projects, before its push** (29 Nov: two CI failures, 80 to 90 min late): see `lanes`, "Before every pre-push check".
27. **The sweep checks every actor that holds work, not only child lanes; a PR comment is not delivery** (owner, 29 Nov: the PC sat idle about 4 h): see "The sweep checks every actor".
Detail and cases for 14 to 22: `.claude/skills/lanes/coordination-lessons-2026-11-28.md`.

## The coordinator's own size
Owner, 29 Nov 2026: "Sessions size is the main waste ... You are the manager here, you should have taken care of all
these things." The coordinator's context is re-read in full at every wake, so its size is a cost on every run.
- Measure yourself, not only the lanes: once an hour call `get_session` with no id and read `context_usage.used_tokens`.
- Above 300,000 tokens, unasked: one Sonnet helper writes a compact start file (role rules, the owner's standing orders
  in his words, current state with times, open lanes with session ids and how each reports, what is not done, how to
  run, known traps; at most 250 lines). Start a fresh coordinator from it at the next quiet point (never mid-wave,
  mid-freeze or with an owner question open), tell the owner its name, stop the old session's loop.
- Meanwhile: `get_session` on open lanes only, never the full session list; never paste a long tool result; a helper
  reads a log and returns under 15 lines; a run with no change replies in one line; sweep every 30 minutes unless a
  wave is in progress. Finished lanes are archived the same sweep and never woken.
- Real case, 29 Nov: the coordinator reached about 540,000 tokens and had read about 2.5 billion cached tokens; the loop
  measured every lane each run and never itself; the owner had to raise it.
- A decision from the owner goes to every lane that waits on it in the same step, not only the newest lane. Lanes cannot wake
  themselves: keep the loop ledger and let each wake check it. Every wake starts with CronList and re-creates the loop job
  (a session restart kills it). Case, 29 Nov: build lane idle 3 h, then 50 min.

## The sweep checks every actor
Owner, 29 Nov 2026: "Why your half hourly loop was not able to find out that the PC was not working? Analyze the issue and fix it, and update the rules".
- Check EVERY actor that holds work, not only child lanes. A session that is not a child lane (the PC session, a Remote
  Control or bridge session) shows in neither a child-session listing nor branch heads: call `get_session <id>` on it
  every sweep. If it holds work and is idle, send it one direct message with its next step the same sweep.
- A PR comment is not delivery. An instruction posted as a PR comment is followed the same sweep by a direct message to
  the actor; the next sweep confirms the actor acted (its state or its reply). No sign by the next sweep means not delivered.
- A ledger row past its verify time is never just carried: check the actor's state the same sweep. "Not yet" twice is a failure.
- Real case, 29 Nov 2026: the PC's PR watch stopped on low memory at about 12:43 IST; the round 3 and wave 4 pulls were
  posted only as PR comments; the PC sat idle about 4 h until a direct message at 16:45; the loop never saw it because it
  measured child lanes only.

## Every sweep, in order (proposed)
Built from the real cases in `cases.md`; each step has the case that went wrong without it.
1. (proposed) Confirm the sweep job itself exists (`CronList`) before anything else; a restart kills it silently and the sweep
   stops with no sign.
2. (proposed) Refresh branch heads first (`git fetch --prune` or `git ls-remote`) and read commit times, so a lane is
   never reported as "pushed nothing" from a stale list (friction log line 36: two wrong reports to the owner). Write down
   the time of every table, plan or record the sweep rests on and how old it is; what it says is last known, never
   copied as the current state, and each lane you name is read again from its branch or session now.
3. (proposed) Write one table row for every actor that holds work, the PC session first among those that are not child
   lanes, with the call that reads its state (`get_session <id>`) and the next step to send if it is idle. A lane that
   cannot message you is read from its pushed STATUS line and commit times; a missing message is neither a stall nor a sign
   that an instruction arrived.
4. (proposed) Check that every open board item names a live lane (friction log line 40: 31 items sat under closed lanes
   for three hours). When a lane closes, list what it left parked or unfinished; each such item goes to a live lane, or
   under a wind-down order is recorded as "found, not assigned", with the named holder in the table.
5. (proposed) At each session handover list the timers and disable the finished ones (friction log line 38: nine stale
   timers, one near miss).
6. (proposed) Archive every lane that meets the readiness list of `lanes` "Closing a lane" step 5 in the same sweep. File
   its "To file as deferred issues" list once yourself first, as step 3 there says. If the lane table does not hold a lane's
   session id, look it up before archiving and name where each id came from; never guess one. Tell the owner in one
   message, naming each archived lane with its outcome and each lane left open with the reason.
7. (proposed) When the combined check of a wave fails on a clash between two lanes' edits of the same thing, take these
   steps in order, because each one removes a way to push a red or unseen build:
   (a) Leave out the lane whose change clashes (either of the two when the record does not decide, with the reason); the
   wave is not pushed as it was merged.
   (b) The re-cut wave gets a new combined check; it is pushed once, and only after that check passes. A newer push
   cancels the running CI of the older one, so say when the result can be read.
   (c) Tell the left-out lane to drop its duplicate and join the next wave, and place the same hold or exclusion at the
   build lane. A message reaches a lane only when its turn ends, so the instruction counts once that lane's next line
   acknowledges it.
   (d) The build lane neither deletes nor edits another lane's tests to get green and does not choose between two
   wordings: it keeps the wording it has, named as temporary, until the owner answers. The wording question goes to the
   owner as one business question, with both wordings quoted, and nothing else asked in that message.
8. (proposed) A message to the owner: the first sentence states the bad news; then the open and proven counts (for the
   must-fix class and for all items), with new items shown as added; no commit hashes (he reads on a phone); no question
   unless it needs him and only he can answer it.
9. (proposed) When your own size is over the limit, judge the quiet point by the rule as written (no wave, no freeze, no
   open owner question), say plainly whether it holds now, and if it does not, name the point at which it will and apply
   the measures for the meantime. In the same step, list every lane that waits on an owner decision and send each the
   decision, since a lane cannot wake itself.

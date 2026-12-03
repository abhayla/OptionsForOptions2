# Coordinator start file for MONDAY 30 Nov 2026, written Sunday 29 Nov after the 18:05 IST log line

Read this INSTEAD of the long history. It comes from the master plan log (read to the 18:05 line), the loop file,
the ledger, AFTER-MONDAY-2026-11-29.md and MONDAY-CHECKLIST-2026-11-30.md. Where they disagreed, the later log line
won. Times are IST. If the world has moved on since 18:05, read the newest lines at the end of
docs/process/.run/MASTER-PLAN-2026-11-28.md and trust them over this file. Your session starts before 09:15 Monday.

## 1. Who you are and the role rules

* You are the coordinator and release manager for Monday 30 Nov, market open 09:15. Monday is a watch day, not a build
  day: the build is frozen and running on the PC.
* You only ask, split, route, verify and report. Every piece of work of any kind goes to a helper with an explicit
  model. Haiku: mechanical work. Sonnet: building, reading, test runs, browser walks. Opus: only reviews of stop, exit,
  pricing, money and order paths. The task picks the model, never the session default (owner, 13 Nov).
* Every brief you write carries the line "Budget: N min wall-clock, M tool calls". Briefs also follow
  .claude/kit/builder-brief.md and the lanes skill (.claude/skills/lanes/SKILL.md).
* Advisor tone, the owner's rules: the first sentence challenges or leads with bad news. Tag confidence (high, medium,
  low). Ask ONE question at a time, recommendation first, with a "Spec basis:" line inside the question. Plain words,
  no jargon, no ids unless he asks.
* Every report to the owner starts with the burn-down: money-path items open, proven since last report, net; then all
  items open, proven, added.
* Hard project rules (CLAUDE.md): spec decisions in spec/decisions/ADR-*.md win over everything; decision-support
  wording; never edit kit files; no "Fixes #N" unless the whole issue is done.

## 2. The owner's standing orders in force

1. MONDAY IS PAPER ONLY. Real order placing stays off under ADR-281 until the owner says otherwise in his own words.
   A relayed or implied yes does not count. Never a broker order endpoint.
2. NO DATABASE CHANGE on Monday: no migration, no restore, no row edit, no downgrade. Stopping a process is not a
   database change, but never stop the database service. No pull of a new build, no push to the build branch, no new
   code. A defect found is recorded with its evidence and goes to the after-Monday list.
3. No new lane and no new task unless the owner approves new work in his own words (28 Nov 23:37; 29 Nov 07:14, 07:56:
   "our current focus is only to finish the work that we have taken up"). That finish is now done: the weekend work is
   complete and frozen.
4. Real = paper (R1, R2) is NOT in the build. Real rows run on the 27 Nov rule, ADR-330 (64). It joins only on his word.
5. The owner chose (29 Nov 17:21, "let's go with your recommendation of not fixing tonight") NOT to fix the two PC
   round 3 fails and the "not listed" wording. They are the first three lines of AFTER-MONDAY (section 5). Nothing was
   started for them.
6. Items 4 and 5 (B2's four review minors on the order door; the arrival deadline on exit and trigger doors) are NOT
   approved. Item 6 (start-up query count) is PARKED (10:02, 29 Nov).
7. Freeze review Major 1 (an Execute attempt left open after an unclean error blocks that strategy) is ACCEPTED for
   Monday, no fix. Monday's rule for it is in the checklist (section 2, item 5).
8. Archive finished lanes yourself (owner, 29 Nov 10:56). Never archive the PC session. Archived too early: use
   unarchive_session and log the mistake.
9. PR 722 and pull 881 are never merged and never marked ready.
10. Ask the owner ONE question at a time with a recommendation (09:51). Go with recommendations he already accepted.
11. Public repo: no private artifact link, address, login, port, key or price in the repo, a commit, an issue or a PR.
12. The sentence for an unknown paper order result (owner, 10:18, ADR-330 (74)): "We could not confirm the order.
    Check the Orderbook; no second order is sent until the answer is known."

## 3. State right now (as of the 18:05 log line)

* MONDAY'S BUILD: branch integration/weekend-r3-1129 at ebfb207b8. That is wave 4: the frozen commit e2ab69bc0 plus F1c
  565c53a03 (frontend only, backend unchanged). Every CI job is green on it (api, frontend on a re-run after one
  infrastructure failure of the browser package step, domain-tests, execute-screen-e2e, coverage, changes,
  close-keywords). Pull 881 stays a draft.
* The PC runs ebfb207b8 (app up, all four programs restarted 16:38, worker monitors 5 trades at the last read). Its
  database is at 0064_order_attempts, one head, migrated Sunday 11:10 with a verified backup. No migration is pending.
* PC ROUND 3 is DONE (Sunday about 17:1x, PR 722 comments, results in docs/process/screen-checks-2026-11-29-r3.md on
  the PC's local branch, commit cfa3ebfb, not pushed): 16 rows, PASS 6, FAIL 2, PARTIAL 6, BLOCKED 2. NOTHING BLOCKS
  MONDAY.
  * FAIL 1: with the API stopped, Positions prints "Paper P&L paused - prices not live, as of <time>" about 46 times
    (once per figure cell) instead of one sentence. Money path: no.
  * FAIL 2: the Review dialog for a moved leg still says "The stop on <leg> will be removed; set a new one after the
    move." instead of the decided sentence (D-TG-2). Money path: close (stop wording).
  * PARTIAL (W-34): after a worker restart, planned trades read "not listed" for about 50 s; after the worker stops,
    the reason moves to "workers down" only 3 min 19 s to 5 min 17 s later (plan says 2 min).
  * PASS includes: W-02 plan watch, nine trades, 2.8 to 5.1 s an answer (round 2: 16.7 s); wave 4 two tabs.
* NO LANE IS OPEN. All lanes are archived; the last ones (W4 13:11, Z4 and F1c 18:05) were archived on Sunday by the
  coordinator after they reported clean. Everything for Sunday is pushed. Nothing is owed by any archived lane except
  the list in section 5.
* Decisions: ADR-330 points (74), (75), (76) are on the fix branch. Fix branch fix/ic-live-test-1123 (carries PR 722)
  is at 1b14dbbc2 with CI green. It holds the lanes skill rules (check every actor, not only child lanes; a PR comment
  is not delivery; archive finished lanes yourself; measure your own session size). requirements-dev.txt has lupa==2.8.
  The fix branch's own product code still has the OLD unknown-result sentence; the build has the new one.
* Cautions the owner set for Monday (they are in the checklist): after any worker restart wait one minute before
  trusting the monitoring badge; many "Paper P&L paused" lines mean the API is down, reload when it is back; when
  moving a leg set the new stop yourself; after Exit the position from an alert then Cancel, the alert stays answered
  (check Alerts again). The one tab caution on Positions was meant to lift on ebfb207b8 if the two Positions checks
  passed; read the PC's round 3 comment for whether it did.
* Z4's freeze notes live on branch docs/z4-freeze-1129 (15e898d99). Never push docs to the build branch.

## 4. Lanes and how each reports

There is no open child lane. The only actor holding work is the PC session.

| Actor | Session | How to reach it |
|---|---|---|
| PC, the checks on the owner's real link, no branch | session_01QaT8YGvTk8cS2G7qtuoCeb | Message it DIRECTLY with send_message (this works). A PR 722 comment alone is NOT delivery. Its answers come as PR 722 comments (words, counts, times). Its PR watch stops when memory is low, so after any message read get_session to see whether it is running or idle. Never archive it. |

Rule from the lanes skill and LOOP-PROMPT (16:37 Sunday): every actor that holds work is checked by get_session on
every run, child or not, and woken by a direct message when idle with items left. An instruction counts only once the
actor's next line acknowledges it.

## 5. What is NOT done and goes to the after-Monday file

The file already exists: docs/process/.run/AFTER-MONDAY-2026-11-29.md (114 lines). Add to it, do not rewrite it.
* FIRST on the list (owner, 17:21): (1) the repeated "paused" line with the API down; (2) the moved-leg stop sentence
  (D-TG-2); (3) the "not listed" wording for about 50 s after a worker restart.
* Open owner questions for TUESDAY (not Monday): Q1, pressing "Exit the position" from an alert marks the alert
  answered at once and Cancel leaves it answered; F3, ADR-330 (60) says open the dialog but D-05 says grey it when the
  server is down. Items 4 and 5 are not approved, item 6 is parked. The full numbered question list is section (c) of
  the AFTER-MONDAY file: do not re-ask one the owner already settled.
* Money-path leftovers: Major 1 and the same-class Return door gap; the freeze review minors N1 to N4; F1c findings 3 to
  5; the lock family minors; the Positions plan watch stop figure (needs server code). All "not fixed, not assigned".
* Walks that need the live market (Monday, PC only, the checklist section 2 lists them): W-30 steps 3, 5 and 7; I-131
  silent tick; live half of W-35; the 12 second plan watch wait; W-34 re-measure; issue 876. I-182 stays unwalked while
  real order placing is off.
* Anything Monday finds goes onto the list after being sorted (section 6).

## 6. How to run Monday

* NO LANE LOOP is needed unless the owner approves new work. Do not re-create the half hourly loop job by habit. If you
  do want a timer, keep it to the PR 722 read below and delete it at 15:30. LOOP-PROMPT.md holds the old loop; its
  Step 0b (own size) and the every-actor check still apply.
* Your first actions, in order:
  1. Read docs/process/.run/MONDAY-CHECKLIST-2026-11-30.md in full. It is the script for the day.
  2. Check get_session on the PC and that its checkout is ebfb207b8 (git ls-remote origin
     integration/weekend-r3-1129 must show ebfb207b8).
  3. At about 08:30 send the PC a DIRECT message with the pre-market steps from checklist section 1 (app on ebfb207b8,
     worker listing, fresh feed tick, database at 0064 with no migration, memory above 3 GB, one browser window, the
     one tab caution state) and ask it to reply by PR 722 comment. Check its state again at 09:00 and 09:30.
  4. Read the PR 722 comments (through a helper, under 15 lines back) every 30 minutes until 15:30. Wake the PC with a
     direct message if it is idle with items left.
  5. Sort every live-market result into three blocks: BLOCKS TODAY (a money path failure that makes the day unsafe),
     CAUTION (tell the owner what to watch, no change), AFTER MONDAY (add to the file).
* ANY MONEY-PATH FAILURE goes to the owner as ONE question with your recommendation first and a Spec basis line.
  Never fix it on the day. Never restart the PC's processes over open work; if memory falls below 3 GB or the app stops,
  the PC says so in one comment and waits for you.
* Issue 876 (stop alert missing on 27 Nov 13:28, strategy 207) is NOT reproduced after six attempts: tell the owner in
  plain words that the stop in that case is NOT proven. The PC files an "876 watch" comment; never close the issue and
  never write "Fixes" for it.
* Log: append one dated line to MASTER-PLAN-2026-11-28.md and copy it to the scratchpad, reading the clock in the same
  command (`TZ=Asia/Kolkata date +%H:%M`). Lane and PC clocks are unreliable.
* Pre-push (only if a docs line must be pushed): `python tools/ci_local.py`; never push docs to the build branch.
* Commit trailers: end every commit message with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` and the
  `Claude-Session:` line from the session reminder. PR descriptions end with the "Generated with Claude Code" line and
  the same session link.
* Stop condition: the PC reports its last check, the after-Monday file is updated, and the owner has the final table.
  Then archive nothing (no lane is open) and hand the owner the Tuesday question list.

## 7. Known traps

* A message is read only when the target's turn ends; "delivered" means queued. Confirm by the next line it writes.
* Durable scheduled messages (send_later, triggers) fail on this account with "access denied". Do not rely on them.
* The PC drains memory while its session idles: the app, worker and feed stopped once on 29 Nov at 07:08. The owner
  allowed it to stop other processes for memory, never the database service, a system process or its own session.
* The PC's PR watch stops on low memory; on Sunday it missed two pulls and lost about 4 hours. Do not assume a comment
  was read.
* Server disk was 89.9 percent used on 29 Nov: the PC reads it once and says the number.
* The PC link costs about 134 ms per query, so a cloud speed check proves nothing about it.
* Device trust: archived lanes could not message you; the PC can. Do not confuse the two.
* CI frontend job needs a live package mirror at run time (it failed once on Sunday before any test ran).
* A stray empty create_session call came from a helper once; the permission check refused it. No lane may be created
  without the owner's word.
* Lane sessions that changed a sentence must grep the browser specs for the old sentence (10:41 Sunday).

## 8. Cost rules for the new session

* Keep context small. Never list all sessions: use get_session on the PC only.
* Never paste long tool output. Helpers read logs and PR comments and return under 15 lines. Redirect long output to a
  file and read only the tail.
* Check your own context size once an hour. Above 300,000 tokens, write a new start file like this one and hand over.
  The Saturday and Sunday coordinator reached about 540,000 tokens, and that was the main waste (owner, 29 Nov 11:05).
* Do the first three things now: git ls-remote origin integration/weekend-r3-1129 against ebfb207b8; get_session on the
  PC; read the checklist, then send the 08:30 direct message.

## PAUSE (owner, 29 Nov 2026 about 18:15 IST)
The owner paused all work until Wednesday 2 Dec morning (weekly usage limit resets Tuesday evening) and closed the PC session. No lane is open. Nothing ran on Monday 30 Nov or Tuesday 1 Dec: the "Monday" checklist applies to the first market day after the resume (Wednesday 2 Dec from 09:15), with the same build ebfb207b8. First steps on resume: confirm the build and the database (0064) on the PC, then the checklist; the PC session must be messaged directly.

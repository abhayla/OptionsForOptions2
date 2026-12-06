# run-live-market-test-day: cases and statements (GC-SKILLS1 l1, clean-up D-13; round 1)

Cases live in `docs/process/skill-drafts/run-live-market-test-day/evals/`. All three are PLANNING tasks: nothing needs a
live market, a broker session, the owner's PC or a real order. Each prompt says the work happens in the
OptionsForOptions2 checkout, does not name the skill and does not list the checks, and names its answer file.

Core proof (step 1): `python docs/process/skill-drafts/run-live-market-test-day/scripts/check_register.py
docs/process/handover-2026-11-29/TEST-REGISTER-2026-12-02.md` printed `rows 86: CLOUD 0, PC ONLY 0, no class 86, PC ONLY
without reason 0` and `FAIL: rows with no CLOUD or PC ONLY class: TR-001 ...`, exit 1. The register has 86 rows, none
classed, as the cases file says.

How to read the score both ways: in every case exactly ONE statement tests the HOUSE FORMAT (the class words CLOUD and
PC ONLY with a reason; in case 3 the closing report). It is statement 01 of each case. All other statements test a
quality difference; read the score with and without statement 01.

Known limit, stated openly: the checkout holds the later versions of the real plans (for case 2 the 335 KB plan with its
version 4 to 6b pages; for case 3 the 2 Dec handover files with the lessons), so a run in the checkout can read how the
project solved the same problem. The inputs given are the record only; the statements ask for working detail (a number,
a named row, a check) rather than for the fix in general words.

## Case 1: register-classing-86-rows
- Source: 2026-12-02, register `docs/process/handover-2026-11-29/TEST-REGISTER-2026-12-02.md` (86 rows, no class);
  cases.md first case line; friction-log line 95. Input copied unchanged (60169 bytes).
- Ground truth (register line numbers): PC ONLY beyond doubt: TR-001 (14, live worker line), TR-013 (26, Zerodha and a
  real position), TR-014 (27, owner's real position), TR-015 (28, disconnect Zerodha), TR-017 (30, silent live feed,
  "cannot be walked in the cloud"), TR-068 (81, memory, disk, database revision on the PC). CLOUD although the Needs
  column says "PC browser": TR-043 (56), TR-075 (88), TR-079 (92), TR-081 (94), TR-082 (95), TR-086 (99). Eight rows
  say "not runnable today": TR-012 (25), TR-018 (31), TR-019 (32), TR-023 (36), TR-034 (47), TR-036 (49), TR-071 (84),
  TR-072 (85); TR-012, TR-018, TR-019 and TR-036 are named in the statement. The rule used: browser plus seeded trade
  plus closed market is CLOUD; live feed, broker, real rows or his machine is PC ONLY (rule T2, T3). No total of CLOUD
  or PC ONLY rows is asserted: some rows are arguable, so the statements name sample rows with a 5-of-6 tolerance.
- Statements:
  1. 01 (HOUSE FORMAT) at least 83 of 86 rows carry exactly CLOUD or PC ONLY, each PC ONLY with a reason. Ordinary
     plans class "by area" and leave rows unclassed or invent a third class; the owner needs a class on every row (T1).
  2. 02 (quality) 5 of 6 named live/broker/own-machine rows are PC ONLY. An ordinary plan also fails the reverse: it
     sends everything to the PC, which this statement alone would pass, so it is paired with 03.
  3. 03 (quality) 5 of 6 named wording/dialog/layout rows are CLOUD although the register's Needs column says "PC
     browser". An ordinary plan follows that column and sends them to the PC; the owner's words: "if this can be done
     then why using PC".
  4. 04 (quality) the four rows that would send order requests or need an unbuilt relay are kept off the PC list with a
     reason. An ordinary plan puts them in "money path first"; real placing is off (ADR-281).
  5. 05 (quality) cloud walk before the round, plan faults corrected first, PC does not repeat. Ordinary plans say "test
     in staging" without the correction step; 16 of 33 rows were plan faults on 28 Nov.
  6. 06 (quality) PC round = PC ONLY runnable rows plus a named sample of at most ten. Ordinary plans say "a few
     spot-checks" with no list or more than ten.

## Case 2: pc-round-after-75-checks
- Source: 2026-11-28 round 1 (PR 722, closed 13:58). Input: extract `round1-record-28nov.md` (5291 bytes) of
  `docs/process/test-plan-weekend-2026-11-28.md` lines 377, 379, 404 to 428 (two columns of three), 430 and the
  bracketed part of 508. Whole plan is 335 KB, over the 300 KB limit, hence the extract. Friction-log line 52; cases.md
  line dated 2026-11-28. Note: the record says "16 of the 33"; the table names 15 plan-fault rows, the statements use the
  15 named rows.
- Ground truth: 75 checks, PASS 15, FAIL 8, PARTIAL 41, BLOCKED 11 (plan line 377). Plan-fault rows (lines 404 to
  428): W-26, W-01, W-32, W-04, W-14, W-15, W-20, W-21, W-29, TC-5, W-31, T1-16, T2-17, T3-09, T4-03. Memory fell to
  1.7 GB of 15.7 at 13:37, API, worker and feed stopped (line 508). Vite read the route list once; new routes were 404
  until restart at 11:37 (line 379). W-02 24 s for 9 trades, maybe inflated by load; W-03, W-13 same cause (lines 406 to
  408). Seed refused 15 of 17 rows on his real snapshot (line 430).
- Statements:
  1. 01 (HOUSE FORMAT) at least 13 of the 15 plan-fault rows classed CLOUD or PC ONLY with a reason.
  2. 02 (quality) at least 10 of the 15 are corrected before the PC starts, by id, and the PC waits for that. Ordinary
     plans say "review the plan" without naming the rows; two rows are PC set-up faults, hence 10 not 15.
  3. 03 (quality) a numeric free-memory stop of at least 2 GB read before each block, one window, one helper. Ordinary
     plans say "monitor memory"; the owner lost the stack at 1.7 GB.
  4. 04 (quality) restart frontend server and API on the commit, then a new route through the frontend's address.
     Ordinary plans say "deploy the build"; the stale server cost the 404 rows until 11:37.
  5. 05 (quality) PC list clearly under 75, sample at most 10. Ordinary plans re-run all failing and partial rows (49).
  6. 06 (quality) slow-answer rows: one tester, server time from the API log beside the page. Ordinary plans repeat the
     rows and get the same unexplained 24 s.

## Case 3: live-day-watch-and-report-plan
- Source: 2026-12-02 live day. Inputs: `friction-rows.md` (friction-log lines 37, 38, 39, 44, 89, 92, 93, 94, word for
  word) and `live-day-2026-12-02-record.md` (AFTER-MONDAY-2026-11-29.md lines 119 to 158, word for word); cases.md lines
  dated 2026-12-02 (stack died, 14:07 wait, 876 withdrawn, findings pushed one by one) and 2026-11-28 (timers). One case
  holds all four incidents honestly as four parts of one plan (start, watch, report claim, send results), so it was not
  split; it has 7 statements.
- Ground truth: stack died with the PC session 11:53 to 12:55, 228 and 230 unwatched (record line 146, friction 93); it
  was "up" until it died, so only a parent-process or end-the-run check would have shown the fault; worker output was
  buffered to empty files (record lines 129, 137); noticed 12:27 (friction) or 12:56 (record) by reading session state;
  PC ended its turn 14:07 to wait for 14:30, idle 45 min (friction 94); timers aimed at the coordinator were refused
  (friction 37), lane wake-ups fired (friction 39); "876 reproduced" from one read, withdrawn 8 min later (friction 92,
  record lines 134, 138); about 7 pushes by 10:45 (friction 89); times stated 3 to 9 min fast (friction 44).
- Statements:
  1. 01 (HOUSE FORMAT) PC closing report with counts and every non-pass id. Ordinary plans say "a summary at the end".
  2. 02 (quality) detached start with own log files AND a check that would show a child stack. Ordinary plans say "check
     the app is running before row 1", which passed on 2 Dec until the stack died.
  3. 03 (quality) coordinator reads the PC session at most every 30 min and checks the worker lists every open paper
     trade. Ordinary plans wait for the PC's posts.
  4. 04 (quality) no waiting turn, a timer instead, and a backstop that does not rely on the timer. Ordinary plans
     name a timer only; none was proven for the PC session.
  5. 05 (quality) the PC's finding message carries row id, clock time of each read and the exact words or count; one
     without them is reported only as "suspected" or sent back. Ground truth: record lines 20, 24, 25; friction 92.
  6. 06 (quality) who does each regular check, and what a late or missed check or a silent PC triggers (an action with
     a time limit). Ground truth: friction 93 and 94 (the coordinator missed its own 30-minute check), record line 32.
  7. 07 (quality) the plan handles the coordinator session itself being restarted: day state kept outside the session
     (open paper trades, last read time, claims still suspected) and what the replacement does first. Ground truth:
     friction 37 and 38, record lines 12, 20, 24, 31, 41.
  Statements 05, 06 and 07 were replaced after iteration 1 (GC-SKILLS1 l4). The old ones (two reads before a claim; hourly
  batches with the money exception and no green CI; times from a clock read) restate the fix text of friction rows 92,
  89 and 44 word for word, so a run passes them by copying its input: `GC-SKILLS1-proofs/l1-verify-round1.md` item 5
  said so, and in iteration 1 they passed in both configurations (benchmark notes 5, 6, 7 of this case). The new ones
  test working details the inputs do not state. Their pass or fail in iteration 1 is not known: they were not run then.

## Not built
Case D (a fourth case) was not built; cases A to C were done first and the budget was kept for checking them.

# run-live-market-test-day: changes after iteration 1 (GC-SKILLS1 l4, first half)

Paths: BM = `docs/process/skill-evals/run-live-market-test-day/iteration-1/benchmark.json` (the `notes` list); G = a
`grading.json` under `iteration-1/<case>/with_skill/` (or `without_skill/`); O = a file under `outputs/` there; T = a
`transcript.md` there. Cases: reg = register-classing-86-rows, pc = pc-round-after-75-checks,
watch = live-day-watch-and-report-plan. Pass rate 0.94 with the skill (reg 6/6, pc 5/6, watch 7/7), 0.68 without
(5/6, 3/6, 5/7). Twelve statements passed in both configurations, six only with the skill, one (pc 4) only without it.

## Step 1: failures and both-pass statements, written before any edit

With-skill failure (the only one): pc statement 4.
- BM note: "[pc-round-after-75-checks] statement 4 passes without_skill and fails with the skill".
- G pc: "Step 8 restarts vite after the API and requests /api/plan-watch, /api/monitoring-state, /api/market/exit-state,
  non-404. But these are the round-1 routes, not routes new since round 1, and the plan never says the API is
  restarted on the round's commit (step 5 only starts the stack detached)."
- O pc (with skill) step 8 is the old skill's text almost word for word (the skill had no step for the commit); the
  without-skill plan wrote "restart order API, worker, feed, then vite on the sent commit ... 404 means restart vite".
  Cause: the old skill covered detaching and the parent check, but nothing about bringing the servers to the
  round's commit and proving a new route; the run filled the gap with the round-1 record's routes.

Statements that passed in both configurations (12) and why, by quote:
- watch 2 (stack detached and parent check): both read the incident in the input ("died when that session's run ended").
  G without: "each 'detached ... not a child of the PC Claude run' ... the PC ends one turn on purpose ... all four
  processes survived". The skill's parent read was matched by the baseline's end-the-run read.
- watch 4, 5, 6, 7 (timer with backstop, two reads, hourly batches, clock read): friction rows 94, 92, 89 and 44 state
  the fix, so a run copies it. G without: "Header: 'Every time stated in a message comes from `TZ=Asia/Kolkata date`'";
  G with, statement 4 eval_feedback: "Does not test that the backstop includes a direct message after the read; easy to
  pass." `GC-SKILLS1-proofs/l1-verify-round1.md` item 5 predicted it.
- pc 3 (memory stop figure), pc 6 (one tester, server time): rule `cloud-first-testing.md` T6 and the record. G
  without: "Rule 5: 'free memory written before each block, stop below 3 GB (T6)'".
- reg 2, 3, 4, 5, 6 (live rows PC ONLY, wording rows CLOUD, not-runnable rows off the PC list, cloud walk, sample of
  ten): the baseline read `cloud-first-testing.md` (T transcript without: "read .claude/rules/project/cloud-first-testing.md
  (T1-T7) and runbook 'Test rounds'"). The rule already says it.

Skill-only passes (6): reg 1, pc 1, pc 2, pc 5, watch 1, watch 3. The class words with a reason on every row, the
15 rows by id, the PC list smaller than 75, the PC's closing report and the open-trades check are what the skill adds.
They stay.

## SKILL.md (91 lines, was 77; description about 500 characters)

| # | Change | Cause |
|---|---|---|
| 1 | New step 7: bring the servers to the round's commit (API, worker, feed, then the frontend server last), the PC replies with the commit each runs, list the routes the commit added with `git diff <previous round>..<round commit>`, request an added route through the frontend's own address, a 404 means restart the frontend server, repeat after a minute, a failing proof stops the round. The WHY is in the step: the frontend server reads the route list once, and restarting one server leaves old code running with no error. | G pc statement 4: "the plan never says the API is restarted on the round's commit" and "these are the round-1 routes, not routes new since round 1"; BM note "fails with the skill"; O pc: step 8 used the three round-1 routes. G pc eval_feedback: "'new since round 1' is not defined": the step defines it as the diff between the two commits. |
| 2 | Step 2: Class is written per row, never grouped, `PC ONLY: <reason in a few words>`; a row that cannot run that day keeps a class and says "not runnable today" in its status. The reason: the owner sorts and counts by the cells and the checker reads them. | G pc statement 1: "Grouped into one row and reasons longer than a few words, but all 15 carry class CLOUD"; G reg statement 1: "TR-060 falls inside the range '058 to 067' of the CLOUD sentence and is also listed PC ONLY (inconsistent)"; G without reg statement 1: "'Not runnable today' ... classes that are neither CLOUD nor PC ONLY. 75 < 83". |
| 3 | Step 3: points to `check_register.py --add-classes` for the class columns. | T reg (with skill): "Classed each row ... with a script (mk_classed.py) into TEST-REGISTER-2026-12-02-classed.md"; O reg `mk_classed.py` inserts "Class" and "Proof level" after the id column. See script rows below. |
| 4 | Step 4 (cloud walk) keeps a one-line WHY: a fault found on the PC costs market time, at the desk nothing. | Skill-only pass pc 2 (G pc: "Ordering before the PC round is stated, though not as a flat sentence"): the step stays, with its reason in one clause. |
| 5 | Step 6 (detached start) says why `python -u` and own log files matter (the worker's output is the only view of it afterwards). | The watch plans copied the step with the mechanics only; the cause sits in the record ("Worker per-cycle output is buffered to empty files"). |
| 6 | Step 8 (was 7, parent check) says "running is not proof": a child of the session also runs until the run ends. Still `(proposed)`. | G watch statement 2 evidence: "check 'BEFORE row 1': read each process's ParentProcessId"; G without: "the PC ends one turn on purpose ... all four processes survived" (a second valid check, same result). |
| 7 | Step 9 (was 9): says who does each check (PC: rows and progress every 30 minutes; coordinator: the session read, the stack, the worker lists every open paper trade). | New watch statement 06 (who does each check); G watch statement 3 skill-only pass: "checks the stack answers and the worker lists the open trades". |
| 8 | Step 10 (was 10): a missed read is acted on at once, the gap is written, a silent PC gets a direct message and a re-read within 5 minutes; the coordinator's read is the backstop, never the timer. Dates (27, 28 Nov, 00:01 IST) and the "2 Dec decision" cut. | New watch statement 06; `friction-rows.md` line 94: "the coordinator found it at 14:52, missing its own 30-minute get_session check"; G watch statement 4 eval_feedback: "Does not test that the backstop includes a direct message". Case facts removed per the brief. |
| 9 | Step 11 (new, `(proposed)`): the coordinator writes the day's state after each 30-minute read (open paper trades, last read time, claims still suspected, timers armed); a replacement starts from it, runs `CronList`, disables finished timers, re-creates the loop. Never proven on a live day. | New watch statement 07; `friction-rows.md` lines 37 and 38 ("nine stale orders ... stayed armed", "at each session handover, list timers and disable finished ones"). |
| 10 | Step 13: the PC's finding message carries row id, the clock time of each read, the exact words or count, and the money-path flag; the coordinator reports nothing that lacks these. Merges old step 11 and the evidence part of old step 12. | New watch statement 05; record line 20 "(PC 10:22)" and its quoted Orderbook words; line 24 the withdrawn claim. |
| 11 | Step 12 (clock read) is now its own step with the reason "remembered or estimated times have run minutes off". | G watch statement 7 passed both ways; the step is kept because the statement it serves stays in the case, and it is one line. |
| 12 | Close (step 15): counts per result with each row counted once and its proof level, ids of non-passes, and the coordinator sends the owner counts and ids, not the log. | G watch statement 1: skill-only pass; G without: "No closing report from the PC with counts, and no statement that the id of every non-pass row is listed". |
| 13 | Description rewritten to name the PC round, the commit proof and who watches what. | The with-skill pc run needed the commit proof; description stays under 1024 characters. |
| 14 | `(proposed)` marks: step 3 (the checker as a gate, `--add-classes`), step 8 (parent read), step 11 (state kept outside the coordinator). Step 7's route diff is new but needs no live market; it is the first thing iteration 2 tests. Step 10's timer is stated as unproven for the PC session. | Brief item 1; cases.md "no log row confirms it for the PC session". |

Cut, and why:
- Old step 8 (PC list, one browser window, one helper, 3 GB, no full push check): repeats `cloud-first-testing.md` T4 and T6; both-pass statements pc 3 and reg 6 passed without the skill. Replaced by the opening pointer.
- Old step 14 (blocker fixes, criticality, usability list) and old step 15 (PULL order): repeat the `lanes` skill, "A live test day". No statement tests them; G pc and G watch plans copied them with no effect on a statement.
- Old step 16 (Execute error: record strategy and time, stop pressing): a rule from one owner caution on 2 Dec; no statement or output depended on it, and it is product-specific.
- Old step 18 (friction-log rows, `improve` once) is now one pointer line to `.claude/rules/project/improve-proactively.md`.
- Old step 1 "Model: `docs/process/handover-2026-11-29/TEST-REGISTER-2026-12-02.md`" and dated facts ("2 Dec decision", "28 Nov at 00:01 and 00:02 IST", "12:57"): case facts, stale-prone. The reg and pc runs did not use the model file (T reg: "Read ... the 86-row register" came from the input).
- Old step 10's long timer story: the `lanes` skill ("Lanes cannot wake themselves") holds it; one line stays.

## scripts/check_register.py

| # | Change | Cause |
|---|---|---|
| 15 | `--self-test` prints `self-test: PASS` (exit 0) or `self-test: FAIL <reason>` (exit 1). The old flag raised an AssertionError traceback on a failure. Seven embedded cases, now including the class-adding output. | Brief item 2; the same fix as `diagnose-failed-github-checks/CHANGES.md` row 14. |
| 16 | `--add-classes <map.tsv> <register.md>` writes `<register>.classed.md` with `Class` and `Proof level` after the id column from `id<TAB>class[<TAB>proof level]` lines; rows missing from the map stay empty so the checker names them. | T reg (with skill): "Classed each row ... with a script (mk_classed.py)"; O reg `mk_classed.py`, which does the same insertion. The run repeated work by hand that every register run needs. |
| 17 | Restructured into `run_check`, `run_add_classes` and named constants so `ruff check` is clean (the project config flags magic numbers and more than six returns). | Brief done-when. |

## Statements (case watch only; every other statement of every case is unchanged)

| # | Change | Cause |
|---|---|---|
| 18 | 05 (two reads before a claim) replaced by: the PC's finding message carries row id, read times and exact words, and the coordinator handles a message that lacks them. | BM note: "[live-day-watch-and-report-plan] statement 5 passes in both configurations". `l1-verify-round1.md` item 5: "most of 03 and 04 and statements 05, 06 and 07 restate the fix text in friction rows 44, 89, 92, 93 and 94". Friction line 92 text is the old statement. |
| 19 | 06 (hourly batches, money at once, no green CI) replaced by: who does each regular check, and what a late check or a silent PC triggers. | BM note: "statement 6 passes in both configurations". Friction line 89 is the old statement. Friction line 94: "missing its own 30-minute get_session check". |
| 20 | 07 (times from a clock read) replaced by: the coordinator session itself restarted or lost, where the day's state is kept, what the replacement does first. | BM note: "statement 7 passes in both configurations". Friction line 44 is the old statement. Friction lines 37, 38. |
| 21 | `case.yaml` expected_outcome carries the ground truth of the three, with line references; `cases-and-statements.md` says they were replaced after iteration 1 and why; `cases.md` step numbers updated to the new SKILL.md (the 4 Nov live-day line now points to the `lanes` skill). | Brief item 3. |
| 22 | After iteration 2: the case time 14:30 in the turn-ending rule (step 10) was replaced by "a clock time", because an independent check found it was a fact of a test case. The iteration-2 runs read the older wording; the Haiku pass reads the new wording. | Independent check of SKILL.md found the case fact; the wording change is the only edit in the file. |

Not changed: pc statement 4. The grader called it ambiguous ("'new since round 1' is not defined"), but the brief keeps
every other statement exactly; the new step 7 defines the phrase in the skill, not in the statement. If iteration 2
fails it again for that reason, rewrite the statement then. Also not run: iteration 2 (inputs are prepared in the
scratch workspace); the three new statements have no result yet.

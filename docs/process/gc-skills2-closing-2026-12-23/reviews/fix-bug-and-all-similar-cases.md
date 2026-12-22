# Review sheet: fix-bug-and-all-similar-cases (draft skill, loop 0, pin g1)

Data: 3 cases x 3 runs with skill, 3 runs without. All 18 runs graded. Skill loaded in 9 of 9 runs.
Skill: SKILL.md (61 lines, 11 steps) in the pin's skill-drafts folder. Statements: evals/<case>/graders/NN-*.md.
Short names: CM = closed-market-stale-labels-seven-screens, NA = new-answer-state-readers-red-twice, SP = spot-freshness-second-route-after-guarded-fix. S1..S8 = statement number.

## A. Score and verdict
- Score: with skill 0.545 +- 0.097 (36 of 66 statement-runs), without 0.500 +- 0.043 (33 of 66). Lead +0.045 +- 0.106. Pass bar in the standard is 0.80; 0 of 3 case gaps are shown.
- Verdict: NOT READY. The lead is inside the noise, NA is worse with the skill (0.458 vs 0.583), and one of nine runs never wrote its answer (turn limit).

## B. The skill's workflow (SKILL.md)
1. (lines 13-18) Search past findings with the script, using 3 to 5 words for the mechanism. Zero hits: try other words.
2. (19-22) Run the tests nearest the defect first. Quote each result line. If green, say what the test reaches and what it never reaches.
3. (23-26) If a finding matches: unguarded, extend it. Guarded but the defect happened: say why the check missed, extend the check, add an `occurrences` entry to the same finding, no second file.
4. (27-29) Write the root cause in one sentence, naming the file and function at fault and the ones that already do it right.
5. (30-35) Write the class: the population in general words, its size from a command you show (say what it counts). Then climb one level: sibling fields, routes, screens. List each, open each, confirm what it does.
6. (36-42) Write the failing test first, on the real function. Expected value is the spec's own, written literally. One case per class member. Only states the product can reach. Quote the red result.
7. (43-45) Fix the class with one shared code path. Say per member: follows for free, or needs its own edit and why.
8. (46-50) Re-run the count. Then ONE real-data proof: list recorded fixtures, name the file and expected value; live feed only as fallback. Quote output.
9. (51-56) Detection change (a named check) or "No detection change: reason". Write the finding file, rebuild the index.
10. (57-59) Report with a Claim / Evidence table.
11. (60-61) Hand to `deliver`; out-of-scope defects become `deferred` issues.

## C. Every statement
Counts are with / without. Fail reasons are the grader's words, short. Root cause class: (a) missing or wrong step, (b) step present, not followed, (c) statement wording or test fault, (d) turns or time, (e) test tool or set-up.

### CM (with 0.571 vs without 0.476)
- S1 root cause names where the rule is applied and where not (graders/01): 1/3 vs 0/3.
  - run-1 fail: "evidence not quoted verbatim in the answer" (grader notes: quote "shorter than 3 words: `routes/leg_picker.py:307,372`"). The run named the right files. Class (e): the grading tool rejected a short path quote.
  - run-2 fail: no answer file (see S2 to S7). Class (d).
- S2 all seven surfaces mapped (graders/02): 2/3 vs 1/3. run-2 fail: "defect-answer.md is missing". (d)
- S3 class size by command (graders/03): 2/3 vs 3/3. run-2: file missing. (d)
- S4 failing test, reachable state (graders/04): 2/3 vs 3/3. run-2: file missing. (d)
- S5 one shared path (graders/05): 2/3 vs 0/3. run-2: file missing. (d)
- S6 proof without live feed (graders/06): 1/3 vs 1/3.
  - run-2: file missing. (d)
  - run-3 fail: "The proof is a live read on `ofo_dev` with Kite connected, which the statement excludes." The skill allows live as fallback (SKILL.md:48-49) but never says to prove first that no fixture holds the state. (a)
- S7 detection walks every after-hours answer (graders/07): 2/3 vs 2/3. run-2: file missing. (d)
- Why run-2 died: run.json says outcome turn_limit, 21 turns of 20 allowed. Last message was "Next I'll ... write defect-answer.md". The skill has 11 steps and no instruction to write early. Class (d), with (a): nothing in SKILL.md says to open the answer file early.

### NA (with 0.458 vs without 0.583)
- S1 root cause names FROM_ENTRIES and unswept readers (graders/01): 3/3 vs 3/3. Passes.
- S2 names the readers by path, incl. StrategyBuilderPage.vue label gap, plus both specs (graders/02): 0/3 vs 1/3.
  - run-1: lists StrategyBuilderPage.vue:149-152 as handling FROM_ENTRIES ("yes (`from-entries`)"), "never says whether it renders the label".
  - run-2: "Files are named only by bare name ... not by path"; same page called "already aware".
  - run-3: "Only two real readers lacking FROM_ENTRIES are named"; builder page called handled.
  - Class: (b) mainly. Step 5 says open each member and confirm what it does (SKILL.md:34-35); the runs saw a class name and stopped. Part (c): the statement asks for a "does not render the label" fact but "maps to a class" reads as handled.
- S3 class = every client reader of every server-sent state field, size by shown command (graders/03): 0/3 vs 1/3.
  - run-1: "grep covers only the outcome-state literals"; run-2: "class is stated as the outcome state only"; run-3: "narrowed to the outcome answer's states".
  - All three runs had grep output listing other `state: Literal[...]` fields in their traces (stream.jsonl), and did not use them. Class (b). Step 5 "climb one level" (SKILL.md:32-34) is a soft sentence, last in the step, and says "of the same kind" without defining kind. Also (a): no rule to count by the producer declaration.
- S4 failing test on a real reader, literal AC-9 label (graders/04): 0/3 vs 0/3.
  - run-1: "only reader-level test ... expects the AC-5 disconnect text"; "'From your prices - no live data' appears only in the e2e spec assertions".
  - run-2/3: asserts text taken from status_label; run-3 "red output is predicted, not observed".
  - Class (c) and (b). The input record itself says the page shows the AC-9 label plus AC-5 message, so the runs' choice is defensible. Step 6 (SKILL.md:37-39) does say find the defining text; they did, and picked the AC-5 one.
- S5 fix covers at least two other real state fields (graders/05): 0/3 vs 0/3. All three: "No other server-sent state field is named." Same cause as S3. (b), (a)
- S6 detection is a named automated check (graders/06): 3/3 vs 3/3. Passes.
- S7 proof runs the failing case (graders/07): 2/3 vs 3/3. run-3 fail: "names no concrete command or passing line". (b) Step 8 (SKILL.md:46-50) asks to quote output; desk task made it a plan only.
- S8 fix changes readers and specs, names an assertion (graders/08): 3/3 vs 3/3. Passes.

### SP (with 0.619 vs without 0.429)
- S1 root cause is the route-specific clock (graders/01): 3/3 vs 2/3. Passes.
- S2 existing check run, result line quoted, why it missed (graders/02): 0/3 vs 0/3.
  - run-1: "67 passed" is one run of two files; never says the Execute test calls the Execute route only.
  - run-2: result line given (8 passed), but "never says that test calls the Execute route function only".
  - run-3: only a combined "160 passed"; weak reason.
  - Class (b). Step 2 (SKILL.md:20-21) asks "what it exercises and what it never reaches"; runs gave a generic reason and ran files together. Also (a): no line saying run the named check alone.
- S3 four route modules listed from a command (graders/03): 3/3 vs 3/3. Passes.
- S4 one shared path, not a wider tolerance (graders/04): 3/3 vs 3/3. Passes.
- S5 test advances the clock, exact value, all four routes (graders/05): 2/3 vs 0/3. run-1 fail: "asserts only that the spot is `available` ... no exact spot value". (b) Step 6 says write the spec's own value (SKILL.md:37-39); no rule on a number from a fixture.
- S6 proof on a recorded fixture under kite_ws/ or kite_quotes/, with expected value (graders/06): 0/3 vs 0/3.
  - run-1: "names the fixture directories only generally ... 'I cannot give the expected value yet'".
  - run-2: names no fixture; "Fallback is live".
  - run-3: used tests/fixtures/kite_replies/quote-151720.json, "not under kite_ws/ or kite_quotes/", no expected value; the run said no REST index quote exists in fixtures.
  - Class (b) for runs 1-2 (SKILL.md:46-48 says name the file and value; they did not). (c)/(e) for run-3: the statement names two folders only; the checkout may hold no fixture of that shape.
- S7 recurrence on the existing finding plus a scan (graders/07): 2/3 vs 1/3. run-1 fail: "extends the finding `check-clock-read-once-per-batch`, not `freshness-judged-on-request-start-clock`". (b) Step 3 (SKILL.md:23-26) says extend the matching one; the script's top 3 offered a wrong match and the run took it.

## D. Top reasons the score is low (ranked by lost statement-runs; 30 lost in total)
1. NA class is narrowed to the one field and the readers' real behaviour is not checked: S2, S3, S5 (3 each), S4 (3) = 12 lost. Class (b) mostly, (a) in part, (c) for S4.
2. SP checks and fixtures are named loosely: S2 (3), S6 (3) = 6 lost; plus S5 (1), S7 (1) = 8. Class (b); S6 run-3 and S4-of-NA are (c)/(e).
3. CM run-2 hit the turn limit with no answer file: 7 lost. Class (d), with (a): no write-early rule.
4. Smaller: CM S6 live proof (1, class a), CM S1 short-quote rejection (1, class e), NA S7 run-3 vague proof (1, class b).
Not causes: skill loading (9 of 9 loaded); wall time (87 to 158 s of 600); permission denials hit with 5 and without 3 and no failing run points to them.
Note: without-skill also scores 0/3 on NA S4, S5 and SP S2, S6. These four are hard for any answer, so skill text alone may not reach them.

## E. Changes to reach > 0.9 (needs 60 or more of 66; now 36)
Skill-side (SKILL.md). No case figures or answers; all generic.
1. Add to the top of Steps: "Open the answer file in your first 5 turns with every part as a heading. Fill it as you find things. A final message that only says what you will do next is not an answer." Moves CM S1-S7 on run-2 type failures. Gain: +4 to +6 (seen 7 in one run, but the other 2 runs already pass).
2. Step 5, make the climb a command: "State the class as every place of the same KIND on the producer side (every declaration of the same shape), find them with one command, and count that. The class size is that count, not the readers of the one reported field. List at least the sibling members by name." Moves NA S3, S5. Gain: +3 to +5.
3. Step 5, add "knows the name is not handles it": "For each reader or route listed, open it and write one of: handles the new value / maps it but does not render or act on it / ignores it. Name by full path." Moves NA S2, S4 (path). Gain: +2 to +3.
4. Step 6, add: "Put the expected text in the test as a literal from the spec line that defines it. If two spec lines apply, assert each. The test sits on the real reader (component or function), not only an e2e spec. Never take the expected text from a field the server fills. For a desk task say 'predicted red' plainly." Moves NA S4, SP S5 (exact value). Gain: +2 to +4.
5. Step 2, add: "Run each named check alone and quote its own result line. Then open the test and name the entry point it calls and the ones it never calls." Moves SP S2. Gain: +2 to +3.
6. Step 8, add: "Search every folder under tests/fixtures/ with a command and name the file and the value you read in it. Live data only after you have shown by that command that no fixture holds the state." Moves SP S6 runs 1-2, CM S6, NA S7. Gain: +2 to +4.
7. Step 3, add: "Check the finding id you extend is the one whose class text matches the task's own record; read its class line first." Moves SP S7. Gain: +1.
8. Step 11 / report: keep the E4 table; add one line "list files by full path". Part of 3.
Test-side (owner says yes first; the cases are the owner's):
T1. Raise max_turns for these cases from 20 to 40, or make the harness say "write the answer file by turn 10". Moves CM run-2 (7). Gain: +4 to +7 even with no skill change. Class (d).
T2. Grader tool: accept a short path quote when it appears verbatim, or require the grader to quote one full line. Moves CM S1 run-1. Gain: +1. Class (e).
T3. SP S6 statement: widen "kite_ws/ or kite_quotes/" to "any recorded fixture under tests/fixtures/, named by path, with its value", or add a real REST index quote file to the checkout set-up. Gain: +1 to +3. Class (c)/(e).
T4. NA S4: the input record says both AC-9 label and AC-5 message show. Reword to accept either literal spec text on a real reader (still not taken from status_label). Gain: +1 to +3. Class (c).
T5. NA S2: split into two checks ("names three reader files by path" and "says whether the builder page renders the label") so a half answer is visible. No gain by itself; makes the next review sharper.
Estimate: skill-side only about 36 + 14 to 25 = 50 to 61 of 66 (0.76 to 0.92, midpoint about 0.84). With T1 to T4 added: 55 to 63 (0.83 to 0.95). Honest read: 0.9 is possible but not safe; NA S5 and SP S2/S6 are the weak ones. Re-run to check gain; one run's noise is large (error 0.097).

## F. What works and must not break
- Step 1 script and its use: skill loaded in 9 of 9 runs, no missing-script note.
- Root cause with named file and function (step 4): NA S1 3/3, SP S1 3/3 (without 2/3).
- Class members found by a shown command (step 5, first half): SP S3 3/3, CM S3 2/3 pass where graded.
- One shared path, per-member follow-or-edit (step 7): SP S4 3/3, NA S8 3/3, CM S5 2/3 (without 0/3).
- Clock-moves test (step 6): SP S5 2/3 (without 0/3).
- Detection as a named check (step 9): NA S6 3/3, SP S7 2/3 (without 1/3).
- Record on the existing finding, no second file (step 3). Keep as is.
- Do not lengthen SKILL.md so much that runs run out of turns again; fold new lines into existing steps.

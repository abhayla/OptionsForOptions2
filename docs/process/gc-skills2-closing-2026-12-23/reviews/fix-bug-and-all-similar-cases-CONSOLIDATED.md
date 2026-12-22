# Skill 5 fix-bug-and-all-similar-cases: consolidated change list (8 Dec 2026)

Score today (fixed grading tool): with skill 0.55 (36 of 66), without 0.50 (33 of 66). Target above 0.9 = 60 of 66.
Sources: first sheet (fix-bug-and-all-similar-cases.md) and Fable review (fix-bug-and-all-similar-cases-FABLE.md).
Verified by me: the real fix's own test (commit 6bac88cf5, frontend/tests/strategy-live.test.js:335 and :351)
asserts REQ-049 AC-5 on the status label, while case statement NA 04 says AC-5 "is not the FROM_ENTRIES label".

## Where the 30 lost points went
No answer at the turn limit 7 | class not widened to sibling fields 6 | proof went live or named no fixture 5 |
NA S4 statement contradicts the real fix 3 | third reader not opened 3 | existing check not run alone 3 | other 3.

## Test side (tool and cases)
T1. Turn cap 20 -> 30 for these three cases, both configurations; record model messages in run.json. +5 to +6 with S1.
T2. NA S4: accept either spec literal (AC-5 message or AC-9 label) on a real reader; drop the clause that says AC-5
    is not the label. +2 to +3.
T3. Split NA S2 into two statements (reader files by path; builder page sets but does not show the label).
T4. facts.md: look up a path that is not from the repo root by suffix; strip ":line"; add "function defined: yes/no".
T5. Statements: replace "the grader can check with a command" / "the trace shows" with "the answer shows the command
    and the line it printed"; widen SP S6's fixture folders to any recorded fixture under tests/fixtures/. +1.
T6. Quote rule: a quote of 20+ characters counts even if it has fewer than 3 words (file:line tokens). +1.
T7. The frozen copy's kit guard blocked the skill's own script in 3 of 3 NA runs: let the copy's guard fail open
    (its own rule) and show denials per case in the spread.
T8. Second grading of all 18 runs to measure grader noise; an independent check of the unseen cases for the same
    faults (counts only).

## Skill side (no case field, file, label or number may enter the skill)
S1. Budget line: about 20 messages; batch reads; create the report file with six headings by message 8; a last
    message that says what you will do next is not an answer. +4 alone.
S2. Step 5b "one level up": name the KIND, count every declaration of that kind with one command, paste the number,
    write "Siblings:" and whether the same fault reaches each. +4.
S3. Step 8 proof: a recorded fixture replayed through the fixed path; list tests/fixtures/ with one command, name the
    file from the root and the literal value; live data only as an optional second check, never the proof. +4.
S4. Step 5 member table: path from root | reads at line N | handles / sets but does not show / ignores (with line). +1 to +2.
S5. Step 2: run the named check alone and quote its own result line; open the test and say what it calls and what
    it never calls. +2 to +3.
S6. Step 3: extend the finding the task names; if two match, the one whose check should have caught this. +1.
S7. Step 6: assert a literal value, never "not None"/"no error"; one literal per spec line; desk task says
    "predicted red:"; every path from the repo root. +1.
S8. A checker script check_defect_report.py run before the final message (six parts, class command + number +
    Siblings, paths exist, test literal + spec id, fixture path + value, no "live" as proof, no "not yet"), with a
    self-test; every FAIL prints wording that passes. +3.
S9. Housekeeping: replace a self-test row in find_similar_findings.py that holds a case's finding id (a leak); drop
    the pointer to a rule file absent from the frozen trees; fold steps 9-11 into one "desk task" line.

Dropped from the first sheet: "never take the expected text from a field the server fills" (it would fail the real
fix's own test); "live data as a fallback after search" (three runs used that door).

## Expected score
Skill side only: about 0.79 (Fable) to 0.84 (first sheet). Skill and test side: about 0.88 (range 0.82 to 0.93).
Weakest after the list: NA S5, SP S6, SP S2 (0 of 6 today in both configurations).

# write-session-handover: changes after iteration 1 (task h4)

SKILL.md: 48 lines before, 55 after. Base of comparison: `without_skill`. Iteration 1: with skill 0.56, without 0.24 (graders); the checker's stricter reading 0.43 to 0.49 with the skill, 0.24 without.

| # | Change | Why | Cause (quoted) |
|---|---|---|---|
| 1 | SKILL.md step 4: top of the note also gives the number of commits over the base and the base id, counted by command | A with-skill note gave the head but not the count or base | ten-follow-ups with_skill, statement 1: "never says the branch holds 46 commits and never names main d387d4cd" |
| 2 | Step 6: a trigger that is a check names which check; "green" alone is not enough | Next session must know what to wait for | icsafe statement 6, checker item 3: "'merges on green' is the record, but the long database check is not named" |
| 3 | Step 8: the issue-or-filer rule covers any remainder that cannot finish, whatever the note calls it (partial, waiting, not started); "no issue yet" must name who files it with a title | The run called c25 "PARTIAL" and c56 "Not started", so the PARKED step never applied to them | icsafe with_skill, statement 2: "c25 is 'stays PARTIAL' (Q2) but no issue number or 'no issue yet' ... c56 appears only in 'Not started'" |
| 4 | Step 9: a skill or slash command with no command line is named by its file path and input; named files are checked with `ls` or `git ls-tree` | The run's NEXT said "Run the first sweep per rule I4" without naming the skill | standing-rule with_skill, statement 1: "NEXT step 5 says 'Run the first sweep per rule I4' with no command, slash command or skill file" |
| 5 | Step 11 made concrete and the `(proposed)` tag dropped: when the session edited files under a size cap, run the project's own check for that cap and write the figure; count by that check's rule | The with-skill run wrote "sizes, which were not measured" and cited the total of all rule files | standing-rule with_skill, statement 4: "'sizes, which were not measured'; cites 37509 bytes for all rule files". Real case: cases.md case 5, the final note added "9637 bytes against the 8192 cap" by hand. By the project's rule the figure is 9252 before and 10132 after (proof file) |
| 6 | Step 13: `(proposed)` tag dropped | Three with-skill runs ran the lint and quoted its last line | transcripts: "checks failed: 0 of 3" (two runs), "1 of 3" (one run) |
| 7 | Step 15 cut (commit the note with the work) | No run used it; step 14 already says to edit before the last commit | no grading or transcript mentions it |
| 8 | lint_handover.py: a PARKED item that says "no issue yet" passes when it, or the PARKED part as a whole, names who files it; "no issue yet" with nobody named, or an item with neither, still fails; a lead-in line naming the filer is not itself an item. Five new self-test cases | Skill step 8 allowed this form and the lint rejected it | ten-follow-ups with_skill transcript: "checks failed: 1 of 3 ... Six FAIL lines, all 'parked: item names no issue'"; checker item 11: "The lint should change". The corrected lint passes that run's file (`checks failed: 0 of 3`) |
| 9 | Statements: icsafe 02, 03, 04, 06; standing-rule 01, 02, 04, 05; ten-follow-ups 01, 04 corrected; standing-rule 06 added; `expected_outcome` of standing-rule gives 9252 / 10132 and the command | See `cases-and-statements.md`, round 3 table, one line of the real record per row | checker item 10 (i) to (iv), items 3 and 12 |

Not changed, and why:
- Steps 1, 2, 3, 5, 7, 10, 12, 14: no failure traced to them; step 12 (timers) stays `(proposed)` since no run showed it working.
- Statements kept: icsafe 01, 05; standing-rule 03; ten-follow-ups 02, 03, 05. The checker found them fair or only borderline; the thinnest pass (ten-follow-ups 03) is the grader's leniency, not the text.
- No sentence added that recites a case: no file, row, count or id of the three cases appears in SKILL.md.
- The standing-rule with-skill run missed the improve skill; step 9 states the general form (a skill has no command line: name its path) and does not name this project's skill.

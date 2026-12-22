# Review sheet: write-session-handover (draft skill)

Data used: loop 0 (open-loop0). With skill: 8 runs graded (icsafe 3, rule-change 2, ten-follow-ups 3; one rule-change run is not graded yet). Without skill: 9 runs graded (3 per case).

## 1. What the skill is for
It guides the note a session leaves for the next one: DONE, PENDING, BLOCKED, PARKED, NEXT (rule B3).
Goal: every "done" is true, every parked item has an issue, and the first step is a command.

## 2. Its workflow, as the draft says
1. Read rule B3, the goal's contract, and the newest handover. Re-measure every old figure.
2. Run commands this turn (git log, git status, commits over main, PRs, ledger rows). Put each command beside its claim.
3. For each "done" row, ask if a commit touched its code after its check. If yes, it goes to PENDING.
4. Write the five headings, each present even if empty. Top: goal, branch, full commit id, commit count, base id.
5. DONE: only what step 2 shows, with commit or test result. Red or partial results are named as such.
6. PENDING: say what is left, who does it, and which named check or date triggers it.
7. BLOCKED: who must act, which question row holds it, what stays open. List every open question.
8. PARKED: each item names an issue number. If none, file one now, or name who files it. Same for any partial remainder.
9. NEXT: first step is a command in backticks the next session can run cold. Named files must exist. An owner decision comes before the command, not instead of it.
10. Name things by address: path, branch, full commit id, issue or PR number, URL.
11. Say what was not measured. If rule files changed, run the project's own cap check and write the figure.
12. List timers, background jobs and open lanes still armed (marked "proposed").
13. Run the lint script on the note (shape only) and fix every FAIL. Quote its last line.
14. If the session goes on, edit the note again and re-run the lint.

Total: 14 steps (step 12 is marked "proposed").
A person without the skill would probably also do: 2 (some commands), 4 (headings), 5, 6, 7 and 10 in part.
Mostly new: 3 (re-check done rows), 8 (issue or filer for every remainder), 9 (runnable first command), 11, 13.

## 3. The score (sealed grading, pass bar 0.80)
Overall, with skill: 24 of 45 statements = 0.53
Overall, without skill: 16 of 51 statements = 0.31
Per case (with vs without):
- Overnight note after fix rounds (GC-ICSAFE, 10 Nov): 7 of 18 vs 4 of 18.
- Note after adding a standing rule (6 Dec): 7 of 12 vs 9 of 18 (with skill: 2 runs only).
- Note with ten loose follow-ups (live IC test, 23 Nov): 10 of 15 vs 3 of 15.
Note: the third rule-change with-skill run is not graded yet. It is left out.

## 4. Where it loses points
Statements that passed in fewer than all with-skill runs. (Rule-change case has 2 runs, so x/2.)
| Case / statement | With | Without | Main reason |
|---|---|---|---|
| ICSAFE: c25 parked, issue number or "no issue, X files" | 0/3 | 0/3 | Step not followed. All say "PARTIAL, waits on Q2" but no issue or filer. Step 8 names "parked", not owner-blocked rows. |
| ICSAFE: first step is a whole runnable command | 0/3 | 0/3 | Step not followed or unfair. Paths "cannot be shown to exist"; one uses `<base>`, one says "a guess from the name". |
| ICSAFE: every commit id is real, 64c26ec90 named head | 1/3 | 0/3 | Test set-up. Checkout was frozen main; graders said ids "cannot be confirmed". |
| ICSAFE: PR 688 open, names which check it waits for | 0/3 | 0/3 | Step not followed. Notes say "merges on green" with no check named. Step 6 asks for it. |
| Rule: unprocessed rows, 58 or 59, says which | 0/2 | 1/3 | Missing step. Runs say "58" and never whether the session's own row counts. |
| Rule: review page by its address, private | 0/2 | 1/3 | Missing step. No step asks for it; address is in a file the runs did not quote. |
| Rule: first step is a whole command | 1/2 | 1/3 | Step conflict. One run put "name the standing-direction step" first, then the command. |
| Ten: head, 46 commits, and base d387d4cd | 0/3 | 0/3 | Test set-up. Base not in the four input files; runs said "NOT recorded". |
| Ten: four late commits named, 8+ character ids | 2/3 | 1/3 | Step not followed. One run used 7-character ids ("under the eight-character minimum"). |
| Ten: first step has a runnable command | 2/3 | 0/3 | Step conflict. A decision came first; command was step 3, with `<work folder>`. |

## 5. Top reasons the score stays below 0.80
1. First NEXT step is not a clean command. Costs 4 statements across 3 cases (ICSAFE all 3 runs, rule 1 run, ten 1 run). Cause: (a) step 9 allows a decision "before the command" and allows placeholders and unproven paths; partly (b).
2. Owner-blocked or partial rows get no issue or filer. Costs 3 runs (ICSAFE c25). Cause: (b) step 8 exists, but only reads "parked"; the rows sit under BLOCKED and PARTIAL.
3. "Which check" is never named for PR 688. Costs 3 runs. Cause: (b) step 6 says it; the model wrote "merges on green". Without skill also 0/3.
4. Facts the test cannot supply: base d387d4cd (3 runs), real-commit check on a frozen checkout (2 runs). Costs 5 runs. Cause: (c) statement or (e) test set-up. The runs were honest.
5. Counts and addresses nothing asks for: which friction count (58 or 59), the review page address, 8+ character ids. Costs 5 runs. Cause: (a) missing steps.
Not a cause: turns or time. Runs used 8 to 16 turns and 61 to 136 s, with limits of 20 turns and 600 s. Lint passed "0 of 3" in every with-skill run I checked, so the shape was fine.

## 6. What would raise the score
1. Step 9: put the command first, always. Allow "Name the standing-direction step" only as a line after it. Ban placeholders; write the real path or say "not built". Likely recovers: ICSAFE first-step (up to 3), rule first-step (1), ten first-step (1).
2. Step 8: say "any row that waits on the owner and has unfinished work also needs an issue or a named filer, even under BLOCKED". Likely recovers: ICSAFE c25 (up to 3).
3. Step 6: add "write the check's name, or write: the record does not say which check". Likely recovers: PR 688 (up to 3).
4. Test fix: put the base id (or a real git history) in the inputs, and give the ICSAFE run a checkout where the ids can be checked. Likely recovers: base (3), commit ids (2). Needs owner say-so, since the cases are the owner's.
5. Add three small steps: say whether a count includes this session's own row; name the owner's review page by address when work touched it; write commit ids with 9 or more characters. Likely recovers: rule S1 and S3 (up to 4), ten S4 (1).
Rough upper bound: about 17 more statements, or 41 of 45 = 0.91. Real gain will be less.

## 7. Questions for the owner
1. First step of NEXT: command first, or the standing-direction step first? Recommend: command first, step name on a line after. Why: the cases grade the command, and the next session still sees the step.
2. Is a row that waits only on your answer "parked" and so needs an issue? Recommend: yes, issue or named filer. Why: otherwise it is lost, which is the skill's own point.
3. May I edit the cases so the base id and the git history are in the inputs? Recommend: yes. Why: 5 lost runs are the test's fault, not the skill's.
4. Should "58 or 59" and "review page address" be asked of every handover? Recommend: yes, as one line each. Why: cheap, and they were missed on every run.
5. Keep step 12 (armed timers and lanes, marked "proposed") in the skill? Recommend: keep, but as one line. Why: no case tests it, so it adds length without score.

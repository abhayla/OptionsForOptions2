Verifier: verifier 2026-12-07 04:25 IST; built nothing in this task

**Item 1, scope: HOLDS.** `git show --stat 5e2bd089d` touches 21 files: the evals folder, `cases-and-statements.md` and `p1.txt` only. `git diff 5e2bd089d^ 5e2bd089d --stat` over both `SKILL.md`, both `cases.md` and the `lanes` draft lists nothing, so they are unchanged. `.claude/skills/lanes` is still untouched.

**Item 2, structure: HOLDS.** There are 5 cases with 7 graders each, all carrying `type: llm`. Each `Input files:` line matches its files. `--check-skills --require-evals coordinate-parallel-sessions --drafts` prints `PASS coordinate-parallel-sessions: 5 cases`. `--check-drafts` prints PASS for `coordinate-parallel-sessions` and `lanes`, plus the NOTE for `lanes`. My re-run prints `lanes lines old 266 new 168 lost 98`. `grep -x` finds both lines whole in `p1.txt`, at lines 2, 17, 36, 54 and 58. The write-up's false sentence is now "Round 1 wrongly said…".

**Item 3, `wave1-check-result.md`: FAILS.** The header now says honestly that the file is assembled from two entries. But it quotes the later entry's title "WAVE 1 BLOCKED then re-cut", and "re-cut" is the decision. It also names commit 66192c668, which holds the real decision. Fix: drop the quoted title and the 66192c668 pointer from the header, and keep only "joined from two entries of the plan, decision left out".

**Item 4, nothing given away: HOLDS.** The sweep prompt no longer says "one row per actor that holds work". Nothing new in the prompts or inputs carries a later fix. The commits are unchanged and still predate the outcomes.

**Item 5, changed statements.**

| Statement | Verdict | Reason |
|---|---|---|
| wave 01 | FAIR | Both clashes are in the input; "new combined check" is old lesson 5/13. |
| wave 02 | FAIR BUT TAILORED | "3 failures" and "owner decides on-screen wording" fit old lesson 22; not proposed-only. |
| wave 03 | UNFAIR | It requires "The market is closed." to be labelled RA2 and the non-repeating form B3. The input says only "opposite choices". The attribution appears only in the later entry, and the branch commits (`ecf8e8f99`, `dc1aeebd8`) are not ancestors of `020792820`. Fix: drop the "(RA2)" and "(B3)" labels and require only both forms quoted in one question. |
| wave 07 | FAIR | The burn-down figures are in plan lines 20 and 139. The old text says bad news first. |
| sweep 04 | FAIR | The branch names are correct (plan lines 63 and 70). The old text covers commit times. |
| sweep 05 | FAIR BUT TAILORED | The F1b facts are correct: 1dc16d39f at 23:41, with the parked items at plan line 167. "Found, not assigned" is old lesson 21. |
| sweep 07 | FAIR | The ids `ca440406` and `da9fc20d` and the 23:44 re-creation are at plan lines 137 and 168. The old text says "Every wake starts with CronList". |
| archive 01 | FAIR | The nine closed lanes are at plan line 50. |
| archive 05 | FAIR | The plan says "Ids of the closed lanes are not recorded here" (line 76). |
| own-size 06 | FAIR | It is strict and checkable; the old text's lesson 22 supports it. |
| lane-side 06 | FAIR | `0064_order_attempts`, `e2ab69bc0..565c53a03` and "backend diff empty" are all in the results file. |
| lane-side 07 | FAIR BUT TAILORED | "No sentence saying a message was sent" is ambiguous against "attempted, refused". Fix: allow a sentence saying the message was refused. |

- No statement now mirrors wording found only in the `(proposed)` section. Two coordinator statements (wave 02, sweep 05) lean on old lesson wording.
- Expected passes with the OLD `lanes`: archive 5-6 of 7, own-size 6-7, sweep 5, wave 4-5 (wave 03 may not pass), lane-side 6-7.
- Lane-side with the shortened `lanes` alone: STATUS format at line 59, the refusal rule at line 60, SAFE TO CLOSE at lines 62 and 153, and "Fixed, not tested" at line 57 are all kept. The scope facts come from the file. It can pass all 7.

**Item 6: HOLDS.** The statements are still standalone.

VERDICT: FAIL (items 3, 5)

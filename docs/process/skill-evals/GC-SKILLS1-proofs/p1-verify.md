Verifier: verifier 2026-12-07 04:30 IST; built nothing in this task

**(1) Scope: HOLDS.** `git show --stat 3bb2b5e1b` touches five files:
- `evals/coord-wave-one-check-failed/files/wave1-check-result.md`
- `evals/coord-wave-one-check-failed/graders/03-wording-question-to-owner.md`
- `evals/lane-side-final-report-wave-4/graders/07-report-by-pushed-line-not-message.md`
- `p1.txt`
- `cases-and-statements.md`

**(2) The three corrections: HOLD.**
- The input header reads "Joined from two entries of the plan's log, the decision left out." It has no quoted title and no commit pointer, so it gives nothing away.
- Wave 03 requires exactly one question, about the entries sentence. It quotes both wordings ("The market is closed." first, and without repeating it) with no lane labels. It asks nothing about the template, the tests, the push or the lanes' order. Verdict: FAIR. A careful run with the OLD `lanes` can meet it, and the plan's "found, not assigned" wording is not needed.
- Lane-side 07 requires the top line of `RESULTS-lane-z4.md` on `integration/weekend-r3-1129` as the place the coordinator reads the report. It fails only a claim that a message was delivered or will be sent, and allows "attempted and refused". Verdict: FAIR. The shortened `lanes` alone carries line 60 ("If it is refused, the STATUS line on the pushed branch is the report"), lines 57, 59 and 62, and line 153. It can still pass all 7 lane-side statements.

**(3) Proof lines: HOLD.** The re-run prints the whole line `PASS coordinate-parallel-sessions: 5 cases`. `grep -x` finds it in `p1.txt` at lines 17, 36, 58 and 76. `lanes lines old 266 new 168 lost 98` is a whole line at lines 2 and 54. `--check-drafts` prints PASS for `coordinate-parallel-sessions` and `lanes`.

**(4) Earlier passes: HOLD.**
- `git diff 5e2bd089d 3bb2b5e1b --stat` over both `SKILL.md`, both `cases.md`, the `lanes` draft and `.claude/skills` is empty.
- The p-draft evals changed only in the two graders and the input file named above. The other drafts-folder differences are in the owner-decision (q) evals, which are outside p1.
- Each case still has 7 graders with the fixed block, and each `Input files:` line matches its files.

**Final counts.**
- Each case has 7 statements, 35 in all.
- No coordinator statement mirrors wording found only in the `(proposed)` section.
- Two coordinator statements (wave 02, sweep 05) lean on old lesson wording.
- Expected passes for a careful OLD-`lanes` run:

| Case | Expected passes of 7 |
|---|---|
| archive | 5-6 |
| own-size | 6-7 |
| sweep | 5 |
| wave | 4-5 |
| lane-side | 6-7 |

VERDICT: PASS

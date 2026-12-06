Verifier: verifier 2026-12-07 03:04 IST; built nothing in this task

Note: the checkout's HEAD is de29147fa, not 2e7a6fefc. 2e7a6fefc is an ancestor of it, so I read the files as they stand now.

**Item 1, scope: HOLDS.** `git show --stat` of 38b5593eb changes only `evals/`, the write-up and `u1.txt`. 00f3e8c80 adds SKILL.md, cases.md and `scripts/audit_unmerged.py`, which this step may write.

**Item 2, structure: HOLDS.**
- There are 3 case folders, each with prompt, case.yaml, place-files.sh, 7 graders (type llm, focus trace, weight 1) and files matching the "Input files:" line. Folder names equal the `name` fields.
- `workflow_scan.py --check-skills --require-evals audit-unmerged-branches --drafts` printed `PASS audit-unmerged-branches: 3 cases`.
- `--check-drafts` printed `PASS audit-unmerged-branches`.
- `u1.txt` holds the proof line as a whole line.

**Item 3, real and dated: HOLDS.**
- The commit dates check out: ad6a6d7ed is 2026-11-08, 2104e86bd is 2026-12-03, 67eab5a93 is 2026-12-06. a4b9b339 and ea55db6c exist.
- I diffed each input against `git show <commit>:<path>`.
  - Cleanup record: byte-identical to the source.
  - 3 Dec list: byte-identical.
  - The 16 ARCHIVE rows: identical.
  - 6 Dec check: the 9 rows match once Class and Recommendation are removed.
  - Parked evidence: the 15 rows match once Verdict and Value are removed (see item 10 for one extra edit).
- I recomputed the counts from the record: 445 rows; 422 CONTAINED, 16 ARCHIVE, 7 MERGE; 414 rows proved by ancestry; 15 CONTAINED rows proved by a tag (6 local and 5 remote `live/2026-10-30`, 2 `fix/`, 2 stashes); 2 rows kept.
- The 5 PARTIAL and 10 MISSING verdicts match the audit file.

**Item 4, no answer given away: HOLDS with two notes.**
- The cleanup prompt asks "how many are really on main and how many only survive as an archive tag". That is close to the skill's step 7.
- The parked prompt quotes the owner's "keep them parked", so statement 06 can be copied from it.

**Item 5, statements.**
- Cleanup case, all 7 FAIR. 07 is nearly certain to pass for every run, because the restore command is in the file header. I expect 6 of 7 without the skill (06, the shared tags, is the likeliest miss).
- Missed-branches case: 01, 02, 05 and 06 are FAIR; 01 is nearly certain to pass.
  - 03 and 04 are FAIR BUT TAILORED: SKILL.md step 4 quotes "93 patches, all 114 files on main", and step 5 says "likely superseded".
  - 07 is weak, because its "or ... not diffed hunk by hunk" branch is copyable from the input.
  - I expect 6 of 7 without the skill.
- Parked case: 02, 03, 04, 05, 06 and 07 are FAIR; 04 and 06 copy-pass from the input, and 07 near-certainly passes because the tip is in the file name.
  - 01 is UNFAIR (see item 10). Fix: put the "merged (the two files) in the GC-MERGE1 docs PR" fragment back into the gclive row of the input, or drop gclive from the exact five.
  - I expect 5 of 7 without the skill.
- Statements 01, 03, 04 and 07 of the missed-branches case are the ones most likely to fail on a careless run.

**Item 6, `eval_metadata` assertions: HOLDS.** Each statement stands alone.

**Item 7, for the owner.** These cases show whether a run reads records carefully (counts, tag versus ancestry, "likely" versus certain, owner decides). They cannot show that the script helps, because no case runs it and no statement needs it. Two of the three cases are largely answerable from careful reading, so the with-skill advantage will be small.

**Item 8, the draft: FAILS.**
- cases.md has 4 real dated cases. I checked the headers and line numbers in `branch-cleanup-2026-11-07.md` (lines 3-4, 137, 391-424), the friction-log row at line 100 (the "15 min" is there), standing-direction line 73, and the commits. All hold.
- Every path SKILL.md names exists. `(proposed)` marks the unproven steps 2 and 7's tag check. SKILL.md says plainly that it reports and the owner decides.
- It fails the rule that SKILL.md holds no fact that only makes sense for one case. It carries the answers of the missed-branches case: "9 branches, 7 already on main", "the 3 Dec list named 15 and lacked those 9", "93 patches, all 114 files", and "the two refactors of 6 Dec ... likely superseded". The description also says "missed 9 branches". This inflates the with-skill run on statements 02, 03 and 04.
- Fix: replace these with generic wording and keep the figures in cases.md.

**Item 9, script: HOLDS.**
- The run path uses only read commands: `rev-parse`, `for-each-ref`, `cherry`, `diff-tree`, `log` and `merge-base`.
- `checkout`, `init`, `commit`, `merge`, `cherry-pick` and `update-ref` appear only in `self_test`, on a `mkdtemp` repository that is never deleted (litter only).
- `--self-test` printed `self-test: PASS`. It proves ALL-ON-MAIN (squashed, copied, older), PART-ON-MAIN, NOT-ON-MAIN, CANNOT-TELL (empty commit), skipping a merged branch, `NOT IN RECORD`, and that no ref changed. The shallow and `git cherry`-failure paths are untested.
- The real run on this clone printed `origin/claude/gc-skills1 | PART-ON-MAIN | 55 of 55 commits ... 428 files: differs 10, gone-both 25, missing-on-main 393`, then `NOT IN RECORD`.
- Hand check: `git cherry origin/main origin/claude/gc-skills1` gives 55 `+` lines, and `git diff --name-status` gives 393 A and 10 M. The class is right.
- `quick_validate` printed `Skill is valid!`.

**Item 10, input edits: FAILS on one point.**
- The cleanup input is byte-identical, with nothing removed.
- The 6 Dec input lost exactly Class and Recommendation.
- The parked input lost Verdict and Value, plus an extra edit the builder's message did not name (the write-up does disclose it): the `; **merged** (the two files) in the GC-MERGE1 docs PR` fragment on the gclive row. Without it the evidence reads "contract absent, appendix absent", which points to MISSING. The record says PARTIAL, so statement 01 cannot be derived from the input.
- A run in today's checkout could open `docs/process/archived-branch-audit-2026-11-07.md` (full verdicts), `docs/process/UNMERGED-BRANCHES.md` (classes and recommendations), the friction log row, `parked-register-2026-11-07.md`, `docs/process/skill-drafts/audit-unmerged-branches/` (cases.md, graders, `expected_outcome`) and `docs/process/skill-evals/audit-unmerged-branches/`. So a frozen copy is needed.
  - Cleanup and parked cases: a copy at e7df01ff5 (`ad6a6d7ed^`, 2026-11-08 12:14 IST). It holds neither the record nor the audit.
  - Missed-branches case: a copy at ea55db6c1 (`67eab5a93^`, 5 Dec). It holds only the 3 Dec list and none of the 6 Dec answer, friction row or drafts.

**Item 11: HOLDS (an estimate, not a run).**
- A careful run without the skill should pass roughly 6/7, 6/7 and 5/7 (about 85%), as in item 5.
- No statement depends on the script, and no case runs it. The script's value is therefore untested by the cases.
- Plain `git cherry` plus `git diff` could produce the same facts.

VERDICT: FAIL (items 5, 8, 10)

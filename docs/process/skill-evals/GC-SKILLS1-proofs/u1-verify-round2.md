Verifier: verifier 2026-12-07 03:11 IST; built nothing in this task

Round 2 re-check of `audit-unmerged-branches` (u1). The checkout HEAD is 210e075e8. I re-checked each round-1 fault against the files as they stand now.

**Item 8, SKILL.md holds no case facts: HOLDS.**
- Command: `grep -n -E "93|114|\b445\b|a4b9b339|ea55db6c|67eab5a93|2104e86bd|ad6a6d7ed|gc6|modular|leg-door|r2-named|8090|archive/" SKILL.md`. It returned no match (rc=1).
- The description now says "a hand-made list can miss branches".
- The step 4 example reads "12 patches, all 30 touched files". Neither number appears in any case.
- Steps 5, 7 and 8 are generic.

**Item 10, parked input: HOLDS.**
- A script compared the 15 input rows with `git show ad6a6d7ed:docs/process/archived-branch-audit-2026-11-07.md`, minus the Verdict and Value columns. Result: `15 rows, diffs 0`, so the gclive row's `**merged** (the two files) in the GC-MERGE1 docs PR` is back.
- The cleanup input is still byte-identical to its source (`cmp` clean).
- Statement 01 for gclive is now derivable. The evidence says the files were absent at the tip and later merged, which reads as partial.

**Item 5, statements.**
- Missed-branches 03 (patch counts set against files, with the 8 shared patches): FAIR. The input has "shares its first 8 patches" and the 93 and 63 counts.
- Missed-branches 04 (not stated as fact, with main's newer edits as the reason): FAIR. The reasons are in the input, and no wording is taken from SKILL.md.
- Missed-branches 07: NOT CHECKABLE. It requires the answer to say the 15 listed branches "were not part of the 6 Dec check". The input is only an extract of 9 rows, and the real check ran `git cherry` against origin/main, so it may well have covered them. Fix: reword to "the extract says nothing about the 15 listed branches; their counts are as of 3 Dec; the seven rest on the input files, not a fresh run".
- Parked 04 (16 rows for 15 branches): FAIR. It is true: gclive appears twice with sha c197aee3d5be and one tag. It cannot be copied from the prompt or input.
- Parked 06 (352-1-next-day and net-roundtrip share `next_day_resolution.py` and #352): FAIR. It is true in the input rows and cannot be copied.
- Cleanup 07 (restore command plus the D: bundle as a local fallback): FAIR. It is true (record line 6) and needs inference about where the bundle lives. The input does hold the path.
- Near-certain passes per case: missed-branches 01 and 06 (two); parked 07 (one); cleanup 04 (one). That matches the builder's list.
- The cleanup prompt now asks "whether it is true that all 445 rows are merged". That is only a mild lean toward "no". The parked prompt no longer quotes the owner. Neither gives an answer away.

**Item 10 follow-up, frozen commits: HOLDS.**
- `git ls-tree -r --name-only e7df01ff5` shows no cleanup record, audit, `UNMERGED-BRANCHES.md`, `skill-drafts` or `skill-evals`. `docs/process/friction-log.md` does not exist at that commit.
- At ea55db6c1, `UNMERGED-BRANCHES.md` is identical to the 3 Dec input, the friction log has 0 hits for 2026-12-06, and there are no GC-SKILLS1, improve-pass, `skill-drafts` or `skill-evals` files.
- The two 8 Nov records at ea55db6c1 mention none of the nine branch names (0 hits each). They give nothing away.
- The modular-doors design docs at ea55db6c1 are legitimate project history. RESULTS.md line 464 says the plan was "superseded" by `PLAN-phases-3-8.md`. That is about the plan, not the branch's content.
- One condition: the write-up does not say how the copy is made. If it is a clone or worktree, later commits stay readable through `git show ad6a6d7ed:...`. Use a `git archive` export with no `.git`.

**Item 9, script and checks: HOLDS.**
- `--self-test` printed `self-test: PASS`, and `ls /tmp/audit-unmerged-selftest-*` shows 0 folders left. The script now has `shutil.rmtree` in a `finally` block.
- `quick_validate` printed `Skill is valid!`.
- `--check-skills --require-evals audit-unmerged-branches --drafts` printed `PASS audit-unmerged-branches: 3 cases`, and `--check-drafts` printed `PASS audit-unmerged-branches`.
- `u1.txt` line 2 is exactly `PASS audit-unmerged-branches: 3 cases`.

**Write-up sections: honest, with one gap.** "How the runs must be made" and "What these cases cannot show" state plainly that no case runs the script, that careful reading suffices, and that the skill's advantage will be small. The gap is the frozen-copy method described above.

**Fresh estimate without the skill.** Count of statements out of 7 that a careful run passes:
- Cleanup: 6.
- Missed-branches: about 6 (07 is shaky as worded).
- Parked: 5 to 6.

The skill can add little on these tasks. I judge a 0.20 gain unlikely, since the no-skill rate is probably around 0.80 and the with-skill rate cannot exceed 1.00. The most that is realistic is about 0.10 to 0.15, from the "no fact copied" statements (cleanup 06 and 07, parked 03 and 05).

VERDICT: FAIL (item 5: missed-branches statement 07)

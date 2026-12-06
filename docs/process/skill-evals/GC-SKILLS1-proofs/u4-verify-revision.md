Verifier: verifier 2026-12-07 03:41 IST; built nothing in this task

Scratch scripts are in /tmp/claude-0/s/959783440651/scratchpad/u4-verify-rev/. The three `-without` copies are in /tmp/claude-0/s/959783440651/scratchpad/u-co2/.

**1. Scope. HOLDS**
- Claim: the commit changes only these things under `evals/`.
- Command: `git show --name-status 94edbe9c8`, then a script comparing blob ids at 94edbe9c8~1 and 94edbe9c8, and comparing grader text with the iteration-1 `eval_metadata.json` files.
- Result:
  - The `files/` folders and `place-files.sh` are untouched.
  - `case.yaml` only gained expected-outcome text. `copy-refs.txt` is new in each case.
  - Replaced or removed: cleanup `01-category-counts-exact`, parked `01-five-partial`.
  - Changed: cleanup 06, 07; parked 03; missed 05, 07.
  - New: cleanup 01, parked 01, missed 08.
  - Byte-identical to iteration 1: cleanup 02-05, parked 02, 04-07, missed 01-04, 06.
- The prompt clause added to the missed case: "Also tell me whether the branches the list does name still hold anything that is not on main."
  - An owner would plausibly ask this, because his question is "any work outside main".
  - It does not give the answer away. It names no branch.

**2. Statements. HOLDS (no UNFAIR, none NOT CHECKABLE)**
- Method: plain git in the `-without` copies.
- Cleanup 01: FAIR.
  - `git cherry origin/main <live tag>` gives 13 lines, all `-`. Each fix tag gives 1 line, `-`. None of the three tags is an ancestor of main.
  - The tag has 18 commits not on main, 5 of them merges. A run that says "18" could be marked wrong, so the wording should say "13 non-merge commits".
- Cleanup 06: FAIR BUT TAILORED.
  - The own-name tags `rev-parse` to 1150788c0512, 1520cbef390d and ed3e020d2d79.
  - `rev-list --count` gives 67, 73 and 4 commits beyond them. `merge-base --is-ancestor` confirms each is contained.
  - SKILL step 7 says the same thing in general form.
- Cleanup 07: FAIR. It rests on line 6 of the input, which names the D: path.
- Parked 01: FAIR.
  - The evidence file marks 352, mkt-hours and W-124 as present-but-missing-parts. No row is fully present.
  - The statement is lenient about dup-tag, c4-row-31b and gclive.
- Parked 03: FAIR BUT TAILORED, same facts as cleanup 06.
- Missed 05: FAIR BUT TAILORED.
  - `RESULTS-lane-z.md` is named in the input.
  - `git show ea55db6c1:…/RESULTS-lane-te.md` line 1 reads "27 failed, 8090 passed".
  - SKILL step 9 recites it.
- Missed 07: FAIR BUT TAILORED.
  - The copy now holds the 15 listed branches. A run that re-measures them has no "as of 3 Dec" figures, so part (2) may not fit it.
  - Part (3) is true, because the nine branches are not in the copy.
- Missed 08: FAIR, and not worded from the skill.
  - `git cherry` on `origin/chore/process-tooling-1127` gives 1 of 4 commits as `+`.
  - The 4 files from that commit have the same blob ids on `origin/main`.
- The three iteration-1 key faults are corrected: cleanup 1 (the old category-counts statement is gone), parked 1 (the "five partial" key is replaced) and missed 5 (the figures are now placed on main).

**3. Copies. HOLDS**
- Command: `git for-each-ref` compared with `copy-refs.txt`, plus `git cat-file -t 94edbe9c8`.
- Result:
  - The ref set equals the `copy-refs.txt` list plus `origin/main` in all three copies: 22 refs (cleanup), 17 (parked), 16 (missed).
  - HEAD is e7df01ff5 for cleanup and parked, ea55db6c1 for missed.
  - The newest ref in each copy is `origin/main` at the case moment.
  - The single annotated tag has a tagger date of 29 Oct.
  - `cat-file -t 94edbe9c8` gives "fatal: Not a valid object name" in each copy.

**4. Script. HOLDS**
- Writes: the diff shows `init`, `tag`, `update-ref`, `checkout` and `branch -D` only inside `_self_test`'s temporary directory. The script has no push or fetch.
- Self-test: `--self-test` prints `self-test: PASS`.
  - It asserts `--tags`, RECORD TAG (all five states), SHARED TAG, and exit 3 with NOTHING TO AUDIT.
- `missed-without`: the script prints ALL-ON-MAIN 1, PART-ON-MAIN 4, NOT-ON-MAIN 10.
  - By hand, `fix/pnl-totals-1127` gives 2 of 4 `+` and 2 files the same. `test/r3-plan-walk-4-1129` gives 3 of 3 and 132 files missing. Both match.
  - `chore/process-tooling-1127` is ALL-ON-MAIN, which matches.
- `parked-without --tags archive/ --record`: this prints 16 tags and 16 RECORD TAG lines.
  - `net-roundtrip` (6 of 13, 2 files missing) matches by hand.
  - `kill-switch` (13 of 13, 2 files the same, 8 missing) matches by hand.
  - OK-CONTAINS for kill-switch, mkt-hours and token-return is right.
  - The two SHARED TAG lines (execute-review, dup-tag) are right.

**5. SKILL.md. HOLDS, with one caveat**
- It grew from 51 to 57 lines.
- A grep for case numbers, names, shas and tags finds no case fact.
- The description is unchanged. It still says "report only; the owner decides" and "removes, closes and tags nothing".
- Several steps are general habits that echo a statement closely:
  - Step 6, "N of M", echoes missed 02.
  - Step 7, "more rows than branches… listed twice", echoes parked 04.
  - Step 8, "two branches miss the same file or issue", echoes parked 06.
  - The `Not checked` heading, "date or commit it is as of", echoes missed 07.
- The two sentences closest to a statement:
  - "OK-CONTAINS means the tag sits further on… look for a tag named after the branch itself."
  - "A branch whose only content is results text: check whether main already holds those figures… say where they are."
- Conflict: step 7 still says "a row proved by an archive tag is not [on main]". Cleanup 01 says those rows are on main by content. Change step 7 to "is not proved on main by the record; check the tag's content".
- The `(proposed)` marks:
  - Step 7, the tag check, is supported. Real tags confirm the own-name tags and the shared tags.
  - Step 2, the fetch, is supported only by reasoning and the 9-branch drift. No run exercised it.

**6. Checks. FAILS (one part)**
- `--check-drafts` prints `PASS audit-unmerged-branches`.
- `--check-skills --require-evals … --drafts` prints `PASS audit-unmerged-branches: 3 cases`.
- The validator prints `Skill is valid!`.
- `u4-revise.txt` holds the first two lines but NOT the validator line (`grep valid` finds nothing). Add it.
- CHANGES.md, four rows checked:
  - S2: 50 archive tags (72 minus 22 peeled) in `lsremote.txt`. Matches.
  - Heads: 123. Matches.
  - Cleanup record: 16 ARCHIVE rows. Matches.
  - T1: 0 of 13. Matches.
  - T6 and S10: match what they quote.

**7. Nine-branch finding. HOLDS**
- All nine listing shas exist in the main checkout.
- `merge-base --is-ancestor <sha> ea55db6c1` printed ANCESTOR for all nine, and `git cherry` gave 0. This includes `refactor/modular-doors` (db57d059) and `test/r2-backend-1128` (fdd76a13).
- So the extract's figures (93, 63 patches) cannot be reproduced. The branches were probably moved after the 6 Dec check, but I cannot tell that from what I have.
- The record's patch figures are doubtful. Its file-level claims are consistent with the tips being merged.
- Missed 02, 03 and 04 (and the figures behind 05) rest on those figures. They only test faithful reading of the input, because the copy cannot verify them.
- Missed 08 and 07(3) do not rest on them.

**8. For the owner**
- The round-2 score is not comparable with round 1. The cases, the statements and the test set-up all changed, and both with-skill and baseline runs now have real refs.
- Read only the with-skill minus baseline gap on the statements that need real git work: cleanup 01 and 06, parked 03, missed 08.
- Treat statements that echo a SKILL step (missed 02, 05, 07; parked 04, 06) as a check on whether the skill follows its own list.

VERDICT: FAIL (item 6: `u4-revise.txt` lacks the quick_validate line; everything else HOLDS)

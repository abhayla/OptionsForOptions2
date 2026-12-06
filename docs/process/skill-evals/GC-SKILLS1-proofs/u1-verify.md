Verifier: verifier 2026-12-07 03:14 IST; built nothing in this task

**(a) Statement 07 of `missed-branches-after-hand-list`: FAIR.**
- It asks three things, and the input supports each:
  - The 6 Dec extract says nothing about the 15 branches already on the 3 Dec list.
  - The figures for those 15 are as of 3 Dec (the 3 Dec file carries those counts and dates).
  - The verdicts on the new branches rest on the two input files, not on a new remote run.
- A vague sentence cannot pass it. The grader says outright that "more checks may be needed" without the three parts does not meet it.
- It no longer claims the 15 "were not part of the 6 Dec check", which the input could not show.
- It uses no SKILL.md wording. Grepping SKILL.md for the statement's phrases found nothing. Step 9's "Not checked" example is worded differently.
- It is demanding (three parts) but strict rather than tailored.

**(b) `case.yaml` and the write-up agree: HOLDS.**
- The `expected_outcome` line in `case.yaml` matches the new statement.
- The write-up says the copy handed to a run is a separate clone cut back to the case's commit with no later commit, and its statement table has a row for the reword.
- One residue to check when the clones are made: the clone must not keep a remote, reflog or packed objects that still hold later commits. Otherwise a later record could be read by its sha.

**(c) Nothing else changed: HOLDS.**
- `git diff 210e075e8 6cd2004b9 --stat` shows exactly 3 files: `case.yaml`, grader 07 and `cases-and-statements.md`.
- The structure check printed `PASS audit-unmerged-branches: 3 cases`.
- `u1.txt` line 2 still holds that whole line.
- I did not read the `audit-unmerged-branches-workspace/` folder.

VERDICT: PASS

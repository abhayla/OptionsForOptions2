---
name: audit-unmerged-branches
description: Use this skill whenever someone asks which remote branches still hold work that is not on main, whether any work is left outside main, whether a branch can go, what an unmerged-branch list should contain, or whether `docs/process/UNMERGED-BRANCHES.md` is complete. Also use it before a session writes or trusts any list of left-out, parked or archived branches, and when a branch clean-up record needs checking. It runs a read-only script that counts the commits with no patch-equivalent on main and checks whether the files they touch are already on main, then writes one class per branch with evidence. `git cherry` alone overstates what is missing, and a hand-made list missed 9 branches. It reports and proposes; the owner decides what is removed or closed.
---

# Audit unmerged branches

Two checks are needed for every branch, because each alone is wrong: `git cherry` counts patches, so work that landed
by a bundled commit or a copy still shows as missing (the 6 Dec 2026 run: 9 branches, 7 already on main); a hand list
misses branches (the 3 Dec list named 15 and lacked those 9). The owner needs one table he can act on, with the
evidence in it. This skill reports. It removes, closes and tags nothing.

## Steps
1. State at the top: "report only; the owner decides what is removed or closed". Branch removal was always the owner's
   call (`docs/process/UNMERGED-BRANCHES.md`, last line; commit 67eab5a93), and the answer's proposals must read as
   proposals.
2. Run `git fetch origin` yourself and note the `origin/main` short sha. The script reads the refs it finds and never
   fetches, so a stale ref gives a stale audit. (proposed)
3. Run `python <this skill's folder>/scripts/audit_unmerged.py --repo <checkout> --record docs/process/UNMERGED-BRANCHES.md`
   (`scripts/audit_unmerged.py --self-test` proves the classes on a throwaway repository). One line per branch not merged
   into `origin/main`: class, commits with no patch-equivalent, and the touched files counted as same, older-on-main,
   missing-on-main or differs. It also prints `NOT IN RECORD` for each branch that is not fully on main and that the
   record never names.
4. Read the class as follows. ALL-ON-MAIN: every touched file is on main in the same or a newer form, so the patch
   count is not missing work (93 patches, all 114 files on main). PART-ON-MAIN and NOT-ON-MAIN: name the files that
   are not on main; these are the branches the owner has to decide on. CANNOT-TELL (empty commits, a shallow clone,
   no common history): say so and read the branch by hand; never fold it into another class.
5. Say "likely" for any ALL-ON-MAIN branch whose files differ from main's and that nobody diffed hunk by hunk (the
   two refactors of 6 Dec were "likely superseded", not certain). Certain needs the same file content, or the named
   functions found on main with file and line.
6. List the `NOT IN RECORD` branches first. The record is incomplete wherever the script names a branch the record
   lacks; say how many, and propose the rows to add.
7. For a clean-up or archive record, count by what the proof is. A row proved by "ancestor of origin/main" is on
   main; a row proved by an archive tag is not, it is only restorable. Give both counts, and check that each
   archived branch has its own tag: rows that share another branch's tag make the restore uncertain until
   `git ls-remote --tags origin` shows the tag and its sha. (proposed for the tag check)
8. For parked or archived branches, give the verdict at a named tip (PRESENT, PARTIAL or MISSING), the evidence as
   `file:line` or "absent", the open issue, and the resume tag. A PARTIAL names what is missing. A verdict holds for
   that tip only; say which.
9. Write the answer with these headings:
   ```
   ## Result      counts per class, main sha, "report only"
   ## Table       | Branch | Class | Patches | Files (same/older/missing/differs) | Evidence | Proposal for the owner |
   ## Not in record
   ## Needs the owner's word   each proposed removal or close, as a question
   ## Not checked  e.g. branches of the old list not re-run, hunks not diffed, remote not fetched
   ```
   A branch with only results text gets the choice "keep the figures or not", since removal drops them.

## Never
- Remove, close or tag a branch, send one to the remote, or write "removed" for one you did not remove.
- Call a branch missing work from its patch count alone, or call it covered without the file evidence.
- Hide a branch the script could not read: CANNOT-TELL is an answer, and a branch absent from the output is not clean.

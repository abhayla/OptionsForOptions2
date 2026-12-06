---
name: audit-unmerged-branches
description: Use this skill whenever someone asks which remote branches still hold work that is not on main, whether any work is left outside main, whether a branch can go, what an unmerged-branch list should contain, or whether a hand-kept list of unmerged branches is complete. Also use it before a session writes or trusts any list of left-out, parked or archived branches, and when a branch clean-up record needs checking. It runs a read-only script that counts the commits with no patch-equivalent on main and checks whether the files they touch are already on main, then writes one class per branch with evidence. `git cherry` alone overstates what is missing, and a hand-made list can miss branches. It reports and proposes; the owner decides what is removed or closed.
---

# Audit unmerged branches

Two checks are needed for every branch, because each alone is wrong: `git cherry` counts patches, so work that landed
by a bundled commit or a copy still shows as missing; a hand list misses branches that were never written into it. The
owner needs one table he can act on, with the evidence in it. This skill reports. It removes, closes and tags nothing.

## Steps
1. State at the top: "report only; the owner decides what is removed or closed". Every proposal must read as one.
2. Run `git fetch origin` yourself and note the `origin/main` short sha (the script never fetches, so a stale ref gives
   a stale audit). Branches deleted from the remote often survive only as archive tags; fetch those too.
3. Run `python <this skill's folder>/scripts/audit_unmerged.py --repo <checkout> --record <the list or record to check>`
   and add `--tags <prefix>/` to audit archive tags as if they were branches (`--self-test` proves it on a throwaway
   repository). One line per ref not merged into `origin/main`: class, commits with no patch-equivalent, and the touched
   files as same, older-on-main, missing-on-main or differs. `NOT IN RECORD` names each ref that is not fully on main
   and that the record never mentions. For rows that cite a tag, `RECORD TAG` says whether that tag holds the row's
   sha, and `SHARED TAG` names a tag cited with different shas. If it prints `NOTHING TO AUDIT` (exit 3) the audit did
   not run: there were no refs to read. Say so, use plain `git cherry`, `git diff-tree` and `git ls-remote` by hand,
   and list what you could not check; a branch the script did not print is not thereby clean.
4. Read the class as follows. ALL-ON-MAIN: every touched file is on main in the same or a newer form, so the patch count
   is not missing work. PART-ON-MAIN and NOT-ON-MAIN: name the files that are not on main; the owner decides on these.
   CANNOT-TELL (empty commits, a shallow clone, no common history): say so and read the branch by hand.
5. Say "likely" for any ALL-ON-MAIN branch whose files differ from main's and that nobody diffed hunk by hunk (newer
   edits on main may have replaced the branch's code). Certain needs the same file content, or the named functions found
   on main with file and line.
6. Give the count the owner asks for as "N of M", then name the M minus N that do not qualify, one fact each (a file
   count, a file and line, or an identical blob). List the `NOT IN RECORD` refs first and propose the rows to add.
7. For a clean-up or archive record, count by what the proof is. A row proved by "ancestor of origin/main" is on main;
   a row proved by an archive tag is not, it is only restorable. Give both counts. A tag is a restore route only when
   `RECORD TAG` shows it holds the row's sha; OK-CONTAINS means the tag sits further on, so restoring from it gives
   more than the branch had: look for a tag named after the branch itself. If a record has more rows than branches,
   say which branch is listed twice and whether both rows carry the same sha and tag. A restore route you cannot reach
   (a path on a local drive, another machine) is named with where it lives and that you did not open it.
8. For parked or archived branches, give the verdict at a named tip (PRESENT, PARTIAL or MISSING) with a line of
   reason, the evidence as `file:line` or "absent", the open issue (or "none listed"), and the resume tag. A PARTIAL
   names what is missing. Say when two branches miss the same file or issue, because one piece of work serves both.
   A verdict holds for that tip only; say which, and that it may change as main moves.
9. Write the answer with these headings:
   ```
   ## Result      counts per class, main sha, "report only"
   ## Table       | Branch | Class | Patches | Files (same/older/missing/differs) | Evidence | Proposal for the owner |
   ## Not in record
   ## Needs the owner's word   each proposed removal or close, as a question
   ## Not checked  what you did not re-run, hunks not diffed, remote not fetched, and for each figure you took from
                   an input the date or commit it is as of
   ```
   A branch whose only content is results text: check whether main already holds those figures before offering
   "keep or drop"; say where they are.

## Never
- Remove, close or tag a branch, send one to the remote, or write "removed" for one you did not remove.
- Call a branch missing work from its patch count alone, or call it covered without the file evidence.
- Hide a branch the script could not read: CANNOT-TELL is an answer, and a branch absent from the output is not clean.

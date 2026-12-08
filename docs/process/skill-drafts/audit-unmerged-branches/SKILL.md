---
name: audit-unmerged-branches
description: Use this skill whenever someone asks which remote branches still hold work that is not on main, whether any work is left outside main, whether a branch can go, what an unmerged-branch list should contain, or whether a hand-kept list of unmerged branches is complete. Also use it before a session writes or trusts any list of left-out, parked or archived branches, and when a branch clean-up record needs checking. It runs a read-only script that counts the commits with no patch-equivalent on main and checks whether the files they touch are already on main, then writes one verdict per branch with evidence. `git cherry` alone overstates what is missing, and a hand-made list can miss branches. It reports and proposes; the owner decides what is removed or closed.
---

# Audit unmerged branches

Two checks per branch, because each alone is wrong: `git cherry` counts patches, so work that landed by a bundled
commit or a copy still shows as missing; a hand list misses branches never written into it. The owner needs one table
he can act on, evidence in it. This skill reports. It removes, closes and tags nothing.

## Never
- Remove, close or tag a branch, send one to the remote, or write "removed" for one you did not remove.
- Call a branch missing work from its patch count alone, or covered without file evidence. A file of the same name on
  main proves nothing: compare the content.
- Add the patch counts of two branches. A branch cut from another repeats its patches: say which and how many.
- Hide a branch the script could not read: CANNOT-TELL is an answer; a branch absent from the output is not clean.

## Steps
1. Open with "report only; the owner decides what is removed or closed". Every proposal reads as one.
2. Process: run `git fetch origin` once and note the `origin/main` short sha (the script never fetches); if fetch
   fails, say so and go on. Run the script once, in the foreground; start nothing in the background. Write the answer
   file as soon as the inputs and the script output are read; improve it by edits.
3. `python <skill folder>/scripts/audit_unmerged.py --repo <checkout> --record <list or record>` (add `--tags <prefix>/`
   for archive tags; add `--evidence-tip <sha>` when the verdicts rest on input files taken at a stated main tip;
   `--self-test` proves it). Exit 0 ran; 2 bad repo or record; 3 NOTHING TO AUDIT; 4 partial (main
   missing: only the record checks ran). On 2, 3 or 4: say so, answer from the inputs labelled "not re-checked here",
   never point the script at another ref. Copy the script's lines unchanged. Legend:
   - Class line: commits with no patch-equivalent, files as same / older-on-main / missing-on-main / differs.
   - NOT IN RECORD: ref not fully on main that the record never names. SHARED PATCHES | a | b | K: K commits both carry.
   - RECORD TAG: does the cited tag hold the row's sha (OK-POINTS-AT, OK-CONTAINS "tag is N commits beyond", WRONG-TAG,
     TAG-MISSING, SHA-UNKNOWN); OWN TAG: a tag exactly at the sha; SHARED TAG: one tag cited with different shas.
   - TAG FACTS: per cited tag its sha, "ancestor of main yes/no", "cherry count N of M". DUPLICATE TAG: one tag cited
     by several branches. RESTORE FAILS: the tag is not the row's sha and no other tag is.
   - Content kind (end of a class line): "code A of M files, text B, images C"; "text only, no product code" when A and
     C are 0; "images only" when only images; "text and images, no product code" when A is 0 and B, C are above 0.
     .json and .html count as code. "1 file" is singular.
   - RECORD ROWS / RECORD TAGS: rows per label and proof, rows per tag ("could not parse": count by hand, say so).
4. One verdict word per branch, the reason in the same row:
   - ON MAIN: identical files, or main's history passed through the branch's version, or a named commit, or a function
     at file:line, proved at a named main sha (the input's or the script's; say which). If the proof is only at an older
     sha, write "ON MAIN as of <sha>; main has moved since". No proof at any named sha: not ON MAIN (LIKELY, or CANNOT TELL).
   - LIKELY ON MAIN: files differ and nobody compared them line by line; name the files main changed since the base.
   - A verdict drawn only from a file's presence (the name exists, content not compared) is CANNOT TELL, with "inferred
     from file presence" in the reason; never ON MAIN or LIKELY ON MAIN. Name the check that would settle it.
   - NOT ON MAIN or PART: name the files that are not on main. For each PART say what is missing (files, or the part of
     the work) and why it differs from a branch judged fully present: what a fully present branch shows that this one
     lacks. Never one shared sentence for all PART rows.
   - CANNOT TELL: empty commits, shallow clone, no common history; read the branch by hand.
5. Every row names its content kind: product code, results text only, images only, or text and images (use the script's content line; for results text, name the file and its figures; check
   main for the same figures). Give exact counts ("3 of 5"), never "most" or "several".
   Counts: "N of M on main, K likely, J not", then one fact for every branch, also those on main (a file count, a file
   and line, or an identical blob). List NOT IN RECORD refs first and propose the rows to add.
6. A results-only branch: search main for the figures, not the file name. Say file and line. Then still ask the owner:
   keep the branch's own wording or drop it. Main holding the figures does not answer that.
7. A listed branch the script classes ALL-ON-MAIN: write "the list is out of date for this row", with the script's
   numbers, and propose removing the row.
8. Keep verdicts at the evidence's tip. Date every verdict to the main sha it rests on. When the verdicts rest on
   input files taken at a stated tip, the closing line names THAT tip, not the checkout's: run the script with
   `--evidence-tip <tip from the inputs>` and copy the three lines ("Script check against <main> at <sha> (checkout, not
   the evidence tip)", the "Evidence tip" line, and the closing line "Verdicts hold for <tip>; re-run when main moves." as the third); if the tip line says NOT VERIFIED, say so in
   "Not checked". Without input files at a tip, the script's closing line names the checkout's main. If the script exits
   4, write the closing line with the tip from the inputs and "not re-checked".
9. Write the answer with these headings:
   ```
   ## Result      counts per verdict, main sha, "report only"
   ## Table       | Branch | Verdict (ON MAIN / LIKELY ON MAIN / NOT ON MAIN or PART / CANNOT TELL) | Patches | Files | Evidence | Proposal |
   ## Not in record
   ## Needs the owner's word   each proposed removal or close, as a question
   ## Not checked  per input: its date, what it covers, which branches it says nothing about; per group of
                   branches: does the verdict come from the checkout or from an input; hunks not diffed
   ```

## Checklist: a clean-up or archive record
- A tag-proved row is not proved on main by the record. Check it with `--tags`. "0 of N commits lack a
  patch-equivalent" means on main by content, not by ancestry. Anything else is work not on main. Give both groups
  with counts, as the script's RECORD ROWS lines show.
- For each cited tag write one line: "tag <sha>: ancestor of origin/main yes/no; cherry count N of M" (TAG FACTS).
  A tag that is not an ancestor and has cherry count 0 holds its work on main by content only; with cherry count N above
  0, N of M commits are not on main, say so.
- A row resting only on a tag is "unproved by the record, restorable only via tag <sha>" where RECORD TAG shows the tag holds the row's sha; else restore fails. Never write "on main by
  content" for it unless the branch itself is ALL-ON-MAIN.
- When several rows share one status, give the breakdown by sub-class with counts that sum to the total ("<n> rows:
  a <x> / b <y> / c <z>", x+y+z = n), and say the tag-resting ones are restorable only via the tag where RECORD TAG shows the tag holds the row's sha; the others: restore fails.
- When the record says some refs were kept, write "the record says <n> other refs were deleted" (never "deleted" alone;
  not checked here); kept plus deleted must equal the refs the record covers, else say the count does not add up; a ref
  the record calls deleted that the script still lists is "listed as deleted, still on the remote".
- Duplicate or shared tags: give each tag's sha. If the tag is not at the row's sha and no OWN TAG exists, write
  "restoring from this tag does not give the branch's own tip: restore fails".
- A tag is a restore route only if RECORD TAG shows it holds the row's sha. For OK-CONTAINS give the distance and the
  own-name tag (OWN TAG). More rows than branches: say which branch is listed twice, and whether sha and tag agree.
- A restore route off the remote (a drive path, another machine): say whose machine, "not on the remote", "not opened".

## Checklist: parked or archived branches
- Verdict PRESENT, PARTIAL or MISSING at a named tip (use the step 9 verdict words in the table; PRESENT = ON MAIN,
  PARTIAL = PART, MISSING = NOT ON MAIN), a line of reason, evidence as `file:line` or "absent", the open
  issue, the resume tag. PARTIAL names what is missing and why it differs from a PRESENT branch.
- Every branch row carries its own open issue from the evidence, or says "no issue listed" in that row. A group
  sentence or a separate issue list does not replace it. For parked or archived branches add an "Issue" column.
- Verdicts are dated to the main tip used and may change as main moves; say so, and use the closing line.
- Say when two branches miss the same file or issue: one piece of work serves both.

## Checklist: answering from inputs only
- Label each figure with the input and the date or commit it is as of; take no verdict on a branch the input is
  silent on. State which verdicts rest on the inputs and not on a run against the remote.

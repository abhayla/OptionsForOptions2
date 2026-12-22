# Fable review: audit-unmerged-branches (8 Dec 2026). Owner approved all 20 changes on 8 Dec.

Verdict: REVISE. Estimate after the full list about 0.86 (range 0.83 to 0.91). Without change 1 the realistic
score is about 0.75 to 0.80 because 6 statement-runs cannot pass at all.

## Root causes found (evidence in the review)
e1 (tool): the test copy has no origin/main. skill_eval_run.py builds one commit named main (lines ~398-401); line 1
   of copy-refs.txt is only compared with the frozen commit (~805-812), never fetched (~451-464). All 9 with-skill
   runs: `git fetch origin` fails, script prints "no such ref: origin/main"; fetched refs share no history with main.
   Proven: with the frozen commit as origin/main plus the copy-refs, the draft script ran in 27 s and printed the
   exact statement facts.
e2 (tool): two runs labelled timed_out had finished (result event success at 178 s and 232 s); a background script
   kept the process alive to 600 s.
e3: parked with-skill run 3 has no grading.json.
e4: grader not consistent on the same content (clean-up S7, S6).
c (statements): clean-up S3 and S4 clash with S7; S6 counts sit in brackets; S7 "not on origin" graded both ways;
   missed S2 asks an input fact for all 7 but the input has none for test/r2-named-green-1128; missed S7 0 of 6 in
   both configurations.
a1: step 7 states a false rule (a tag-proved row "is not" on main; truth: 15 of 31 are on main by content).
a2: the script hangs on a history-less main (audit_unmerged.py ~62-64): `git cherry` exits 0 with 5240 lines.
a3: the script stops (~132-134) before the record checks (~172) that need no main.
a4: OK-CONTAINS prints no distance and no own-name tag; prints a misleading NOT IN RECORD for such a tag.
a5: no counts by label and proof (runs counted 445 rows by hand; one got "9 live rows").
a6-a11: step 5 hedges too much; no rule against adding patch counts; results-only note ambiguous and placed after the
   template; "Not checked" never asks what each input is silent on; no step for a listed branch found on main;
   restore-route wording does not ask for "not on the remote".
b: step 3 is 8 dense lines with no instruction for exit 2; the Never list sits at the bottom; one Class cell invites
   one word. d: with-skill runs used 11 to 20 of 20 turns; 4 to 6 turns per run went on the hang.

## The consolidated list (all approved)
Test tool and test first:
1. Tool: when copy-refs.txt exists, fetch the frozen commit into the copy as refs/remotes/origin/main and make the
   "frozen copy" commit its child, so main = origin/main plus the placed files. Guard: exit 2 if any commit in that
   history touches a hidden folder (skill-evals-unseen, skill-drafts, skill-evals); record it in run.json. Update
   RUN-METHOD §5. Rerun BOTH configurations (loop 0 no longer comparable).
2. Test: someone who does not shape the skill checks the unseen cases the same way (each "from the checkout"
   statement reproducible in a tool-built copy); report a count only.
3. Tool: take the outcome from the result event; kill leftover processes after 10 s.
4. Test: grade parked run 3; run `grade --second` on every run and list the disagreements.
5. Statements (open cases): clean-up S3 -> "not proved on main by the record"; S4 drop "exist only as archive tags";
   S6 say plainly "gives the commit counts" or split into two statements; S7 -> "a path on the owner's own machine,
   which the remote does not hold"; missed S2 -> 6 by input facts, the results-only branch covered by S5; missed S7
   part 1 -> "the 6 Dec extract covers only the 9 new branches". Rule for all: no required fact inside brackets; no
   part that contradicts another statement.
Script:
6. Fail fast: main missing -> say so, still run the record checks, exit with a new "partial" code. No merge base or
   more than 2000 unique commits -> CANNOT-TELL "no common history" at once. Self-test rows for each.
7. Record tag lines: for OK-CONTAINS print "tag is N commits beyond the row's sha"; print "OWN TAG | ref | tag" when
   another tag points exactly at the row's sha; drop NOT IN RECORD for such a tag.
8. Record summary: rows per label and proof, rows per tag; print "could not parse" when the table differs.
9. Print "SHARED PATCHES | a | b | K" for audited refs.
Skill text:
10. Replace steps 4 and 5 with four verdict words, reason in the same row: ON MAIN (identical files, or main's
    history passed through the branch's version, or a named commit, or a function at file:line); LIKELY ON MAIN
    (files differ and nobody compared them line by line; name the files main changed since the branch base);
    NOT ON MAIN or PART (name the files); CANNOT TELL. "A file of the same name on main proves nothing: compare the
    content."
11. Fix step 7: "A tag-proved row is not proved on main by the record. Check it with --tags. '0 of N commits lack a
    patch-equivalent' means on main by content, not by ancestry. Anything else is work not on main. Give both
    groups with counts."
12. Results-only branch as a numbered step: "Search main for the figures, not the file name. Say file and line. Then
    still ask the owner: keep the branch's own wording or drop it. Main holding the figures does not answer that."
13. "Not checked", per input: its date, what it covers, which branches it says nothing about; per group of
    branches: whether the verdict comes from the checkout or from an input.
14. Counts: "Say N of M on main, K likely, J not. One fact for every branch, also those on main. Copy the script's
    line unchanged."
15. "Never add the patch counts of two branches. A branch cut from another repeats its patches: say which and how
    many."
16. Listed branch classed ALL-ON-MAIN: "the list is out of date for this row", with the script's numbers; propose
    removing the row.
17. Restore route off the remote: "say whose machine, 'not on the remote', 'not opened'". For OK-CONTAINS give the
    distance and the own-name tag.
18. "Keep verdicts at the evidence's tip. Give the script's result as a second line with its own sha."
19. Process: "Run the script once, in the foreground. Start nothing in the background. If fetch fails, say so and go
    on. Write the answer file as soon as the inputs and the script are read; improve it by edits."
20. Shape: cut step 3 to 3 lines plus a 5-line legend; move record, parked and inputs-only rules into three short
    checklists; put the four verdict words in the table template; keep the file under about 70 lines.
Nothing in 6 to 20 may name a branch, a tag or a number from the open cases.

Owner's five earlier choices (approved as recommended): no origin/main -> fix the tool; in the skill fail fast, then
answer from the inputs labelled "not re-checked here", never point the script at another ref. Firm verdicts when the
evidence is clear, "likely" only when files differ uncompared. Propose a delete list, as questions only. Results-only
branch: always ask keep or drop, after saying where the figures are on main. Counts per proof type: yes, printed by
the script.

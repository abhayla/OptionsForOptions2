# GC-SKILLS2 n5: skill 6 intersection table (first sheet E 1-11 x Fable C 10-14)

Rule: apply only what both reviews propose in substance and both mark general. Manual start kept.

| # | Candidate change | First sheet | Fable | Both general? | Applied |
|---|---|---|---|---|---|
| 1 | Behaviour contradictions: compare with target branch too; older tests by name run right after, on red left out, owner named, no edit of their tests | E2 "contradiction list names ... the stricter rule, the lane whose rule changes older tests, the tests that run right after it, what happens on red, and 'no other lane's test is edited'" (G) | C11 "Compare each branch's decided behaviour with every other branch of the wave AND with what is already on the target branch ... three cells" (general) | yes | yes, Fable wording (step 1 second list) |
| 2 | Stock table cells filled, "none" per branch per registry | E2 "each with 'none' written when empty ('none in its report')" (G) | C12 "Every cell is filled: a value, 'none' ... One line per branch for each registry, 'none' included" (general) | yes (only the value/none part; Fable's diff command and "not read" clause are Fable-only, left out) | yes |
| 3 | Name the registry uniqueness test by path, run after the merge bringing the second writer | E3 "run that registry's own uniqueness test ... named in the plan by its path (find it by grep)" (G) | C13 "name its uniqueness test by path (search the tests folder for it) and run it after the merge that brings the second writer in" (general) | yes | yes, Fable wording |
| 4 | `alembic heads` after the wave prints one head | E4 "run the migration tool's heads command and write one head as the expected result" (G) | C13 "After the wave `alembic heads` prints one line" (general) | yes (heads part only) | yes |
| 5 | State what a pass is for ratchet and marker search | E6 "Write the expected result of each cheap check ... (lint count at or under its baseline; no marker lines found)" (G) | C13 "The ratchet passes when it exits 0 and no rule is above its baseline; the marker search passes when it prints nothing" (general) | yes for the content; the per-tree row layout is excluded (Fable 19 not recommended); the audit marker-pattern rewrite is Fable-only | yes, content only (exit 0 checked against scripts/ruff_ratchet.py header) |
| 6 | Plan written before any merge: hand-over = slots plus the filling command, never invent sha/result/refusal | E9 "fills every hand-over field it can ... marks the others 'to be read at run time: <command>'" (G) | C14 "hand-over is the same list with a slot per item and the command whose output fills it; never invent a sha, a result line or a refusal text" (general) | yes | yes, Fable wording (Report) |
| 7 | Remove `disable-model-invocation` / "Manual start only" | E1 | C1 | n/a | NO: owner kept manual start |
| 8 | Renumber only on a shown clash; "possible clash, not shown" | E3 second half (G) | none (Fable c7 calls the grader rule a statement fault) | no, one-sided | NO |
| 9 | Direction-free renumber rule (drop "keeps its value") | E4 second half (G) | none | no, one-sided | NO |
| 10 | Frontend build and lint after two branches that touched the same files meet | E5 (G) | none | no, one-sided | NO |
| 11 | Plan must contain list with fixed columns; heads table column; figure for number of long checks | E2 first half, E7 (G) | none (Fable 19 rejects layout) | no | NO |
| 12 | Split step 9 and state the reason a behind branch fails the gate | E8 (G) | C16 "NOT recommended" (case-fitted) | no | NO |
| 13 | Replace the real sha trio in the merge_audit example with placeholders | E10 (G) | none | no, one-sided | NO |
| 14 | Selection rule for which lane to leave out | E11 (C-risk) | C17 "NOT recommended" | no | NO |
| 15 | First ask: same thing built twice, keep one copy | none | C10 | no, one-sided | NO |
| 16 | `--skip-prepush` only on owner's word | none | C14 second half | no, one-sided | NO |
| 17 | Marker search with the audit's own rule (bare `=======` only in a file with `<<<<<<<`) | none | C13 | no, one-sided | NO |

Leak grep over the diff (589, 590, 0063, 0064, b1b, f1b, fj2, b2, b3, ra2, f2, f3, 892, kill-switch, levels, case file names): 0 hits.
SKILL.md: 74 -> 80 lines (limit 500). Diff: 13 lines added, 7 removed (7 of 74 original lines touched, 9.5%).

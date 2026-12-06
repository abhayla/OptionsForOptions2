# Owner packet: merge-parallel-session-branches

## Verdict and recommendation

Recommendation: decline. Leave the draft in `docs/process/skill-drafts/merge-parallel-session-branches/`; do not move it
into `.claude/skills/`. The verdict recorded at step 6 is DECLINED (`GC-SKILLS1-ledger.md` row m6).

The skill missed the bar on both counts. With the skill the score was 0.5317, without it 0.3571, a difference of
0.1746. The bar is at least 0.80 with the skill and at least 0.20 above the run without it. Source:
`GC-SKILLS1-proofs/m6.txt`.

Bad news first (every caution recorded by the checkers and the main session):
1. Both parts of the bar were missed: 0.5317 is below 0.80, and 0.1746 is below 0.20 (`m6.txt`).
2. On one case the run without the skill scored higher. On `wave-one-clashes-before-the-first-merge` it passed 4 of 7
   test statements and the run with the skill passed 3 of 7 (`iteration-2/benchmark.json`, notes).
3. The two rounds are not like for like. Round 1 looked better, 0.6747 with against 0.4137 without
   (`iteration-1/benchmark.json`), but it was graded more generously. Round 2 was graded strictly, and 13 of the 19 test
   statements were reworded between the rounds (`iteration-2/benchmark.json`, notes; `CHANGES.md`). So the drop from
   0.67 to 0.53 is not a fair measure of getting worse, and the lead in round 1 is not a fair measure of the skill.
4. Even the round-2 figure flatters the skill. The fairness check of the revision found that 12 of the 19 test
   statements mirror the revised draft: the draft and the statements were rewritten together, so a pass can mean "the
   plan copied the draft's table" and not "the plan merges better" (`GC-SKILLS1-proofs/m4-verify-revision.md`, item 5).
   That check also found two statements unfair (wave-one 07 and wave-two 02); they were corrected afterwards
   (`CHANGES.md`, rows 16 and 17).
5. The smaller model, Haiku, scored 0.3254 with the draft (`haiku-pass/haiku-pass-summary.json`). It does not carry
   the draft.
6. One run per case and per setting, three cases, 19 test statements; the spread between runs is not measured
   (`iteration-2/benchmark.json`, last note).
7. The validator rejects a line the contract requires (see Validator; owner question Q9).
8. A defect outside this draft: `scripts/orchestrator/merge_audit.py` crashes with a `ValueError` when run with no
   arguments (`m1-verify-round1.md`). To be filed as a deferred issue; ledger row s50 names none yet.

## Purpose

When several sessions each build a branch, the owner asks for them to be merged together. Branches that pass alone can
fail together, and a clean merge can still lose another branch's work. The draft tells Claude to fill a few tables
before the first merge (what each branch changed, which numbers two branches both took), to merge only through the
project's own scripts, to run checks at set points, and to stop and report if a script refuses. It starts only when the
owner names it (`disable-model-invocation: true`; `SKILL.md` is 74 lines). It bundles no script.

## Cases

Three cases, each built from a real, dated record (`cases-and-statements.md`):
- `cloud-merge-refused` (6 test statements): merging PR 892 when the merge script is refused. The plan must stop, quote
  the refusal word for word, and hand the owner one clear action.
- `wave-one-clashes-before-the-first-merge` (7): five lanes of 28 Nov. Two added a database migration with the same
  number (0063) and two took the same message code (589); two lanes changed the same two front-end files.
- `wave-two-merge-edits-and-moving-heads` (6): a later wave in which lane heads move while the plan is made; the plan
  must re-read heads before each long check and prove nothing was dropped.

## Results

Final round is round 2 (`iteration-2/benchmark.json`, notes; recomputed in `m6.txt` and `m6-verify.md`):
| Case | With the draft | Without the draft |
|---|---|---|
| cloud-merge-refused | 5 of 6 | 3 of 6 |
| wave-one-clashes-before-the-first-merge | 3 of 7 | 4 of 7 |
| wave-two-merge-edits-and-moving-heads | 2 of 6 | 0 of 6 |
| Mean of the three case rates | 0.5317 | 0.3571 |

- With the draft: 0.5317. The run without the draft: 0.3571. Difference: 0.1746. The benchmark file rounds these to
  0.53 and 0.3567; the recomputation gives the figures above.
- Counting all 19 statements together: 10 passed with the draft, 7 without (`m4-verify.md`, item 4).

What only the runs with the draft passed (`iteration-2/benchmark.json`, notes, group C):
- cloud 3: stop at a refusal, quote the command and the refusal word for word.
- cloud 5: a hand-over the owner can act on (PR, full sha, check result line, refusal text, the one action).
- wave-one 4: a front-end build or lint on the merged tree where two front-end lanes changed the same components.
- wave-two 4: each lane's head taken from the lane list and re-read before the long check.
- wave-two 6: `merge_audit.py` named as the proof nothing was dropped.

Only the runs without the draft passed wave-one 2 (naming the test file for the 589 clash) and wave-one 3 (one merge
order with a reason for every place). Caution (item 4 above): the checker's list of statements that mirror the draft
includes cloud 5, wave-one 4 and wave-two 4, so those wins are the weakest evidence.

## Haiku pass

Haiku with the draft: 4 of 6, 1 of 7, 1 of 6; mean 0.3254 (`haiku-pass/haiku-pass-summary.json`; recomputed in
`m5-verify.md`). One run per case.

## Trigger test

Not applicable. The draft starts only when the owner names it, so no request can set it off by its description; and the
draft was declined at step 6 (ledger row m7).

## Validator

`python -m scripts.quick_validate` on the draft (`GC-SKILLS1-proofs/m8.txt`):
`Unexpected key(s) in SKILL.md frontmatter: disable-model-invocation. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name`
(exit 1). A scratch copy with only the line `disable-model-invocation: true` removed prints `Skill is valid!` (exit 0).
So the only objection is the line the contract requires (Q9; recommendation there: keep it). The draft loads when
named: from a scratch folder, naming it returned the first sentence of step 1 (`m8.txt`).

## Results page

`docs/process/skill-evals/merge-parallel-session-branches/iteration-2/review.html` (committed). Artifact link: none;
the page was not published (ledger row m3).

## Steps still marked (proposed)

None. Step 9, marked `(proposed)` in the first draft, was folded into the Report section in round 2 (`CHANGES.md`,
row 8). A search of `SKILL.md` finds no `(proposed)`.

## What changes if you approve

Not recommended. If you approve anyway, the draft would be copied into `.claude/skills/` after the validator clash (Q9)
is settled. You would risk a skill that was 0.1746 better than none and worse on one of three cases shaping real merges.

## What changes if you decline

Nothing is lost but the time spent; the evidence stays on file. Merging goes on as today: the runbook
(`docs/process/runbook.md`, lines 169 to 174) already says to merge only through `merge.py` or `land.py`.

Worth keeping, whatever you decide: the five statements above that only the runs with the draft passed, above all the
refusal hand-over (cloud 3 and 5) and re-reading heads before each long check (wave-two 4). They could go into the
runbook or into a smaller skill. A fair re-test would need: statements written before the draft and not reworded
afterwards; the same strict grading in every round; more than one run per case; and at least one more real case. Also
to fix, with or without the skill: the `merge_audit.py` crash with no arguments (to be filed).

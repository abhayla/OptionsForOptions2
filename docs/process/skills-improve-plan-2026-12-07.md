# Plan: improve six skills (7 Dec 2026)

Source: the owner's answers of 7 Dec 2026 (A3 to A9, in `owner-questions-2026-12-07-gc-skills1.md`). Nothing here has
been run yet. Numbers marked (estimate) are not derived from the repository.

The six: `fix-bug-and-all-similar-cases`, `audit-unmerged-branches`, `merge-parallel-session-branches`,
`write-session-handover`, the change to `owner-decision`, `coordinate-parallel-sessions`. Where they stand (final-round
score of the first test with the draft, bar 0.80): audit 0.7857, handover 0.7778, coordinate 0.6857, fix-bug 0.6012,
owner-decision 0.5438, merge 0.5317 (source: handover file, table of 7 Dec).

## 1. Fix the test method first (owner's A4)

The first test was too noisy to decide by (the unchanged live `lanes` text scored 0.61, then 0.39). Before any
rewrite, for each of the six:
1. Three runs per test case, with the skill and without it. Report the mean and its error (from how much the runs vary)
   for every case and for the skill as a whole. A result that two errors could overturn is called "not shown" (section 4).
2. Pass statements frozen first. For each case, the list of statements that say what a good answer must contain is
   saved in a single dated save-point that nobody changes afterwards, with its number written in the skill's folder.
   Some statements from the first test could be passed just by following wording added to the skill later (7 to 11 of
   32 in `owner-decision`, 16 of 35 in `coordinate-parallel-sessions`, 12 of 19 in `merge-parallel-session-branches`,
   6 of 17 in `write-session-handover`). Those are rewritten once, before the save-point, by a helper that has not
   seen the revised skill text.
3. One written grading standard, `docs/process/skill-evals/GRADING-STANDARD.md`, used by every grader: a statement
   passes only when the answer itself contains the thing, in words a reader can check; wording that merely points at
   it, or that copies the case's own question, does not pass. The same file is used for runs with the skill, runs
   without it, and the extra check run on the smaller, cheaper model (Haiku). Graders are not told which
   configuration they are grading.
4. The baseline (no skill, or for `owner-decision` and `coordinate-parallel-sessions` the live text) is run again the
   same number of times (3 per case) under the same standard. Old scores are not reused: they were graded on
   other standards (for example 0.5119 strict against 0.7857 lenient for audit).

## 2. Open cases and unseen cases (owner's A6)

- Open cases are the existing test cases under `docs/process/skill-drafts/<skill>/evals/` (3 each; `owner-decision`
  has 5, `coordinate-parallel-sessions` has 5). The rewriter may read their statements and the graders' notes. Loops tune on these.
- Decided numbers of unseen cases (7 Dec 2026, GC-SKILLS2 t1): 2 per skill, except `owner-decision` 4 (2 where the
  owner is away, 2 everyday) and `coordinate-parallel-sessions` 3 (2 coordinator, 1 seen from a helper session),
  because their bars compare kinds of cases. This replaces "about 2" below: 15 unseen cases in all (4 skills x 2, plus 4,
  plus 3). The owner said "about 2"; the 4 and the 3 were decided by the main session under the owner's instruction A9.
- Unseen cases: new cases per skill (the numbers above), written from real dated records by a helper that
  never talks to the rewriter and never sees the draft text. Each gets its statements saved in a dated save-point,
  like the open ones.
- They live in `docs/process/skill-evals-unseen/<skill>/`. Every brief to the rewriter carries the line: "Never open,
  list or search `skill-evals-unseen/`." The rewriter and its helpers never read that folder; only the scorer, a
  different helper, does.
- Unseen cases are scored once, only after the rewriter has stopped and for the final skill text (step 5 of
  section 3), never between loops, so the score cannot steer the rewrite. If a case leaks (the rewriter's output
  mentions its content) it is replaced and the leak is recorded.

## 3. The loop (owner's A5, at most 3 loops per skill)

1. Read the open cases' saved statements and the grading standard; list which statements failed in the last score
   and why (the missing sentence or step in the skill).
2. Fix the skill text for those reasons. One rewrite helper per skill. The fixes must be general: do not copy a
   case's own numbers or names into the skill (the grading standard rejects an answer that only repeats an example
   found in the skill).
3. Re-score on the open cases: 3 runs per case with the skill. Compare with the earlier mean and spread.
4. Stop early when the open-case mean reaches 0.80 and is at least 0.20 above the baseline mean, or when a loop
   gains less than two errors of the mean (the checker prints the error). Never more than 3 loops. Then go to the unseen score.
5. Final score: unseen cases only, 5 runs each (not 3: see section 4), with the skill and the baseline. This is the
   go-live verdict. One run per case per configuration is then graded a second time to measure how often two grader
   calls disagree (reported as a count of statements graded differently; the first grading stays the one scored).

## 4. Go-live bar (the contract's bars, applied to unseen cases only; two additions marked below)

- Standard bar (fix-bug, audit, merge, handover): the share of statements passed with the skill is at least 0.80,
  and at least 0.20 higher than without the skill; every statement of every case is counted, none left out.
- `owner-decision` (the contract's "q bar"): at least 0.80 overall; at least 0.20 higher than the live skill on the
  cases where the owner is away; and not lower than the live skill on at least 2 of the everyday cases.
- `coordinate-parallel-sessions` (the contract's "p bar"): the new skill together with the shortened `lanes` passes at
  least 0.80 and is not more than 0.05 below the current `lanes` on the coordinator cases; a case seen from a helper
  session (not the coordinator) still passes with the shortened `lanes`; and `lanes` becomes at least 80 lines shorter.
- ADDITION 1 to the contract's bars (not in the contract), the two-error rule, replacing the earlier "beat the bar by
  more than the spread" (a review of 7 Dec found that rule gave a skill truly at 0.90 "bar met" only 1 time in 5 and a
  skill truly at 0.85 a flat "not met" 1 time in 4). For each bar the checker computes the mean (or the lead) and its
  error from how much the runs vary. "Bar met": the value minus two errors is still at or above the bar, for the mean
  and for the lead. "Bar not met": the value plus two errors is still below. Otherwise "not shown" and the owner
  decides; the session does not round up. Method in `docs/process/skill-evals/RUN-METHOD.md` section 4.
- ADDITION 2: the final unseen score uses 5 runs per case per configuration (modelled: with 5 runs a skill truly at 0.90
  is shown met 71 times in 100, against 21 under the earlier rule with 3 runs). The "still passes" for the single helper case (`coordinate-parallel-sessions`)
  is fixed as: its with-skill mean at least 0.80 (two-error rule). This number was decided by the main session under the owner's
  instruction A9. Both additions and the bar rule were changed on the findings of the detailed review the owner asked for
  (A11). The `lanes` line saving is counted by `wc -l` and given to the checker as `--lanes-lines-saved`.
- Going live is still the owner's yes per skill (the packet). Live `lanes` and `owner-decision` are not edited before it.

## 5. Estimated helper runs (estimate)

Per skill, counting each run and each grading as one helper run:
- baseline re-run on the open cases: 3 cases x 3 runs x 2 (run plus grading) = 18
- baseline on the unseen cases, 5 runs: 2 cases x 5 runs x 2 = 20 (`owner-decision`: 4 cases = 40; `coordinate-parallel-sessions`: 3 cases = 30)
- one loop: 1 rewrite + 9 runs + 9 gradings = 19; up to 3 loops = 57
- final score with the skill on the unseen cases, 5 runs: 20 (40 for `owner-decision`, 30 for `coordinate-parallel-sessions`)
- writing the unseen cases and the saved statements: 3
- independent check: 2
- second grading of one run per case per configuration (grader disagreement): 4 (8 for `owner-decision`, 6 for `coordinate-parallel-sessions`)
Total per standard skill (fix-bug, audit, merge, handover): about 124 at most, about 86 if it stops after one loop.
`owner-decision` (5 open cases, 4 unseen): baseline on open cases 30, unseen baseline 40, one loop 31 (up to 93), final 40,
writing 3, checking 2, second grading 8: about 216 at most, 154 after one loop. `coordinate-parallel-sessions` (5 open, 3
unseen): 30 + 30 + 31 (up to 93) + 30 + 5 + 6: about 194 at most, 132 after one loop. Six skills (15 unseen cases in all):
about 630 to 906 helper runs in all (estimate). The change to 5 runs adds 60 runs and 60 gradings (120) and the second
grading adds 30, 150 in all, to the earlier 480 to 756. The old goal's cap was 500; the owner should set the cap for this one.

## 6. Order of the six (by need and by closeness)

1. `audit-unmerged-branches` (0.7857; also needed for the branch audit of section 9).
2. `write-session-handover` (0.7778; every session ends with one).
3. `coordinate-parallel-sessions` (0.6857; the live `lanes` is 266 lines and costs context every session).
4. `fix-bug-and-all-similar-cases` (0.6012; defect fixes recur and each miss costs hours).
5. `owner-decision` (0.5438; a live skill, so a bad change costs most; the owner-away part has the one measured lead).
6. `merge-parallel-session-branches` (0.5317; furthest from the bar).
The order is a proposal; the owner may reorder.

## 7. If a skill is stuck (owner's answer, point 9)

After two failed correction rounds (rounds of independent checking of one document or test list; the 3 tune-and-score loops of section 3 do not count as correction rounds) on one item, or if a skill still misses the bar on unseen cases after 3 loops, the
run does not park it and does not drop it. A serious finding (a leak, a false fact, a statement that cannot be graded, a
wrong script result) goes to the owner with options and a recommendation that rests on researched practice, sources
cited, no assumptions; when only small, exactly-worded corrections remain, the builder applies that written list and a
checker confirms only those lines changed (answer A10, "Severity gate"). Other skills continue meanwhile.
Removing a skill from the goal is never decided by a session; only the owner does that (A9).

## 8. What is asked of the owner at the end

- Per skill: the packet with mean and spread on unseen cases, the verdict against the bar, and a go-live yes or no.
- The cap on helper runs for this goal (section 5).
- The wording of the grading standard, once, before the first score (one short file).
- For any stuck skill: the options of section 7.

## 9. Branch audit (owner's A7), a separate small item

Not part of the loops. One helper, read only, using the list of branch and tag names GitHub holds for the project
(the command `git ls-remote origin` prints it) and the `audit-unmerged-branches` draft as it stands: list the 123
remote branches and tags, mark each as merged into main, unmerged with commits that matter, or archive tag, with its
newest commit date. Output is one file in `docs/process/`. Then ask the owner which to remove. Nothing is deleted,
pushed or moved without the owner's yes. Estimate: about 3 helper runs.

# Plan: improve six skills (7 Dec 2026)

Source: the owner's answers of 7 Dec 2026 (A3 to A7, in `owner-questions-2026-12-07-gc-skills1.md`). Nothing here has
been run yet. Numbers marked (estimate) are not derived from the repository.

The six: `fix-bug-and-all-similar-cases`, `audit-unmerged-branches`, `merge-parallel-session-branches`,
`write-session-handover`, the change to `owner-decision`, `coordinate-parallel-sessions`. Where they stand (best
first-test score with the draft, bar 0.80): audit 0.7857, handover 0.7778, coordinate 0.6857, fix-bug 0.6012,
owner-decision 0.5438, merge 0.5317 (source: handover file, table of 7 Dec).

## 1. Fix the test method first (owner's A4)

The first test was too noisy to decide by (the unchanged live `lanes` text scored 0.61, then 0.39). Before any
rewrite, for each of the six:
1. Three runs per test case, with the skill and without it. Report the mean and the spread (lowest and highest run)
   for every case and for the skill as a whole. A gap smaller than the spread is called "not shown".
2. Pass statements frozen first. The list of statements for each case is written, committed on its own, and its
   commit id recorded in the skill's folder. Nobody edits it afterwards. Statements that the first-test review found
   passable by wording added later (7 to 11 of 32 in `owner-decision`, 16 of 35 in `coordinate-parallel-sessions`,
   12 of 19 in `merge-parallel-session-branches`, 6 of 17 in `write-session-handover`) are rewritten before the
   freeze, once, by a helper that has not seen the revised skill text.
3. One written grading standard, `docs/process/skill-evals/GRADING-STANDARD.md`, used by every grader: a statement
   passes only when the answer itself contains the thing, in words a reader can check; wording that merely points at
   it, or that copies the case's own prompt, does not pass. Same file for runs with the skill, without it and the
   small-model pass. The graders get no knowledge of which configuration they are grading.
4. The baseline (no skill, or for `owner-decision` and `coordinate-parallel-sessions` the live text) is run again the
   same number of times (3 per case) under the same standard. Old scores are not reused: they were graded on
   other standards (for example 0.5119 strict against 0.7857 lenient for audit).

## 2. Open cases and unseen cases (owner's A6)

- Open cases are the existing test cases under `docs/process/skill-drafts/<skill>/evals/` (3 each; `owner-decision`
  has 5, `coordinate-parallel-sessions` has 5). The rewriter may read their statements and the graders' notes. Loops tune on these.
- Unseen cases: about 2 new cases per skill (estimate; 12 in all), written from real dated records by a helper that
  never talks to the rewriter and never sees the draft text. Each gets its statements frozen like the open ones.
- They live in `docs/process/skill-evals-unseen/<skill>/`. Every rewriter brief carries the line: "Never open, list
  or search `skill-evals-unseen/`." The rewriter and its helpers are started in a way that the brief names the
  forbidden folder; the scorer, a different helper, is the only reader.
- Unseen cases are scored once per loop's end result only when the rewriter has stopped (see 3), so the score cannot
  steer the rewrite. If a case leaks (the rewriter's output mentions its content) it is replaced and the leak is recorded.

## 3. The loop (owner's A5, at most 3 loops per skill)

1. Read the open cases' frozen statements and the grading standard; list which statements failed in the last score
   and why (the missing sentence or step in the skill).
2. Fix the skill text for those reasons. One rewrite helper per skill. Changes must be general: no case's own
   numbers or names copied into the skill (the grader standard rejects an answer that only repeats the skill's example).
3. Re-score on the open cases: 3 runs per case with the skill. Compare with the earlier mean and spread.
4. Stop early when the open-case mean reaches 0.80 and is at least 0.20 above the baseline mean, or when a loop
   gains less than the spread. Never more than 3 loops. Then go to the unseen score.
5. Final score: unseen cases only, 3 runs each, with the skill and the baseline. This is the go-live verdict.

## 4. Go-live bar (the contract's bars, unchanged, applied to unseen cases only)

- Standard bar (fix-bug, audit, merge, handover): pass rate with the skill at least 0.80 AND at least 0.20 above the
  rate without it, all statements counted.
- `owner-decision` (q bar): at least 0.80; at least 0.20 above the live skill on the owner-away cases; not lower than
  the live skill on at least 2 of the routine cases.
- `coordinate-parallel-sessions` (p bar): split skill plus shortened `lanes` at least 0.80 and not more than 0.05
  below the current `lanes` on coordinator cases; a lane-side case still passes with the shortened `lanes`; `lanes`
  loses at least 80 lines.
- With only about 2 unseen cases, the verdict also needs the mean to beat the bar by more than the reported spread.
  If it does not, the packet says "not shown" and the owner decides; the session does not round up.
- Going live is still the owner's yes per skill (the packet). Live `lanes` and `owner-decision` are not edited before it.

## 5. Estimated helper runs (estimate)

Per skill: baseline re-run on open cases 3 cases x 3 runs, each run plus its grading = 18; unseen baseline 2 x 3 x 2
= 12; each loop (rewrite 1, 9 runs, 9 gradings) = 19, up to 3 loops = 57; final unseen with-skill 12; writing the
unseen cases and the frozen statements 3; independent check 2. About 104 per skill at most, about 70 if a skill stops after one
loop. Six skills: about 420 to 620 helper runs in all, with `owner-decision` and `coordinate-parallel-sessions`
more (5 open cases each, estimate +20 each). The old goal's cap was 500; the owner should set the cap for this one.

## 6. Order of the six (by need and by closeness)

1. `audit-unmerged-branches` (0.7857; also needed for the branch audit of section 8).
2. `write-session-handover` (0.7778; every session ends with one).
3. `coordinate-parallel-sessions` (0.6857; the live `lanes` is 266 lines and costs context every session).
4. `fix-bug-and-all-similar-cases` (0.6012; defect fixes recur and each miss costs hours).
5. `owner-decision` (0.5438; a live skill, so a bad change costs most; the owner-away part has the one measured lead).
6. `merge-parallel-session-branches` (0.5317; furthest from the bar).
The order is a proposal; the owner may reorder.

## 7. What is asked of the owner at the end

- Per skill: the packet with mean and spread on unseen cases, the verdict against the bar, and a go-live yes or no.
- The cap on helper runs for this goal (section 5).
- Whether a one-sentence third touch past the two-round limit is allowed in general (Q5, Q11, Q15; still open).
- The wording of the grading standard, once, before the first score (one short file).

## 8. Branch audit (owner's A7), a separate small item

Not part of the loops. One helper, read only, using `git ls-remote origin` and the `audit-unmerged-branches` draft
as it stands: list the 123 remote branches and tags, mark each as merged into main, unmerged with commits that
matter, or archive tag, with its newest commit date. Output is one file in `docs/process/`. Then ask the owner which
to remove. Nothing is deleted, pushed or moved without the owner's yes. Estimate: about 3 helper runs.

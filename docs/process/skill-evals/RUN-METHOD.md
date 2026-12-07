# Run method for skill tests (3 runs per case per configuration)

Written 7 Dec 2026 (plan section 1). Grading follows `GRADING-STANDARD.md`. Checked against skill-creator's script.
"Sha" below means the long code that names one saved commit.

## 1. Folder layout

```
docs/process/skill-evals/<skill>/iteration-<n>/
  <case-name>/                     any folder name; eval_metadata.json inside is optional
    eval_metadata.json
    with_skill/run-1/  outputs/  grading.json  timing.json
    with_skill/run-2/  ...
    with_skill/run-3/  ...
    without_skill/run-1..3/        (or old_skill/run-1..3/ when the baseline is the live skill text)
```

The skill folder is called `with_skill` (or `new_skill`); the baseline folder is `without_skill` (no skill) or
`old_skill` (live text: `owner-decision`, `coordinate-parallel-sessions`). The aggregation script quietly accepts a lone folder named `baseline` as the baseline column (labelled 'Baseline');
only the project's spread checker rejects it. So always use `without_skill` or `old_skill`. A folder with `grading.json` directly inside (no `run-N`) counts as
one run: that is the old single-run layout of iterations 1 and 2, readable only with `--runs 1`.

## 2. The two commands

```
python /root/.claude/skills/synced/cf744e36-6eba-42aa-a542-9294dcadc19b_beedd636-c465-4e7e-bdb4-5fab4f7a67e2/skill-creator/scripts/aggregate_benchmark.py docs/process/skill-evals/<skill>/iteration-<n>
python scripts/process/skill_eval_spread.py docs/process/skill-evals/<skill>/iteration-<n>
```

The first writes `benchmark.json` and `benchmark.md` (the viewer reads them). It reads only the `summary` block of
each `grading.json` (passed, failed, total, pass_rate); with no `summary` it shows 0%. The grader brief writes it.
The second is the project's check and decides. It expects exactly 3 runs per configuration (`--runs N` changes
that, `--runs 1` reads an old folder). It exits 2 and names the file when a run folder or `grading.json` is
missing, a run number is skipped, there are more runs than expected, `passed` is not true or false, or `summary` is
missing or disagrees with the statements.

## 3. Reading mean and spread

Per case and overall, per configuration, it prints `mean`, `lowest` and `highest` of the run pass rates (passed
statements divided by all statements of that run). Report the mean. Spread = highest minus lowest; for a gap, the
larger of the two configurations' spreads. The overall block adds together all statements of all cases for run 1,
run 2 and run 3, then takes mean and spread over those three; its spread is usually smaller than a single case's.
(`benchmark.md` averages per-case rates, so it can differ by a point or two; report the checker's and say so.) `cases with gap shown: <k> of <n>` counts the cases whose own gap beats their own spread.

## 4. Rule: a gap smaller than the spread is not shown
The line `gap <x> spread <y> shown|not shown`: gap = mean with the skill minus mean of the baseline. If the gap is not
larger than the spread (equal counts as not larger; the comparison is exact), the packet says "not shown" and never
rounds up. With only 1 run the spread cannot be measured: always "not shown". Decided rule: when all runs of both
configurations are identical the spread is 0, and the gap is shown only if it is at least 0.05.
`--bar 0.80 --lead 0.20` applies the go-live bar to the overall mean: `bar met` only when the mean is at least the bar,
the lead over the baseline is at least 0.20, and both margins are larger than the spread; `not shown` when it clears
them by less than the spread (when the spread is 0, each margin must be more than 0.05).

## 5. A run in a frozen copy of the project

When the case names a commit (column "Set at commit" in `cases-and-statements.md`):
1. Build the copy from the saved commit alone: run `git archive <commit> | tar -x -C <new empty scratch folder>/<case>-run-<n>`,
   then delete `docs/process/skill-evals-unseen/` and `docs/process/skill-drafts/` from the copy if they are present
   (a copy made at a recent commit would otherwise hand the run the unseen statements and the drafts); the skill under
   test is placed into the copy by the run set-up only for a with-skill run. Then in that folder run `git init` and make one commit of everything (so no later history, and no frozen statements
   committed after that sha, are present in the copy); do not use `git worktree add`, because a worktree shares the
   full history. The run reads and writes only inside that copy. Delete the copy within 48 hours; it is a plain
   folder, nothing linked.
2. The run writes its answer to `<run folder>/outputs/<one named file>`; nothing is committed or asked.
3. Put the skill text under test in the copy's skill folder (with_skill), leave it out (without_skill), or keep the
   live text (old_skill). Never edit the live skill folder.
4. Copy the output out, then remove the copy; record the commit in `eval_metadata.json` (same commit for every run).

## 6. Freezing the statements (two commits)

A statement passable by copying later skill wording is rewritten once, before freezing, by a helper that has not seen the revised skill text.
1. Commit one holds only the open cases' statement files. Its sha and date go in
   `docs/process/skill-drafts/<skill>/evals/FROZEN.md`.
2. Commit two holds only the unseen cases' statement files (in each case folder: `case.yaml` and `graders/*.md`). Its
   sha and date go in `docs/process/skill-evals-unseen/<skill>/FROZEN.md`, inside the folder the rewriter may not open.
3. After each commit, any edit to a frozen statement is a fault. At scoring time `git diff <sha> -- <those files>`
   must print nothing; if it prints anything the score is void. A needed change becomes a new case, never an edit.

## 7. What this rule does not measure

- Which cases were picked: 2 to 4 unseen cases per skill is a small sample.
- Grader disagreement on a borderline statement, even under one standard.
- The overall pooled number can show a gap that no single case shows; read the per-case lines beside it.

## 8. After a second failed check (owner's rule, 7 Dec 2026)

A serious finding (a leak, a false event or fact, a statement that cannot be graded, a wrong result from a script) goes
to the owner with options. When only small, exactly-worded corrections remain, the builder applies that written list
and a checker confirms that only the listed lines changed; that is not a new review. If the corrections change more than
about 5% of the item or add material beyond the list, that new material gets its own scoped check.
Source list for this rule: `docs/process/research-review-round-limit-2026-12-07.md`. Sources: Google's code review guide (approve with comments); NASA software handbook SWE-119 (all major defects
resolved); Wiegers (re-inspect when about 10% is modified). No published source caps the number of rounds.

# Run method for skill tests (3 runs per case per configuration)

Written 7 Dec 2026 (plan `docs/process/skills-improve-plan-2026-12-07.md`, section 1). Grading follows
`docs/process/skill-evals/GRADING-STANDARD.md`. Verified against skill-creator's `scripts/aggregate_benchmark.py`
(read only).

## 1. Folder layout

```
docs/process/skill-evals/<skill>/iteration-<n>/
  <case-name>/                     any folder name; eval_metadata.json inside is optional
    eval_metadata.json
    with_skill/run-1/  outputs/  grading.json  timing.json
    with_skill/run-2/  ...
    with_skill/run-3/  ...
    baseline: without_skill/run-1..3/   (or old_skill/run-1..3/ when the baseline is the live skill text)
```

Names the script accepts: the skill is `with_skill` or `new_skill`; the baseline is `without_skill` or `old_skill`
(`PRIMARY_CONFIGS` and `BASELINE_CONFIGS` in the script). The name `baseline` is NOT read as a baseline: it would be
shown as a third configuration and the gap would be wrong. Use `without_skill` (no skill) or `old_skill` (live text:
`owner-decision`, `coordinate-parallel-sessions`). A folder with `grading.json` directly inside (no `run-N`) counts as
one run; that is the old single-run layout of iterations 1 and 2.

## 2. Aggregation command

```
python <skill-creator>/scripts/aggregate_benchmark.py docs/process/skill-evals/<skill>/iteration-<n>
python scripts/process/skill_eval_spread.py docs/process/skill-evals/<skill>/iteration-<n> --runs 3
```

The first writes `benchmark.json` and `benchmark.md` (mean, stddev, min, max per configuration; the viewer reads
them). The second is the project's check: it exits 2 and names the file when a run folder or `grading.json` is
missing (`--runs 3` also fails when a configuration has fewer than 3 runs). Do both; the second decides.

## 3. Reading mean and spread

Per case and overall, per configuration, the checker prints `mean`, `lowest`, `highest` of the run pass rates (passed
statements divided by all statements of that run). Mean = the number to report. Spread = highest minus lowest; for a
gap the larger of the two configurations' spreads is used. The `overall` block pools all statements of all cases for
run 1, run 2, run 3 and takes mean and spread over those three. (`benchmark.md` averages the per-case rates instead;
the two can differ by a point or two; report the checker's and say so.)

## 4. Rule: a gap smaller than the spread is not shown

The line `gap <x> spread <y> shown|not shown`: gap = mean with the skill minus mean of the baseline. If the absolute
gap is not larger than the spread, the line says `not shown` and the packet must say "not shown", never round up.
With only 1 run the spread cannot be measured and the line always says `not shown (only 1 run ...)`.

## 5. A run in a frozen copy of the project

When the case names a commit (column "Set at commit" in `cases-and-statements.md`), each run works in its own copy:
1. `git worktree add <scratch path>/<case>-run-<n> <commit>` (a purpose and a 48 hour limit, rule F1); the run reads
   and writes only inside that copy.
2. The run writes its answer to `<run folder>/outputs/<one named file>`; nothing is committed or asked.
3. The skill text under test is placed in the copy's skill folder (with_skill / new_skill) or left out
   (without_skill) or the live text is kept (old_skill). Never edit the live skill folder.
4. After the run, copy the output out, then remove the copy: links first, then `git worktree remove`.
5. Record the commit in `eval_metadata.json` or the run record. Every run of a case uses the same commit.

## 6. Freezing the statements

1. Statements (every case, open and unseen) are written and, where they could be passed by copying skill wording,
   rewritten once by a helper that has not seen the revised skill text.
2. One commit holds only the statement files (`cases-and-statements.md` or the unseen equivalent), nothing else.
3. Its full sha is written in `docs/process/skill-evals/<skill>/FROZEN.md` (one line: sha, date, number of cases and
   statements), in a later commit; unseen sha goes to the scorer's own file, not into the rewriter's reach.
4. After that commit, any edit to a frozen statement is a fault: `git diff <sha> -- <statement files>` must be empty.
   A needed change is recorded in the owner packet as a new case, never an edit.
5. The first score uses the frozen statements; a score on statements that differ from the frozen sha is void.

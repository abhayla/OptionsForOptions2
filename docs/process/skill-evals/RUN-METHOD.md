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

`scripts/process/skill_eval_run.py` writes each run folder: `outputs/stdout.txt`, `outputs/files/` (files the run made or
changed, never skill text), `run.json` (commit, files placed, variable names, refs), `timing.json`, then `grading.json`.
`status --out <iteration>` lists done, missing and faulty steps and exits 1 if any is not done.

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

`python scripts/process/skill_eval_run.py run ...` does this, in this order:
1. Commit: from the case (SOURCE.md line "Frozen commit", "Task set at commit", "checkout at" or "Frozen copy for the
   runs: commit"; or `frozen_commit` in case.yaml). `--commit` is only for a case naming none; a differing one stops
   the run (exit 2); `plan --list-commits` lists them.
2. Copy: `git archive <commit> | tar -x` into a new folder `<scratch>/<case>-<config>-run-<n>` (an existing folder stops
   the run; it is never deleted). Delete `docs/process/skill-evals-unseen/`, `docs/process/skill-drafts/`, `docs/process/skill-evals/`.
3. Skill by configuration, never editing the live folder. with_skill: only the allowlist of `--skill-dir` is placed:
   SKILL.md, `scripts/`, `references/`, `assets/` and files SKILL.md names by relative path; never `cases.md`,
   `OWNER-PACKET.md`, `evals/`, caches or `.git`. without_skill: the skill's folder is removed from the copy. old_skill:
   the copy keeps the version in the frozen tree (not today's live text) unless `--skill-dir` gives today's live folder.
   `--extra-skill-dir name=path` places a second skill. `coordinate-parallel-sessions` must also replace `lanes`, and
   `owner-decision` (old_skill) needs `--skill-dir`; the script stops otherwise.
4. The case's `place-files.sh` runs in the copy; then `git init` and ONE commit (no history), branch `main`.
5. If the case has `copy-refs.txt`: line 1 `main <commit>` must be the frozen commit; each other line is
   `<ref in the main repository> <ref name in the copy>`; the object is fetched by sha, named, and no remote is left.
   A ref with a commit dated after the frozen commit, or with a frozen folder in its tree, stops the run (exit 2)
   unless `--allow-leaky-refs` is given; the facts per ref are in run.json. Refs bring their own history.
6. `claude -p` runs inside the copy: prompt on standard input, `--model claude-sonnet-5-5`, tools and turns from the
   case, `WebFetch` and `WebSearch` off. Environment is an allowlist (PATH, HOME, LANG, LC_*, TERM, TMPDIR, proxy and
   certificate variables); the names passed are in run.json; no token is passed. The script cannot stop a Bash command
   from using the network. The copy never holds graders, SOURCE.md or case.yaml.
7. The copy is deleted at once unless `--keep-copy`. A failed run (exit not 0, not a timeout) is rerun with `--force`
   and never graded (`grade` exits 2). A timed-out run is graded on what it wrote, with the note "run timed out". A
   later run whose prompt or commit differs from `eval_metadata.json` stops.
8. `grade` gives a second Sonnet call the brief, statements, prompt and a neutral copy of `outputs/` (no configuration
   name in its path); a pass whose evidence is not word for word in the answer counts as a fail; empty output fails all.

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

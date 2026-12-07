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

`scripts/process/skill_eval_run.py` writes each run folder: `outputs/stdout.txt` (the program's answer text),
`outputs/changed-files.txt` (one line per file the run added, changed or deleted against the frozen copy, such as
`file changed by the run: docs/x.md`; so "no file was edited" can be quoted), `outputs/files/` (files the run made or
changed, never skill text), `stream.jsonl` (the program's full result stream, not shown to the grader), `run.json`,
`timing.json`, then `grading.json` (and `grading-2.json` when a second grading was asked for). Beside the run folder,
`attempts-run-<n>.jsonl` holds one line per attempt (outcome, exit code, seconds). `run.json` and `grading.json` carry
`hashes` (sha256 of the prompt, the statement list, the grading standard and every skill file placed; `skill_files` is
`{}` for a run without a skill); `eval_metadata.json` holds the first values. `status --out <iteration>` lists done,
missing and faulty steps and exits 1 if any is not done; `compare-gradings --out <iteration>` prints, per configuration,
how many statements two gradings of the same run scored differently.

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
2. Texts: the statement of each grader file is the text before its first blank line; what follows must start with
   `Kind:`, `Class:` or `Evidence` (real-record notes, never shown to a grader or written to a result), anything else
   stops the run. The script takes sha256 of the prompt, the statements and the grading standard; a later run of the
   same case (or `grade`) with a different value stops (exit 2), as does a different set of skill files placed in the
   same case and configuration. `grade` also checks `git diff --quiet <frozen sha> -- <case>/graders` when the case folder
   or its skill folder holds `FROZEN.md`.
3. Copy: `git archive <commit> | tar -x` into a new random folder `<scratch>/<8 hex>/w` (default scratch
   `/var/tmp/skill-eval`, outside everything that is hidden; the folder name holds neither case nor configuration; an
   `owner.json` beside it records the process id and start time). Delete `docs/process/skill-evals-unseen/`,
   `docs/process/skill-drafts/`, `docs/process/skill-evals/`.
4. Skill by configuration, never editing the live folder. with_skill: only the allowlist of `--skill-dir` is placed:
   SKILL.md, `scripts/`, `references/`, `assets/` and files SKILL.md names by relative path or by repo-root path
   (`.claude/skills/<x>/...`, `docs/process/skill-drafts/<x>/...`); never `cases.md`, `OWNER-PACKET.md`, `evals/`,
   caches or `.git`. without_skill: the skill's folder is removed from the copy. old_skill: the copy keeps the version in
   the frozen tree unless `--skill-dir` gives today's live folder. `--extra-skill-dir name=path` places a second skill;
   `plan` gives the baseline configurations `--old-extra-skill-dir name=path` instead. Skills that replace a live skill
   (`coordinate-parallel-sessions` also replaces `lanes`; `owner-decision` replaces itself) are checked by content: a
   baseline's placed SKILL.md must equal `git show HEAD:.claude/skills/<name>/SKILL.md`, a with-skill one must differ;
   otherwise exit 2. Skill names are plain names (no `/`, no `..`).
5. The case's `place-files.sh` runs in the copy; then `git init` and ONE commit (no history), branch `main`: this is
   the base commit against which changed files are listed.
6. If the case has `copy-refs.txt`: line 1 `main <commit>` must be the frozen commit; each other line is
   `<ref in the main repository> <ref name in the copy>`; the object is fetched by sha, named, and no remote is left.
   A ref with a commit dated after the frozen commit, or with a frozen folder in its tree, stops the run (exit 2)
   unless `--allow-leaky-refs` is given; the facts per ref are in run.json. Refs bring their own history.
7. `claude -p` runs inside the copy in its own process group: prompt on standard input, `--model claude-sonnet-5-5`,
   tools and turns from the case, `--output-format stream-json`, `WebFetch` and `WebSearch` off. Environment is an
   allowlist (PATH, HOME, LANG, LC_*, TERM, proxy and certificate variables; names passed with `--pass-env` are recorded);
   TMPDIR and XDG_STATE_HOME point at private folders of the run; no token is passed. Containment: the call (and the
   grader's call) runs under `unshare --mount --propagation private` with an empty tmpfs mounted over the main checkout,
   `/tmp/claude-0`, `$HOME/.claude/projects` and the iteration folder, so the run cannot read the other answers, the
   drafts or the session logs by absolute path (the login still works: checked with one real call on 7 Dec 2026). It
   does not stop network use. If the namespace cannot be built, or something the call needs lies under a hidden
   folder, the run stops (exit 2) unless `--no-contain` is given; that choice is recorded in run.json. A call that passes
   the timeout has its whole process group killed.
8. Outcome class, from the program's own result: `finished` (exit 0, result `success`), `turn_limit` (the program exits 1
   with `error_max_turns`: graded as it stands with the note "run reached its turn limit"), `timed_out` (graded with
   the note "run timed out"), or `error` (exit 1 of the script; run it again; every attempt is a line in
   `attempts-run-<n>.jsonl`, and after 3 failed attempts the script refuses with exit 2). run.json also records whether
   a with-skill run loaded the skill (`skill_loaded`: a Skill tool call naming it), the skills loaded, and denied tool
   calls. The outputs are built in a staging folder; a `--force` run replaces the earlier run only after its call returned
   (an erroring forced run leaves the old one). The copy is deleted at once unless `--keep-copy`. A failed run is never
   graded (`grade` exits 2).
9. `grade` gives a second Sonnet call a request built inside the script, with `./statements.md` (statement sentences
   only), `./task.md`, `./GRADING-STANDARD.md` and a neutral copy of `outputs/` (no configuration name in its path), in
   the same containment. The grader replies as text, by statement number: `{"expectations": [{"n": 1, "passed": true,
   "evidence": ["quote", ...]}], "notes": []}`; the script fills in the statement text. Evidence may be a list; each
   quote must be found in the body of an output file (never in the script's file headers) after folding case, `*`, `_`,
   backticks, curly against straight quotes and dashes, and have at least 3 words. A pass with a missing quote is
   asked of the grader once more (the whole reply); a pass still missing is scored as a fail and counted in
   `summary.quote_misses` (`quote_misses_first` counts the first reply). For a statement that asks for an absence the
   grader writes `ABSENT: <the exact thing searched for>` (and may also quote lines of `changed-files.txt`); the script
   checks that the searched-for text occurs nowhere in the answer's file bodies. Empty output (only the changed-files
   list) fails all statements. `grade --second` writes `grading-2.json` beside `grading.json`, same rules and a fresh
   call.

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

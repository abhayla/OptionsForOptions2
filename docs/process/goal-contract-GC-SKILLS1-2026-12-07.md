# Goal contract GC-SKILLS1: eight project skills built and proven with Anthropic's skill-creator (2026-12-07)

**Status:** APPROVED (owner, 2026-12-07 00:23 IST, chat: "Yes, the plan is approved"). D1 to D5 are answered
(7 Dec 2026) and written into section 1 and section 8. Never run before this version.
**Executor:** `/goal` in a fresh cloud session of this project (start prompt in section 9). The run rules below hold
with or without `/goal`.
**Standing direction step:** clean-up D-13 (owner, 2026-12-06), beside any step. No product code is touched.
**Written against:** branch `claude/workflow-scan-standing-rule` at `0071a549` (pull request 892), 2026-12-06 23:3x
IST. Pull request 893 holds this file. The new session must be started from a branch that contains it: `main` after
pull requests 892 and 893 are merged, or `claude/gc-skills1-plan`. Plan, research and ledger:
`docs/process/skills-plan-2026-12-06.md`, `docs/process/skills-research-2026-12-06/`,
`docs/process/GC-SKILLS1-ledger.md`.

**Mission, in plain words:** take eight skills through Anthropic's skill-creator method: real test cases, runs with
and without the skill, graded results, a results page for the owner, a revision, a trigger test, an independent check.
The owner chose this list on 7 Dec (section 8). The eight, in build order (riskiest last), with their ledger letters:

| Letter | Name | Kind |
|---|---|---|
| c | `diagnose-failed-github-checks` | new; draft exists (was `ci-red-triage`); first, it proves the method |
| l | `run-live-market-test-day` | new; draft exists (was `live-test-day`); manual start only |
| d | `fix-bug-and-all-similar-cases` | new; draft exists (was `defect-class-fix`) |
| u | `audit-unmerged-branches` | new; no draft; bundles an audit script |
| m | `merge-parallel-session-branches` | new; no draft; manual start only |
| h | `write-session-handover` | new; no draft |
| q | `owner-decision` | existing live skill, extended with the question file for when the owner is away; keeps its name |
| p | `coordinate-parallel-sessions` | split out of the live `lanes` skill; riskiest, so last |

Each skill ends with an owner packet: its numbers, a verdict and a recommendation. A skill that clears its bar
(section 4) is recommended for approval; one that does not is declined on its numbers. Nothing goes live in
`.claude/skills/` during this goal. The live `lanes` and `owner-decision` folders are NOT edited by it: the proposed new
versions sit in `docs/process/skill-drafts/` and go live only after the owner's yes. A short follow-up puts the
approved ones live. Every task is tracked in the ledger, and a task is done only on recorded proof.

**Core:** ONE real case of `diagnose-failed-github-checks` (a saved failed CI log from this repository) is run by a
helper with the skill and by another helper without it, both graded against written pass/fail statements, aggregated
into one benchmark, and shown on a generated results page.
**Proof (task s04, before any of stages B to E):** read back from the files: `benchmark.json` holds one `with_skill`
and one `without_skill` run with a pass rate each; the results page file exists and is over 10 KB; `git status
--short` shows nothing outside the paths this task names. If skill-creator's scripts cannot produce the benchmark or
the page here, HALT (section 5): the method this goal rests on does not run.

## Section 0: Run rules

1. **Idempotent start.** First read: this file, the plan, the ledger, `docs/process/standing-direction.md`, the newest
   `docs/process/session-handover-*.md`, `.claude/skills/improve/SKILL.md`, and the skill-creator skill in full
   (invoke `anthropic-skills:skill-creator`; its folder holds `references/schemas.md`, `agents/grader.md`,
   `agents/analyzer.md`). **Resume branch:** if `origin/claude/gc-skills1` exists, check it out and read the ledger from
   it; never recreate it. Only when it does not exist does task s01 create it. A resumed session re-reads this contract,
   the ledger and `docs/process/skill-evals/GC-SKILLS1-proofs/usage.md` before anything else. Then run `python
   scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md`
   once it exists. A row whose done line already holds is kept, not redone. **A new session resumes from the ledger:**
   it starts at the first row that is not `DONE`, `DECLINED`, `N/A`, `PARKED` or `BLOCKED-OWNER` and redoes nothing that
   holds. A resumed `IN PROGRESS` row restarts at its own step and its partial outputs are discarded.
2. **The ledger decides.** Update a row in the same turn its state changes. A row is `DONE` only with a proof (the
   command and its result line), an evidence file that exists in the repository, a `Built by` entry, and a `Verified
   by` entry from a different helper that did not build it. Raw proof output is saved in
   `docs/process/skill-evals/GC-SKILLS1-proofs/<id>.txt`. The `verifier` helper type cannot write files, so the main
   session saves the verifier's reply verbatim as `<id>-verify.md` beside it, and the file's first line is `Verifier:
   <helper type> <date and time IST>; built nothing in this task`. The checker requires that first line. The goal is
   finished only when the checker prints `LEDGER COMPLETE` (section 6).
3. **The task picks the model.** The main session asks, splits, routes, verifies and reports. Building, test runs
   and skill runs go to Sonnet helpers of a type that can write files (`builder`, `builder-b`, `builder-c`);
   mechanical edits go to Haiku; independent checks go to the `verifier` type with the model set to Sonnet. Opus is
   not used. Every helper brief carries `Budget: <N> min wall-clock, <M> tool calls` (at most 80 percent of the
   helper type's turn limit) and names its model.
4. **Name the step.** Every brief and commit subject starts `GC-SKILLS1 <task id>`; every brief names clean-up D-13.
5. **Skill-creator is the method.** Follow its SKILL.md order: test cases, then with-skill AND baseline runs spawned
   in the same turn, timing saved from each completion notice, grading with `agents/grader.md`, then
   `python -m scripts.aggregate_benchmark`, an analyst pass, then `eval-viewer/generate_review.py --static`. Do not
   write a custom results page. Do not skip the baseline.
6. **Owner away.** The run is unattended. Never ask the owner and never wait for the owner (waiting for a background
   run is allowed). A question goes to `docs/process/owner-questions-2026-12-07-gc-skills1.md` with a recommendation,
   and the work that does not depend on it continues. No question tool call between 22:00 and 08:00 IST (a hook
   refuses it).
7. **Two rounds per item, then park or decline** (run-discipline B1). A parked row names its `parked` issue.
8. **Never edit kit files** (`.claude/rules/kit/`, `.claude/kit/`, `.claude/hooks/`, `.claude/agents/`, `tools/`,
   `.claude/skills/deliver/`, `.claude/skills/intake/`). A kit fault is listed in task s51.
9. **Scratch work stays out of the checkout.** Skill workspaces and the trigger test run under the session's
   scratchpad; only the files section 3 names are copied into the repository. Scratch folders hold only work that can
   be re-created. The snapshot of a live skill (for q and p) is taken with `git show <sha>:.claude/skills/<name>/...`
   into scratch; `<sha>` is the commit of `origin/main` at s01, which s01 writes in the ledger's header line `Base
   commit
   of origin/main at s01:` so any session can re-create the snapshot.
10. **Work survives a lost session.** After EVERY row that becomes `DONE`, `DECLINED`, `N/A`, `PARKED` or
    `BLOCKED-OWNER`,
    commit and push the ledger, that row's proof files and its evidence. Work on draft folders and `docs/process/`
    takes the documentation-only lane of `python scripts/orchestrator/prepush.py`, which the tool itself chooses when
    every changed path is a records document. Anything under `.claude/` or any script or test takes the full lane (about
    11 to 14 minutes for the full lane); stage A's scripts and tests therefore take the full lane, once per task. The
    pre-push command is in section 4.
11. **Long waits.** Before any run over 10 minutes, set a wake-up; never end a turn with only a background run and no
    wake-up. If no wake-up tool works, run the long command as a background task and rely on its completion notice.
    Never end a turn with neither a pending background task nor a wake-up.

## Section 1: Decisions (owner; fill in before the run)

All five decisions are answered (see the last column).

| Id | Decision | Recommendation | Default if PENDING | Owner's answer |
|---|---|---|---|---|
| D1 | Go-live: the owner approves each skill from its packet after the run (rule I4, the improve skill and D-13 all say the owner approves each). Alternative: pre-approve the eight now. | Approve each from its packet | Approve each from its packet | DECIDED (owner, 2026-12-07 00:06 IST): approve each skill from its packet after the run |
| D2 | Always-loaded text: which cuts of plan section 8 | Items 1 to 3 | None | DECIDED (owner, 2026-12-07 00:06 IST): yes, cuts 1 to 3 of plan section 8 only |
| D3 | The session may merge its own pull request when checks are green | Yes | No | DECIDED (owner, 2026-12-07 00:06 IST): yes, the session may merge its pull request when checks are green |
| D4 | Include the `lanes` split and candidates 5, 6, 9 and 10 (eight skills in all). The `lanes` edits happen only after the owner approves. | No | No | **DECIDED**: yes, all of them (owner, 2026-12-06 23:41 IST, section 8) |
| D5 | Trigger test: 3 rounds, 2 runs per request | Yes | Yes | DECIDED (owner, 2026-12-07 00:06 IST): 3 rounds, 2 runs per request |

D2 note: item 5 of the plan's cuts (a shorter model-routing rule) would move text into the live `lanes` skill, which
this goal never edits. Item 5 can therefore only be chosen for after the run.

## Section 2: Read first: gates that will stop a careless session

- Helper calls need a `Budget:` line and a model; a Fable helper needs a `Why Fable:` line, an Opus one `Why Opus:`.
- A turn that claims done, pass or merged, over 200 characters, ends with a table `| Claim | Evidence (command run
  this turn + result line) |`.
- A turn after an owner answer needs a decision row, or ends `No spec change: <reason>`.
- `git push` needs the pre-push marker for HEAD. No `--no-verify`, no `-n`, no bypass variable.
- A commit, push or merge may follow a gate only through `&&`; never after `;`, `||` or a pipe.
- Shell text may not mention the hooks folder or the settings file under `.claude/`; read them with the Read tool.
  A `claude` command line must carry `-p`.
- Issues are filed with `python scripts/orchestrator/gh_issue.py`; merges go through
  `python scripts/orchestrator/merge.py <pr> --reviewed-sha <40-character sha>`.
- No `git stash` in a worktree, no checkout or restore over modified paths, kill by process id only.
- Any change under `.claude/` or any script or test takes the full lane of `prepush.py` (about 11 to 14 minutes);
  files under `docs/process/` and the draft folders take its documentation-only lane.
- `gh` porcelain (`gh pr`, `gh run`, `gh issue`) is refused in cloud sessions; use `gh api`.
- Tooling facts (skill-creator folder, flags, the scratch-folder rule for the trigger test): plan section 2.3 and
  `docs/process/skills-research-2026-12-06/tooling-research.md`.

## Section 3: Tasks

Evidence files for a skill live in `docs/process/skill-evals/<skill>/iteration-<N>/` (copied from the scratch
workspace: `benchmark.json`, `benchmark.md`, every `eval_metadata.json`, `grading.json` and `timing.json`, and the
outputs when they are text under 50 KB). Proof files live in `docs/process/skill-evals/GC-SKILLS1-proofs/`. `<S>`
below is the skill's letter: c, l, d, u, m, h, q or p. The 82 ids, which the checker's constant must equal:

```
s01 to s05                                  (5)
c1 to c9, l1 to l9, d1 to d9                (27)
u1 to u9, m1 to m9, h1 to h9                (27)
q1 to q9, p1 to p9                          (18)
s40, s50, s51, s61, s60                     (5)
```

The nine steps of each letter are the rows `<S>1` to `<S>9` of stage B.

### Stage A: foundations

| # | Task | Done when |
|---|---|---|
| s01 | Start. If `origin/claude/gc-skills1` exists, check it out (never recreate it). Only otherwise create it from `origin/main` if this contract is on main, else from `origin/claude/gc-skills1-plan`; record which in the ledger. Write the commit sha of `origin/main` into the ledger's header line `Base commit of origin/main at s01:`. Create `docs/process/skill-evals/GC-SKILLS1-proofs/usage.md` (running totals of helper runs and trigger-test calls). | `git show origin/main:.claude/rules/project/improve-proactively.md` contains `I4 Repeats` (or the plan branch is the base, recorded); `python scripts/process/workflow_scan.py --summary` prints one line. |
| s02 | Ledger checker `scripts/process/goal_ledger_check.py` (standard library only) with tests in `tests/hooks/` (marked `repo_scan` if they read the repository; no wall-clock assertions). Rules a to i below. | Failing tests written first, then green (both lines quoted); planted faults each give exit 1: a missing id, an extra id, a repeated id (rule a); a status word on a row where it is not allowed (rule c); a `DONE` row whose builder equals its verifier (rule d); a `DECLINED` row whose numbers meet the bar (rule e); an empty evidence file (rule d); a run on the real ledger prints `LEDGER OPEN` with the true counts; a committed `benchmark.json` that differs from its `grading.json` files by more than 0.01, and a `<id>-verify.md` without the `Verifier:` first line, each give exit 1 (rules d and e). |
| s03 | `workflow_scan.py --check-skills`: the draft rules applied to `.claude/skills/*/SKILL.md`. It gains `--require-evals <name>` (the skill has at least 3 case folders under `evals/`, each with `prompt.md`, a `case.yaml` holding `schema_version`, `name` and `expected_outcome`, and at least 3 grader files) and a `--drafts` switch, so the same structure check runs on `docs/process/skill-drafts/<name>/` (used by step 1) and on `.claude/skills/<name>/` (used after the owner's yes). The six skills that exist today are reported, never failed. | Tests first, then green; a real run lists the six skills with their line counts; a planted draft with two cases prints a failure. |
| s04 | The core proof (see the top of this file), on a real failed log fetched with `gh api` and saved under the draft's `evals/<case>/files/`. | The three read-backs of the proof hold; the evidence files are in `docs/process/skill-evals/diagnose-failed-github-checks/iteration-0/`. |
| s05 | Trigger test proven safe: from a scratch folder holding an empty `.claude/` folder and a copy of one draft, run `python -m scripts.run_eval` with one request, one run, one worker. | The result line is quoted; `git status --short` in the checkout is empty before and after; no file was left in the checkout's commands folder. |

**Ledger checker rules (task s02).** The checker is `scripts/process/goal_ledger_check.py`.

1. a. The ledger must hold exactly the expected ids, each once: s01 to s05, the nine steps for each of c, l, d, u, m,
   h, q, p (72 rows), s40, s50, s51, s61, s60 (82 rows; the final report is not a row). The id list is a constant in the
   checker. A missing, extra or repeated id is an error.
2. b. Columns: `| Id | Task | Status | Built by | Proof (command -> result line) | Evidence file | Verified by |`.
3. c. Status words allowed per row: `DONE` anywhere. `DECLINED` only on step 1 of u, m, h (u1, m1, h1; evidence in
   rule d below) and on step 6 of every skill (c6, l6, d6, u6, m6, h6, q6, p6). `N/A` only on s40, on step 7 of any
   skill, and on steps
   2 to 8 of a skill whose step 1 is `DECLINED`. `BLOCKED-OWNER` only on s60. `PARKED` only on rows of the skills l, d,
   u, m, h, q,
   p and on s40, s50, s51, and only with `#<issue number>`. `TODO` and `IN PROGRESS` anywhere, but they keep the ledger
   open. Rows s01 to s05, c1 to c9 (the first skill proves the method), s60 and s61 can never be parked.
4. d. `DONE` needs: a proof cell with a backticked command and a result after `->`; an evidence file that is tracked
   by git, non-empty and under `docs/process/skill-evals/`; the result line of the proof found verbatim in the file
   `docs/process/skill-evals/GC-SKILLS1-proofs/<id>.txt` (the raw output of the proof command, saved by the builder);
   `Built by` and `Verified by` both filled and different; and the file
   `docs/process/skill-evals/GC-SKILLS1-proofs/<id>-verify.md` present, non-empty and starting with the line
   `Verifier: <helper type> <date and time IST>; built nothing in this task`. A `DECLINED` row at u1, m1 or h1 also
   needs
   `docs/process/skill-evals/<name>/cases-found.md` (see the notes on stage B).
5. e. For step 6 of every skill (c6, l6, d6, u6, m6, h6, q6, p6) the checker recomputes each pass rate from every
   `grading.json` of the final iteration (fields `expectations[].passed`). It fails the row if the committed
   `benchmark.json` differs from that by more than 0.01, or if the status (`DONE` or `DECLINED`) disagrees with the
   skill's bar: the standard bar of section 4 for c, l, d, u, m, h; the q bar and the p bar of the stage B notes for q
   and p. For q and p the checker reads the `old_skill` runs in place of `without_skill`. For q and p, case folder names
   carry a prefix the checker reads: q uses `away-` (owner-away cases, at least 3) and `routine-` (existing routine, at
   least 2); p uses `coord-` (coordinator cases, at least 3) and `lane-side-` (at least 1). For p the checker itself
   computes the line loss: the lines of the proposed shortened `lanes` SKILL.md in `docs/process/skill-drafts/lanes/`
   against `git show <sha>:.claude/skills/lanes/SKILL.md`, with `<sha>` read from the ledger's header line. No file
   written by a verifier is trusted for a number. The proposed versions live in
   `docs/process/skill-drafts/owner-decision/` (q) and, for p, `docs/process/skill-drafts/coordinate-parallel-sessions/`
   plus `docs/process/skill-drafts/lanes/` (the shortened `lanes`).
6. f. `N/A` and `BLOCKED-OWNER` need a reason of 5 or more words in the proof cell. `N/A` on a step 7 row is accepted
   only when the same skill's step 6 is `DECLINED`, or its SKILL.md carries `disable-model-invocation: true` (the
   checker reads `docs/process/skill-drafts/<name>/SKILL.md`; l and m are manual start only), or its step 1 is
   `DECLINED`. `N/A` on steps 2 to 8 (step 8
   included) is accepted only when step 1 of the same skill is `DECLINED` and its proof cell says "declined at step 1".
7. g. A malformed row is an error, never skipped.
8. h. Output: the checker prints its own sha256 on every run. It prints `LEDGER COMPLETE: <counts> checker=<sha256>`
   and exits 0 only when there is no error and no `TODO` or `IN PROGRESS`; otherwise `LEDGER OPEN: <counts>` plus one
   line per fault and exit 1.
9. i. After s02 is verified, the main session saves the verifier's reply as
   `docs/process/skill-evals/GC-SKILLS1-proofs/checker.sha256`: its first line is `Verifier: <helper type> <date and
   time
   IST>; built nothing in this task`, its second line is the checker's sha256 alone. Any later change to the checker
   needs
   a new verifier record with the reason. The final turn prints `sha256sum` of the checker beside that file.

### Stage B: one skill at a time, in the order c, l, d, u, m, h, q, p (names in the mission table)

| # | Task | Done when |
|---|---|---|
| `<S>1` | Test cases. (For u, m, h write the draft first: see the notes under this table.) At least 3 case folders under the draft's `evals/`, each from a real dated case in its `cases.md`, in the layout of skill-creator's `references/schemas.md`: `prompt.md` with its settings block, `case.yaml` with `schema_version`, `name`, `expected_outcome`, real input files under `files/`. Each pass/fail statement (at least 3 per case, each about the result itself, each checkable from the outputs) is its own file `graders/NN-few-words.md` with the block schemas.md prescribes: "The block on top is always the same": `type: llm`, `focus: trace`, `weight: 1`, then the statement as the body. Where a case has input files, schemas.md requires: "end the prompt with a line `Input files: orders.csv, notes.txt`; add this `place-files.sh` next to `prompt.md`" and "name it in `case.yaml`: `context: scaffold_script: place-files.sh`". The same statements go in the `assertions` list of each `eval_metadata.json`. For l and m the draft must carry `disable-model-invocation: true` in `docs/process/skill-drafts/<name>/SKILL.md`, the file the checker reads for that flag. For q and p, case folder names carry the prefixes of rule e (`away-` and `routine-` for q; `coord-` and `lane-side-` for p). For `diagnose-failed-github-checks` only two real saved logs exist (runs 47152341651 and 46213797723): fetch a third real failed job log with `gh api`; if none can be fetched, build the third case from the real lines quoted in the friction log for 2026-11-29 and mark the case `reconstructed` in its `case.yaml` name and in the ledger. | `python scripts/process/workflow_scan.py --check-skills --require-evals <name> --drafts` (flag built in s03) prints PASS for the case structure: 3 or more case folders, each with `prompt.md`, a `case.yaml` holding the three fields, 3 or more grader files. |
| `<S>2` | Iteration 1 runs. For every case, a with-skill helper and a no-skill helper spawned in the same turn, on Sonnet; `eval_metadata.json` written per case; `timing.json` saved from each completion notice. | Each case folder holds `with_skill/outputs/` and `without_skill/outputs/`, both non-empty, and both timing files. |
| `<S>3` | Grade every run per `agents/grader.md` (fields `text`, `passed`, `evidence`), aggregate, run the analyst pass per the section "Analyzing Benchmark Results" of `agents/analyzer.md`, and generate the static results page. The page is COMMITTED as `docs/process/skill-evals/<name>/iteration-<N>/review.html`. Also try to publish it as a private Artifact; if publishing is refused or unavailable, record that in the ledger and continue. | `benchmark.json` lists every run; `review.html` exists and is over 10 KB; the analyst notes name any statement that passes both with and without the skill. |
| `<S>4` | Revise the skill from the results (explain why a step matters, cut what earned nothing, bundle a script for work every run repeated, replace non-discriminating statements), then re-run ALL cases with and without into `iteration-2/`. A third iteration is allowed once; then stop. | `iteration-2/benchmark.json` exists and `docs/process/skill-evals/<name>/CHANGES.md` lists each change to the skill with the benchmark line or output that caused it (at least one item). |
| `<S>5` | One with-skill pass of every case on Haiku. | Pass rate recorded in the ledger and in `benchmark.md` as a note. |
| `<S>6` | Verdict against the bar of the skill: final-iteration with-skill pass rate at least 0.80 AND at least 0.20 above the no-skill rate, both read from the final `benchmark.json` (all statements counted); q and p have their own bars (notes under this table). Status `DONE` when the bar is met, `DECLINED` when it is not. | The ledger row carries both rates; the ledger checker recomputes both from every `grading.json` of the final iteration, compares them with the committed `benchmark.json` (0.01) and rejects a status that disagrees with the numbers. |
| `<S>7` | Trigger test. `N/A` (with the reason) when step 6 is `DECLINED` or the skill carries `disable-model-invocation: true` (l and m); otherwise: 20 requests, 10 that should trigger and 10 near-misses that should not, realistic and detailed; `python -m scripts.run_loop` from the scratch folder, `--max-iterations 3`, 2 runs per request (or D5's answer), the session's model id; apply `best_description`. | The before and after descriptions and the held-out score are in the ledger; the request set is saved beside the evidence files. |
| `<S>8` | Independent verification (`N/A` on a skill declined at step 1; otherwise always required, also for a skill declined at step 6) by a verifier that built nothing in this stage: re-derive both pass rates from the `grading.json` files with its own script; read two outputs against their statements; run each bundled script's `--self-test`; run `--check-drafts`; run skill-creator's `python -m scripts.quick_validate <skill folder>` and quote its line; for a manual-only skill show it loads when named, from the scratch folder. The main session saves the verifier's reply verbatim as `docs/process/skill-evals/GC-SKILLS1-proofs/<id>-verify.md`, first line `Verifier: <helper type> <date and time IST>; built nothing in this task`. | The block gives the same rates (to 0.01), `self-test: PASS`, `PASS` for the draft and the validator line; any difference reopens the row it concerns. |
| `<S>9` | Owner packet (NOT go-live). Write `docs/process/skill-evals/<name>/OWNER-PACKET.md`: one-paragraph purpose; cases; with-skill rate, no-skill rate, difference; Haiku rate; trigger score before and after (or why not applicable); the validator line; the path of `review.html` and the Artifact link if any; steps still marked `(proposed)`; verdict and recommendation (approve / decline) in plain English. Nothing is moved into `.claude/skills/` by this goal. | The file exists with every heading filled. |

**Notes on stage B.**

- **Manual start only:** l (`run-live-market-test-day`) and m (`merge-parallel-session-branches`). Their trigger test
  (step 7) is `N/A`, with the reason in the proof cell.
- **Skills with no draft yet: u, m, h.** Step 1 starts by writing the draft in `docs/process/skill-drafts/<name>/` the
  way skill-creator's sections "Capture intent", "Interview and research" and "Write the SKILL.md" say, from real
  project sources only (candidate evidence: `docs/process/skills-research-2026-12-06/deep-scan.md` section 3 and
  `docs/process/improve-pass-2026-12-06.md` sections C and D). `cases.md` holds 3 or more real dated cases, and
  `--check-drafts` passes. Known real cases: u has 4 (friction log 2026-12-06, the row on 9 missed branches;
  `docs/process/UNMERGED-BRANCHES.md`; `branch-cleanup-2026-11-07.md`; `archived-branch-audit-2026-11-07.md`) and
  bundles an audit script (cherry patches plus a content check against `main`, per branch); m sequences the scripts
  that exist in `scripts/orchestrator/` (`merge.py`, `merge_preflight.py`, `land.py`, `merge_audit.py`,
  `overlap_gate.py`) and bundles none of its own unless a case shows a gap; h has 66 handover files and a lint
  (headings DONE, PENDING, BLOCKED, PARKED, NEXT; every PARKED line names an issue; NEXT names a command). If fewer than
  3 real dated cases can be found, step 1 is `DECLINED`, steps 2 to 8 are `N/A` ("declined at step 1"), and step 9 (a
  short owner packet saying why) is still written. `DECLINED` at step 1 needs an evidence file
  `docs/process/skill-evals/<name>/cases-found.md` listing every real dated case found with its source, and a search
  log of where the builder looked (at least: friction log, improve pass, deep scan, git log, handovers). It also needs
  a `<id>-verify.md` in which a verifier confirms it searched the same sources and found no further case.
- **Changes to a live skill: q and p.** The working copy lives in `docs/process/skill-drafts/<name>/` (q:
  `owner-decision`; p: `coordinate-parallel-sessions` plus a shortened `lanes`). The baseline run uses the CURRENT live
  skill, not "no skill": skill-creator's "improving an existing skill" says to snapshot the live folder first and send
  the baseline runs to `old_skill/`. The live `lanes` and `owner-decision` folders are NOT edited by this goal; the
  proposed new versions go live only after the owner's yes.
  - **q bar** (`owner-decision` extended with the away-file shape; evidence: 37 files contain "Business call:" and 20
    `owner-questions-*.md` files exist): new pass rate at least 0.80, at least 0.20 above the old skill on the
    owner-away cases, and not lower than the old skill on at least 2 cases of the existing owner-decision routine.
  - **p bar** (coordinator-only lines move out of `lanes`; evidence: 55 files with SAFE TO CLOSE, friction rows L29,
    L31, L36, L38, L40 where L40 cost 3 hours): the split skill plus the shortened `lanes` together pass at least 0.80
    and not more than 0.05 below the current `lanes` on the same coordinator cases, AND a lane-side case (a helper
    session that is not the coordinator) still passes with the shortened `lanes`, AND `lanes` loses at least 80 lines.
    Sections of the live `lanes` that are coordinator-only and move out, by heading (lines counted on 7 Dec 2026 from
    the live file, heading included): `Reporting (coordinator side)` 9; `Coordinator: finish line, batches and waves`
    60; `The coordinator's own size` 16; `The sweep checks every actor` 11. True total: 96 lines. The movable total is
    under 130, so the bar is 80 lines, not 100. `Closing a lane` (18 lines) stays in `lanes`: it is mixed, because
    steps 1 and 2 are the lane's own duty (push, report `SAFE TO CLOSE`) and only steps 3 to 5 are the coordinator's.
    The checker computes the line loss itself (rule e).
  - The section "A live test day" of `lanes` moves to `run-live-market-test-day` only after the owner approves l.
- **Riskiest last.** p goes last because every parallel session loads `lanes`.

### Stage C: always-loaded text (only the cuts D2 names)

| # | Task | Done when |
|---|---|---|
| s40 | Runs only on the owner's D2 answer (it is outside D-13's text). Apply each cut ticked in D2 (plan section 8). Move text, never drop meaning. | A table file `docs/process/skill-evals/GC-SKILLS1-proofs/s40-moves.md` maps each removed sentence to the `file:line` of its new home, and a grep of a key phrase per row finds it there; `python tools/kit_selftest.py .` BUDGET line quoted before and after. D2 `none` makes this row `N/A`. |

### Stage D: non-skill fixes (file, do not build)

| # | Task | Done when |
|---|---|---|
| s50 | File the six top hook-or-script fixes (plan section 9) as `deferred` issues with their friction-log evidence, recorded as deferred items under run-discipline C4. Command form (read from `scripts/orchestrator/gh_issue.py`, whose usage line is `gh_issue.py <repo-key> <label> <title> <body-file> [--stage <stage>]`): `python scripts/orchestrator/gh_issue.py app deferred "<title>" <body-file> --stage all`. Repo key `app` is this repository (`kit` is the kit repository, which this session cannot reach); label `deferred`; `--stage` is app-only and also adds the `staged` label and appends the issue to `docs/process/coverage-stages.yaml`; stage `all` is the standing-rule value for a process issue with no stage of its own. Never while a prepush runs. The sixth: a gh api fallback for scripts/orchestrator/merge.py and land.py so a cloud session can merge (friction log, 5 and 6 Dec). | Six issue numbers in the ledger. |
| s51 | Write `docs/process/harvest-candidates-2026-12-07.md`: the kit-owned fixes the deep scan found, each with its evidence, for the owner to file in the kit repository; recorded as deferred items under run-discipline C4. | File exists with at least 3 items, each naming a source file. |

### Stage E: close

| # | Task | Done when |
|---|---|---|
| s61 | Handover `docs/process/session-handover-2026-12-07-gc-skills1.md` (DONE / PENDING / BLOCKED / PARKED / NEXT); friction-log rows for anything that met a threshold; statuses of processed rows updated; `docs/process/workflow-scan-reviewed.md` updated. It comes BEFORE the final push, so nothing in it depends on s60. | Files changed in a commit; `workflow_scan.py --summary` quoted. |
| s60 | Final full pre-push check, push, pull request marked ready, online checks green on the head commit. That commit already holds the final ledger state except s60's own row. Then one last documentation-only commit records s60's row, and the merge (if D3 is yes) follows through `merge.py`. Bounds: at most 2 fix rounds on red checks, and a job gets at most one re-run. If online checks are still red after 2 fix rounds, or the merge is refused, s60 is `BLOCKED-OWNER` with the pull request number and the failing check's name. | `TOTAL PASS` quoted; every online check green or skipped on the head commit; merged, or `BLOCKED-OWNER` with the pull request number and the check name. Known on 6 Dec: merge.py fails in a cloud session (its close check calls a gh command the session refuses); try it once, and on that failure set BLOCKED-OWNER, never merge another way. |

## After the owner's yes (not part of this goal)

For each skill the owner approves from its packet:

1. c, l, d, u, m, h: move its folder from `docs/process/skill-drafts/<name>/` to `.claude/skills/<name>/`.
2. q: replace the live `.claude/skills/owner-decision/` folder with the approved version from the drafts folder.
3. p: add `.claude/skills/coordinate-parallel-sessions/` and replace the live `lanes` with the shortened version.
4. l: replace the section "A live test day" of `lanes` with one pointer line.
5. Run `python scripts/process/workflow_scan.py --check-skills --require-evals <name>`; it must print PASS.
6. Confirm the skill count is 15 or fewer. The arithmetic: 6 live skills today; c, l, d, u, m, h add 6 (12); p adds
   one new folder (13); q and the shortened `lanes` replace folders that already exist and add none. Total 13, cap 15.
7. Run the full pre-push check (section 4), then open a pull request.

This takes about 20 minutes plus one pre-push run, for the whole set or per skill.

## Section 4: Gates

- Pre-push has two lanes, both inside `python scripts/orchestrator/prepush.py`, and the tool chooses: the
  documentation-only lane when every changed path is a records document (draft folders, `docs/process/`), and the full
  lane (about 11 to 14 minutes) for anything under `.claude/` and any script or test.
- Pre-push: `env -u HTTPS_PROXY -u HTTP_PROXY -u https_proxy -u http_proxy -u ALL_PROXY -u all_proxy -u
  TEST_DATABASE_URL -u TEST_ADMIN_DATABASE_URL -u ALEMBIC_DATABASE_URL -u OFO_REQUIRE_DB_TESTS python
  scripts/orchestrator/prepush.py --jobs 2`, with `/usr/local/bin` first on PATH, in the background with a long
  timeout, output to a scratch log; it must end `TOTAL PASS`. Before it: the repo-scan tests on any new test file
  (`python -m pytest tests -m repo_scan -q`), the ruff ratchet, and `python tools/kit_settings.py . --check`.
- The bar for a skill: plan section 4. With-skill pass rate at least 0.80 and at least 0.20 above the no-skill rate,
  all statements counted (c, l, d, u, m, h). q and p have the bars in the stage B notes, against `old_skill`. The
  numbers come from the final `benchmark.json`, never from memory.
- A `DONE` claim in chat carries its evidence table.

## Section 5: Failure budget and hard stops

- HALT (write the handover, print the checker's output, stop): the core proof s04 cannot be produced; a kit file
  would have to be edited; a product source file (`backend/`, `frontend/`) would have to change; any path to a real
  order or the production database; a secret would have to be written.
- c1 to c8 cannot be parked: if the first skill cannot complete steps 1 to 8, HALT, because the method is unproven.
- Turn bound: a session stops after 900 turns, writes the handover and prints the checker's output. The run is expected
  to need more than one session (rough estimate: 1,100 to 1,400 main-session turns in all). The next session resumes
  with the same prompt.
- Caps: at most 500 helper runs and 800 trigger-test calls in total. Running totals are kept in
  `docs/process/skill-evals/GC-SKILLS1-proofs/usage.md`, updated in each row's commit; the caps are counted across
  sessions from that file. At a cap, finish the skill in hand, set the remaining rows of the other skills `PARKED` with
  an issue where the checker allows it, and close through stage E.
- Two rounds per item, then park or decline. A declined skill does not leave the goal unmet: it is a result. All eight
  skills declined is a valid result; say so in the first line of the report.
- A row left `PARKED` or `BLOCKED-OWNER` is named in the final report's first lines.
- Work must survive a lost session: after every closed row, commit and push the ledger, that row's proof files and
  its evidence (rule 10 of section 0). A lost session costs at most one row.
- A new session resumes from the ledger and from `origin/claude/gc-skills1`: rule 1 of section 0.

## Section 6: Done (results)

The goal is met when, in the final turn, these commands are run with no pipe and their raw output is in the
conversation:

1. `python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md && echo EXIT=0`, showing
   `LEDGER COMPLETE` and `EXIT=0`.
2. `sha256sum scripts/process/goal_ledger_check.py` and `cat docs/process/skill-evals/GC-SKILLS1-proofs/checker.sha256`:
   the checker's value equals the second line of the file (its first line is the verifier line).
3. `git rev-parse HEAD` and `git ls-remote origin claude/gc-skills1`: the two shas match.

In words: every row is `DONE`, `DECLINED`, `PARKED`, `BLOCKED-OWNER` or `N/A` where its rule allows, each with what
the checker demands, and nothing is `TODO` or `IN PROGRESS`. The final report of section 7 has also been given.

## Section 7: Final report

The final report is not a ledger row. Its turn runs, with no pipe, exactly: `python scripts/process/goal_ledger_check.py
docs/process/GC-SKILLS1-ledger.md && echo EXIT=0`, then `sha256sum scripts/process/goal_ledger_check.py` and `cat
docs/process/skill-evals/GC-SKILLS1-proofs/checker.sha256`, then `git rev-parse HEAD` and `git ls-remote origin
claude/gc-skills1`; the checker's sha256 must equal the second line of that file and the two commit shas must match.

Bad news first. If all eight skills were declined, say so in the first line. One table per skill: cases, with-skill
rate, no-skill rate, difference, Haiku rate, trigger score, verdict, results-page path or link, owner packet path.
Then: rows parked or waiting on the owner; what was filed; the always-loaded size before and after; helper runs and
trigger calls used against the caps; the evidence table; the checker's final line. Plain English.

## Section 8: Authorization trail

- 2026-12-06 (owner, chat): intent confirmed as three steps, points A, B and C; "create a detailed plan for me to
  review ... then goal prompt which will complete this plan"; a task is done only when implemented, tested and
  verified.
- 2026-12-06 23:41 IST (owner, chat, tonight): "Include all these skills in the plan with the new names - 1 to 6, 9,
  10". He also asked that names be "self-explanatory, user-friendly, and easy to understand from their name". Candidates
  1 to 6, 9 and 10 of plan section 2.1 are the eight skills of this goal. **D4 is thereby answered** (yes: the `lanes`
  split and candidates 5, 6, 9 and 10 are included). It overrides the earlier recommendation of three skills.
- 2026-12-07 00:23 IST (owner, chat): "Yes, the plan is approved". The plan `docs/process/skills-plan-2026-12-06.md`
  is approved as written at commit 9306a4fb.
- 2026-12-07 00:06 IST (owner, chat): "Go with your recommendations for D1, D2, D3, D5". D1: the owner approves each
  skill from its packet. D2: cuts 1 to 3 only, so task s40 runs with those three. D3: the session may merge when
  checks are green (and see the known cloud merge fault under s60). D5: 3 rounds, 2 runs per request. Approval of the
  plan as a whole: given at 00:23 IST the same night (line above).
- Task s40 runs only on the owner's D2 answer, because it is outside D-13's text.
- Tasks s50 and s51 record deferred items under run-discipline C4.

## Section 9: Start prompt (paste into a new cloud session started from a branch that holds this file)

```
/goal Complete docs/process/goal-contract-GC-SKILLS1-2026-12-07.md. Read that file, docs/process/skills-plan-2026-12-06.md and docs/process/GC-SKILLS1-ledger.md first and follow the contract's run rules (section 0) exactly: the main session only routes and verifies, helpers do the work, every task is tracked in the ledger, and a row is DONE only with a proof command and result line, an evidence file that exists, and a check by a helper that did not build it. The owner is away: never ask the owner and never wait for the owner; write questions to the owner-questions file named in the contract and continue. The goal is met only when, in the final turn, these commands have been run with no pipe and their raw output is in the conversation: the checker command `python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md && echo EXIT=0` showing LEDGER COMPLETE and EXIT=0; sha256sum of the checker equal to the value recorded in the proofs folder; git rev-parse HEAD equal to the sha from git ls-remote origin claude/gc-skills1; and the final report of section 7 has been given. Printing those words without running the commands does not meet it. Stop instead, with the handover written and the checker's output printed, if a hard stop of section 5 is reached or after 900 turns per session. If this session ends before the ledger is complete, a new session started with this same prompt resumes from the ledger.
```

If `/goal` is not available in the session, paste the same text without the leading `/goal`: the run rules and the
checker are the same, and the session ends its work only on `LEDGER COMPLETE` or a hard stop.

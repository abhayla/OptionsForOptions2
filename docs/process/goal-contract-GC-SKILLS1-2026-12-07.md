# Goal contract GC-SKILLS1: three project skills built and proven with Anthropic's skill-creator (2026-12-07)

**Status:** DRAFT. Runs after the owner approves `docs/process/skills-plan-2026-12-06.md`. His answers to decisions D1
to D5 are written into section 1 and section 8 before the first run. A decision still `PENDING` takes the default
stated in section 1.
**Executor:** `/goal` in a fresh cloud session of this project (start prompt in section 9). The run rules below hold
with or without `/goal`.
**Standing direction step:** clean-up D-13 (owner, 2026-12-06), beside any step. No product code is touched.
**Written against:** branch `claude/workflow-scan-standing-rule` at `0071a549` (pull request 892), 2026-12-06 23:3x
IST. Pull request 893 holds this file. The new session must be started from a branch that contains it: `main` after
pull requests 892 and 893 are merged, or `claude/gc-skills1-plan`. Plan, research and ledger:
`docs/process/skills-plan-2026-12-06.md`, `docs/process/skills-research-2026-12-06/`,
`docs/process/GC-SKILLS1-ledger.md`.

**Mission, in plain words:** take the three skill drafts in `docs/process/skill-drafts/` (`ci-red-triage`,
`live-test-day`, `defect-class-fix`) through Anthropic's skill-creator method: real test cases, runs with and without
the skill, graded results, a results page for the owner, a revision, a trigger test, an independent check. Each skill
ends with an owner packet: its numbers, a verdict and a recommendation. A skill that clears the bar in section 4 is
recommended for approval; one that does not is declined on its numbers. Nothing goes live in `.claude/skills/` during
this goal: the owner approves each skill from its packet, and a short follow-up puts the approved ones live. Every
task is tracked in the ledger, and a task is done only on recorded proof.

**Core:** ONE real case of `ci-red-triage` (a saved failed CI log from this repository) is run by a helper with the
skill and by another helper without it, both graded against written pass/fail statements, aggregated into one
benchmark, and shown on a generated results page.
**Proof (task s04, before any of stages B to E):** read back from the files: `benchmark.json` holds one `with_skill`
and one `without_skill` run with a pass rate each; the results page file exists and is over 10 KB; `git status
--short` shows nothing outside the paths this task names. If skill-creator's scripts cannot produce the benchmark or
the page here, HALT (section 5): the method this goal rests on does not run.

## Section 0: Run rules

1. **Idempotent start.** First read: this file, the plan, the ledger, `docs/process/standing-direction.md`, the newest
   `docs/process/session-handover-*.md`, `.claude/skills/improve/SKILL.md`, and the skill-creator skill in full
   (invoke `anthropic-skills:skill-creator`; its folder holds `references/schemas.md`, `agents/grader.md`,
   `agents/analyzer.md`). Then run `python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md`
   once it exists. A row whose done line already holds is kept, not redone.
2. **The ledger decides.** Update a row in the same turn its state changes. A row is `DONE` only with a proof (the
   command and its result line), an evidence file that exists in the repository, a `Built by` entry, and a `Verified
   by` entry from a different helper that did not build it. Raw proof output is saved in
   `docs/process/skill-evals/GC-SKILLS1-proofs/<id>.txt`, and the verifier's block in `<id>-verify.md` beside it. The
   goal is finished only when the checker prints `LEDGER COMPLETE` (section 6).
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
   scratchpad; only the files section 3 names are copied into the repository.
10. **One checked push per stage** (stages A, B per skill, C to E together). The pre-push command is in section 4.
11. **Long waits.** Before any run over 10 minutes, set a wake-up; never end a turn with only a background run and no
    wake-up. If no wake-up tool works, run the long command as a background task and rely on its completion notice.
    Never end a turn with neither a pending background task nor a wake-up.

## Section 1: Decisions (owner; fill in before the run)

| Id | Decision | Recommendation | Default if PENDING | Owner's answer |
|---|---|---|---|---|
| D1 | Go-live: the owner approves each skill from its packet after the run (rule I4, the improve skill and D-13 all say the owner approves each). Alternative: pre-approve the three now. | Approve each from its packet | Approve each from its packet | PENDING |
| D2 | Always-loaded text: which cuts of plan section 8 | Items 1 to 3 | None | PENDING |
| D3 | The session may merge its own pull request when checks are green | Yes | No | PENDING |
| D4 | Include the `lanes` split. The `lanes` pointer edit for `live-test-day` happens only after the owner approves `live-test-day`. | No | No | PENDING |
| D5 | Trigger test: 3 rounds, 2 runs per request | Yes | Yes | PENDING |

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
- Any change under `.claude/skills/` takes the full pre-push check; files under `docs/process/` take the short path.
- `gh` porcelain (`gh pr`, `gh run`, `gh issue`) is refused in cloud sessions; use `gh api`.
- Tooling facts (skill-creator folder, flags, the scratch-folder rule for the trigger test): plan section 2.3 and
  `docs/process/skills-research-2026-12-06/tooling-research.md`.

## Section 3: Tasks

Evidence files for a skill live in `docs/process/skill-evals/<skill>/iteration-<N>/` (copied from the scratch
workspace: `benchmark.json`, `benchmark.md`, every `eval_metadata.json`, `grading.json` and `timing.json`, and the
outputs when they are text under 50 KB). Proof files live in `docs/process/skill-evals/GC-SKILLS1-proofs/`. `<S>`
below is the skill's letter: c, l or d. The ids are c1 to c9, l1 to l9 and d1 to d9.

### Stage A: foundations

| # | Task | Done when |
|---|---|---|
| s01 | Start. Branch `claude/gc-skills1` from `origin/main` if this contract is on main, else from `origin/claude/gc-skills1-plan`; record which in the ledger. | `git show origin/main:.claude/rules/project/improve-proactively.md` contains `I4 Repeats` (or the plan branch is the base, recorded); `python scripts/process/workflow_scan.py --summary` prints one line. |
| s02 | Ledger checker `scripts/process/goal_ledger_check.py` (standard library only) with tests in `tests/hooks/` (marked `repo_scan` if they read the repository; no wall-clock assertions). Rules a to i below. | Failing tests written first, then green (both lines quoted); planted faults each give exit 1: a missing id, an extra id, a repeated id (rule a); a status word on a row where it is not allowed (rule c); a `DONE` row whose builder equals its verifier (rule d); a `DECLINED` row whose numbers meet the bar (rule e); an empty evidence file (rule d); a run on the real ledger prints `LEDGER OPEN` with the true counts. |
| s03 | `workflow_scan.py --check-skills`: the draft rules applied to `.claude/skills/*/SKILL.md`. It gains `--require-evals <name>` (the skill has at least 3 case folders under `evals/`, each with `prompt.md`, a `case.yaml` holding `schema_version`, `name` and `expected_outcome`, and at least 3 grader files) and a `--drafts` switch, so the same structure check runs on `docs/process/skill-drafts/<name>/` (used by step 1) and on `.claude/skills/<name>/` (used after the owner's yes). The six skills that exist today are reported, never failed. | Tests first, then green; a real run lists the six skills with their line counts; a planted draft with two cases prints a failure. |
| s04 | The core proof (see the top of this file), on a real failed log fetched with `gh api` and saved under the draft's `evals/<case>/files/`. | The three read-backs of the proof hold; the evidence files are in `docs/process/skill-evals/ci-red-triage/iteration-0/`. |
| s05 | Trigger test proven safe: from a scratch folder holding an empty `.claude/` folder and a copy of one draft, run `python -m scripts.run_eval` with one request, one run, one worker. | The result line is quoted; `git status --short` in the checkout is empty before and after; no file was left in the checkout's commands folder. |

**Ledger checker rules (task s02).** The checker is `scripts/process/goal_ledger_check.py`.

1. a. The ledger must hold exactly the expected ids, each once: s01 to s05, c1 to c9, l1 to l9, d1 to d9, s40, s50,
   s51, s60, s61 (37 rows; the final report is not a row). The id list is a constant in the checker. A missing, extra
   or repeated id is an error.
2. b. Columns: `| Id | Task | Status | Built by | Proof (command -> result line) | Evidence file | Verified by |`.
3. c. Status words allowed per row: `DONE` anywhere; `DECLINED` only on c6, l6, d6; `N/A` only on s40 and on c7, l7,
   d7; `BLOCKED-OWNER` only on s60; `PARKED` only on rows l1 to l9, d1 to d9, s40, s50, s51 and only with `#<issue
   number>`; `TODO` and `IN PROGRESS` anywhere, but they keep the ledger open. Rows s01 to s05, c1 to c9 (the first
   skill proves the method), s60 and s61 can never be parked.
4. d. `DONE` needs: a proof cell with a backticked command and a result after `->`; an evidence file that is tracked
   by git, non-empty and under `docs/process/skill-evals/`; the result line of the proof found verbatim in the file
   `docs/process/skill-evals/GC-SKILLS1-proofs/<id>.txt` (the raw output of the proof command, saved by the builder);
   `Built by` and `Verified by` both filled and different; and the file
   `docs/process/skill-evals/GC-SKILLS1-proofs/<id>-verify.md` present and non-empty.
5. e. For c6, l6, d6 the checker reads the final iteration's `benchmark.json` of that skill, recomputes the two pass
   rates, and fails the row if the status (`DONE` or `DECLINED`) disagrees with the bar of section 4.
6. f. `N/A` and `BLOCKED-OWNER` need a reason of 5 or more words in the proof cell; `N/A` on a step 7 row is accepted
   only when the same skill's step 6 is `DECLINED` or its SKILL.md carries `disable-model-invocation: true` (the
   checker reads the file).
7. g. A malformed row is an error, never skipped.
8. h. Output: the checker prints its own sha256 on every run. It prints `LEDGER COMPLETE: <counts> checker=<sha256>`
   and exits 0 only when there is no error and no `TODO` or `IN PROGRESS`; otherwise `LEDGER OPEN: <counts>` plus one
   line per fault and exit 1.
9. i. After s02 is verified, the verifier writes the checker's sha256 to
   `docs/process/skill-evals/GC-SKILLS1-proofs/checker.sha256`. Any later change to the checker needs a new verifier
   record with the reason. The final turn prints `sha256sum` of the checker beside that file.

### Stage B: one skill at a time, in this order: `ci-red-triage` (c), `live-test-day` (l), `defect-class-fix` (d)

| # | Task | Done when |
|---|---|---|
| `<S>1` | Test cases. At least 3 case folders under the draft's `evals/`, each from a real dated case in its `cases.md`, in the layout of skill-creator's `references/schemas.md`: `prompt.md` with its settings block, `case.yaml` with `schema_version`, `name`, `expected_outcome`, real input files under `files/`. Each pass/fail statement (at least 3 per case, each about the result itself, each checkable from the outputs) is its own file `graders/NN-few-words.md` with the block schemas.md prescribes: "The block on top is always the same": `type: llm`, `focus: trace`, `weight: 1`, then the statement as the body. Where a case has input files, schemas.md requires: "end the prompt with a line `Input files: orders.csv, notes.txt`; add this `place-files.sh` next to `prompt.md`" and "name it in `case.yaml`: `context: scaffold_script: place-files.sh`". The same statements go in the `assertions` list of each `eval_metadata.json`. For `ci-red-triage` only two real saved logs exist (runs 47152341651 and 46213797723): fetch a third real failed job log with `gh api`; if none can be fetched, build the third case from the real lines quoted in the friction log for 2026-11-29 and mark the case `reconstructed` in its `case.yaml` name and in the ledger. | `python scripts/process/workflow_scan.py --check-skills --require-evals <name> --drafts` (flag built in s03) prints PASS for the case structure: 3 or more case folders, each with `prompt.md`, a `case.yaml` holding the three fields, 3 or more grader files. |
| `<S>2` | Iteration 1 runs. For every case, a with-skill helper and a no-skill helper spawned in the same turn, on Sonnet; `eval_metadata.json` written per case; `timing.json` saved from each completion notice. | Each case folder holds `with_skill/outputs/` and `without_skill/outputs/`, both non-empty, and both timing files. |
| `<S>3` | Grade every run per `agents/grader.md` (fields `text`, `passed`, `evidence`), aggregate, run the analyst pass per the section "Analyzing Benchmark Results" of `agents/analyzer.md`, and generate the static results page. The page is COMMITTED as `docs/process/skill-evals/<name>/iteration-<N>/review.html`. Also try to publish it as a private Artifact; if publishing is refused or unavailable, record that in the ledger and continue. | `benchmark.json` lists every run; `review.html` exists and is over 10 KB; the analyst notes name any statement that passes both with and without the skill. |
| `<S>4` | Revise the skill from the results (explain why a step matters, cut what earned nothing, bundle a script for work every run repeated, replace non-discriminating statements), then re-run ALL cases with and without into `iteration-2/`. A third iteration is allowed once; then stop. | `iteration-2/benchmark.json` exists and `docs/process/skill-evals/<name>/CHANGES.md` lists each change to the skill with the benchmark line or output that caused it (at least one item). |
| `<S>5` | One with-skill pass of every case on Haiku. | Pass rate recorded in the ledger and in `benchmark.md` as a note. |
| `<S>6` | Verdict against the bar: final-iteration with-skill pass rate at least 0.80 AND at least 0.20 above the no-skill rate, both read from the final `benchmark.json` (all statements counted). Status `DONE` when the bar is met, `DECLINED` when it is not. | The ledger row carries both rates; the ledger checker recomputes both from the evidence `benchmark.json` and rejects a status that disagrees with the numbers. |
| `<S>7` | Trigger test. `N/A` (with the reason) when step 6 is `DECLINED` or the skill carries `disable-model-invocation: true`; otherwise: 20 requests, 10 that should trigger and 10 near-misses that should not, realistic and detailed; `python -m scripts.run_loop` from the scratch folder, `--max-iterations 3`, 2 runs per request (or D5's answer), the session's model id; apply `best_description`. | The before and after descriptions and the held-out score are in the ledger; the request set is saved beside the evidence files. |
| `<S>8` | Independent verification (always required, also for a declined skill) by a verifier that built nothing in this stage: re-derive both pass rates from the `grading.json` files with its own script; read two outputs against their statements; run each bundled script's `--self-test`; run `--check-drafts`; run skill-creator's `python -m scripts.quick_validate <skill folder>` and quote its line; for a manual-only skill show it loads when named, from the scratch folder. The verifier's block is saved as `docs/process/skill-evals/GC-SKILLS1-proofs/<id>-verify.md`. | The block gives the same rates (to 0.01), `self-test: PASS`, `PASS` for the draft and the validator line; any difference reopens the row it concerns. |
| `<S>9` | Owner packet (NOT go-live). Write `docs/process/skill-evals/<name>/OWNER-PACKET.md`: one-paragraph purpose; cases; with-skill rate, no-skill rate, difference; Haiku rate; trigger score before and after (or why not applicable); the validator line; the path of `review.html` and the Artifact link if any; steps still marked `(proposed)`; verdict and recommendation (approve / decline) in plain English. Nothing is moved into `.claude/skills/` by this goal. | The file exists with every heading filled. |

### Stage C: always-loaded text (only the cuts D2 names)

| # | Task | Done when |
|---|---|---|
| s40 | Runs only on the owner's D2 answer (it is outside D-13's text). Apply each cut ticked in D2 (plan section 8). Move text, never drop meaning. | A table file `docs/process/skill-evals/GC-SKILLS1-proofs/s40-moves.md` maps each removed sentence to the `file:line` of its new home, and a grep of a key phrase per row finds it there; `python tools/kit_selftest.py .` BUDGET line quoted before and after. D2 `none` makes this row `N/A`. |

### Stage D: non-skill fixes (file, do not build)

| # | Task | Done when |
|---|---|---|
| s50 | File the five top hook-or-script fixes (plan section 9) as `deferred` issues with their friction-log evidence, recorded as deferred items under run-discipline C4. Command form (read from `scripts/orchestrator/gh_issue.py`, whose usage line is `gh_issue.py <repo-key> <label> <title> <body-file> [--stage <stage>]`): `python scripts/orchestrator/gh_issue.py app deferred "<title>" <body-file> --stage all`. Repo key `app` is this repository (`kit` is the kit repository, which this session cannot reach); label `deferred`; `--stage` is app-only and also adds the `staged` label and appends the issue to `docs/process/coverage-stages.yaml`; stage `all` is the standing-rule value for a process issue with no stage of its own. Never while a prepush runs. | Five issue numbers in the ledger. |
| s51 | Write `docs/process/harvest-candidates-2026-12-07.md`: the kit-owned fixes the deep scan found, each with its evidence, for the owner to file in the kit repository; recorded as deferred items under run-discipline C4. | File exists with at least 3 items, each naming a source file. |

### Stage E: close

| # | Task | Done when |
|---|---|---|
| s60 | Pre-push check, push, draft pull request, online checks. If D3 is yes: mark ready and merge through `merge.py`. | `TOTAL PASS` quoted; every online check green or skipped on the head commit; merged, or `BLOCKED-OWNER` with the pull request number. |
| s61 | Handover `docs/process/session-handover-2026-12-07-gc-skills1.md` (DONE / PENDING / BLOCKED / PARKED / NEXT); friction-log rows for anything that met a threshold; statuses of processed rows updated; `docs/process/workflow-scan-reviewed.md` updated. | Files changed in the final commit; `workflow_scan.py --summary` quoted. |

## After the owner's yes (not part of this goal)

For each skill the owner approves from its packet:

1. Move its folder from `docs/process/skill-drafts/<name>/` to `.claude/skills/<name>/`.
2. For `live-test-day` only: replace the section "A live test day" of the `lanes` skill with one pointer line.
3. Run `python scripts/process/workflow_scan.py --check-skills --require-evals <name>`; it must print PASS.
4. Confirm the skill count is 15 or fewer.
5. Run the full pre-push check (section 4), then open a pull request.

This takes about 20 minutes plus one pre-push run.

## Section 4: Gates

- Pre-push: `env -u HTTPS_PROXY -u HTTP_PROXY -u https_proxy -u http_proxy -u ALL_PROXY -u all_proxy -u
  TEST_DATABASE_URL -u TEST_ADMIN_DATABASE_URL -u ALEMBIC_DATABASE_URL -u OFO_REQUIRE_DB_TESTS python
  scripts/orchestrator/prepush.py --jobs 2`, with `/usr/local/bin` first on PATH, in the background with a long
  timeout, output to a scratch log; it must end `TOTAL PASS`. Before it: the repo-scan tests on any new test file
  (`python -m pytest tests -m repo_scan -q`), the ruff ratchet, and `python tools/kit_settings.py . --check`.
- The bar for a skill: plan section 4. With-skill pass rate at least 0.80 and at least 0.20 above the no-skill rate,
  all statements counted. The numbers come from the final `benchmark.json`, never from memory.
- A `DONE` claim in chat carries its evidence table.

## Section 5: Failure budget and hard stops

- HALT (write the handover, print the checker's output, stop): the core proof s04 cannot be produced; a kit file
  would have to be edited; a product source file (`backend/`, `frontend/`) would have to change; any path to a real
  order or the production database; a secret would have to be written.
- c1 to c8 cannot be parked: if the first skill cannot complete steps 1 to 8, HALT, because the method is unproven.
- Caps: at most 200 helper runs and 300 trigger-test calls in total. At a cap, finish the skill in hand, set the
  remaining rows of the other skills `PARKED` with an issue where the checker allows it, and close through stage E.
- Two rounds per item, then park or decline. A declined skill does not leave the goal unmet: it is a result. All three
  skills declined is a valid result; say so in the first line of the report.
- A row left `PARKED` or `BLOCKED-OWNER` is named in the final report's first lines.

## Section 6: Done (results)

The goal is met when, in the final turn, these commands are run with no pipe and their raw output is in the
conversation:

1. `python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md && echo EXIT=0`, showing
   `LEDGER COMPLETE` and `EXIT=0`.
2. `sha256sum scripts/process/goal_ledger_check.py` and `cat docs/process/skill-evals/GC-SKILLS1-proofs/checker.sha256`:
   the two values are equal.
3. `git rev-parse HEAD` and `git ls-remote origin claude/gc-skills1`: the two shas match.

In words: every row is `DONE`, `DECLINED`, `PARKED`, `BLOCKED-OWNER` or `N/A` where its rule allows, each with what
the checker demands, and nothing is `TODO` or `IN PROGRESS`. The final report of section 7 has also been given.

## Section 7: Final report

The final report is not a ledger row. Its turn runs, with no pipe, exactly: `python scripts/process/goal_ledger_check.py
docs/process/GC-SKILLS1-ledger.md && echo EXIT=0`, then `sha256sum scripts/process/goal_ledger_check.py` and `cat
docs/process/skill-evals/GC-SKILLS1-proofs/checker.sha256`, then `git rev-parse HEAD` and `git ls-remote origin
claude/gc-skills1`; the two sha256 values must match and the two commit shas must match.

Bad news first. If all three skills were declined, say so in the first line. One table per skill: cases, with-skill
rate, no-skill rate, difference, Haiku rate, trigger score, verdict, results-page path or link, owner packet path.
Then: rows parked or waiting on the owner; what was filed; the always-loaded size before and after; helper runs and
trigger calls used against the caps; the evidence table; the checker's final line. Plain English.

## Section 8: Authorization trail

- 2026-12-06 (owner, chat): intent confirmed as three steps, points A, B and C; "create a detailed plan for me to
  review ... then goal prompt which will complete this plan"; a task is done only when implemented, tested and
  verified.
- Plan approval and D1 to D5: PENDING. Record the owner's words and time here before the first run.
- Task s40 runs only on the owner's D2 answer, because it is outside D-13's text.
- Tasks s50 and s51 record deferred items under run-discipline C4.

## Section 9: Start prompt (paste into a new cloud session started from a branch that holds this file)

```
/goal Complete docs/process/goal-contract-GC-SKILLS1-2026-12-07.md. Read that file, docs/process/skills-plan-2026-12-06.md and docs/process/GC-SKILLS1-ledger.md first and follow the contract's run rules (section 0) exactly: the main session only routes and verifies, helpers do the work, every task is tracked in the ledger, and a row is DONE only with a proof command and result line, an evidence file that exists, and a check by a helper that did not build it. The owner is away: never ask the owner and never wait for the owner; write questions to the owner-questions file named in the contract and continue. The goal is met only when, in the final turn, these commands have been run with no pipe and their raw output is in the conversation: the checker command `python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md && echo EXIT=0` showing LEDGER COMPLETE and EXIT=0; sha256sum of the checker equal to the value recorded in the proofs folder; git rev-parse HEAD equal to the sha from git ls-remote origin claude/gc-skills1; and the final report of section 7 has been given. Printing those words without running the commands does not meet it. Stop instead, with the handover written and the checker's output printed, if a hard stop of section 5 is reached or after 400 turns.
```

If `/goal` is not available in the session, paste the same text without the leading `/goal`: the run rules and the
checker are the same, and the session ends its work only on `LEDGER COMPLETE` or a hard stop.

# Goal contract GC-SKILLS1: three project skills built and proven with Anthropic's skill-creator (2026-12-07)

**Status:** DRAFT. Runs only after the owner approves `docs/process/skills-plan-2026-12-06.md` and answers decisions
D1 to D5 there; write his answers into §1 and §8 before the first run.
**Executor:** `/goal` in a fresh cloud session of this project (start prompt in §9). The run rules below hold with or
without `/goal`.
**Standing direction step:** clean-up D-13 (owner, 2026-12-06), beside any step. No product code is touched.
**Written against:** branch `claude/workflow-scan-standing-rule` at `0071a549` (pull request 892), 2026-12-06 23:3x
IST. Plan, research and ledger: `docs/process/skills-plan-2026-12-06.md`,
`docs/process/skills-research-2026-12-06/`, `docs/process/GC-SKILLS1-ledger.md`.

**Mission, in plain words:** take the three skill drafts in `docs/process/skill-drafts/` (`ci-red-triage`,
`live-test-day`, `defect-class-fix`) through Anthropic's skill-creator method: real test cases, runs with and without
the skill, graded results, a results page for the owner, a revision, a trigger test, an independent check. A skill
that clears the bar in §4 goes live in `.claude/skills/` (if D1 allows) or is handed to the owner ready; one that
does not is declined on its numbers. Every task is tracked in the ledger, and a task is done only on recorded proof.

**Core:** ONE real case of `ci-red-triage` (a saved failed CI log from this repository) is run by a helper with the
skill and by another helper without it, both graded against written pass/fail statements, aggregated into one
benchmark, and shown on a generated results page.
**Proof (task s04, before any of stages B to E):** read back from the files: `benchmark.json` holds one `with_skill`
and one `without_skill` run with a pass rate each; the results page file exists and is over 10 KB; `git status
--short` shows nothing outside the paths this task names. If skill-creator's scripts cannot produce the benchmark or
the page here, HALT (§5): the method this goal rests on does not run.

## §0 Run rules

1. **Idempotent start.** First read: this file, the plan, the ledger, `docs/process/standing-direction.md`, the newest
   `docs/process/session-handover-*.md`, `.claude/skills/improve/SKILL.md`, and the skill-creator skill in full
   (invoke `anthropic-skills:skill-creator`; its folder holds `references/schemas.md`, `agents/grader.md`,
   `agents/analyzer.md`). Then run `python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md`
   once it exists. A row whose done line already holds is kept, not redone.
2. **The ledger decides.** Update a row in the same turn its state changes. A row is `DONE` only with a proof (the
   command and its result line), an evidence file that exists in the repository, and a `Verified by` entry from a
   helper that did not build it. The goal is finished only when the checker prints `LEDGER COMPLETE` (§6).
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
6. **Owner away.** The run is unattended. Never ask; never wait. A question goes to
   `docs/process/owner-questions-2026-12-07-gc-skills1.md` with a recommendation, and the work that does not depend on
   it continues. No question tool call between 22:00 and 08:00 IST (a hook refuses it).
7. **Two rounds per item, then park or decline** (run-discipline B1). A parked row names its `parked` issue.
8. **Never edit kit files** (`.claude/rules/kit/`, `.claude/kit/`, `.claude/hooks/`, `.claude/agents/`, `tools/`,
   `.claude/skills/deliver/`, `.claude/skills/intake/`). A kit fault is listed in task s51.
9. **Scratch work stays out of the checkout.** Skill workspaces and the trigger test run under the session's
   scratchpad; only the files §3 names are copied into the repository.
10. **One checked push per stage** (stages A, B per skill, C to E together). The pre-push command is in §4.
11. **Long waits.** Before any run over 10 minutes, set a wake-up; never end a turn with only a background run and no
    wake-up.

## §1 Decisions (owner; fill in before the run)

| Id | Decision | Recommendation | Owner's answer |
|---|---|---|---|
| D1 | A skill that clears the bar goes live without a second approval | Yes, for the three named skills | PENDING |
| D2 | Always-loaded text: which cuts of plan section 8 | Items 1 to 3 | PENDING |
| D3 | The session may merge its own pull request when checks are green | Yes | PENDING |
| D4 | Include the `lanes` split | No | PENDING |
| D5 | Trigger test: 3 rounds, 2 runs per request | Yes | PENDING |

A `PENDING` answer is read as "no" for D1, D3 and D4, "none" for D2 and "yes" for D5.

## §2 Read first: gates that will stop a careless session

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

## §3 Tasks

Evidence files for a skill live in `docs/process/skill-evals/<skill>/iteration-<N>/` (copied from the scratch
workspace: `benchmark.json`, `benchmark.md`, every `eval_metadata.json`, `grading.json` and `timing.json`, and the
outputs when they are text under 50 KB). `<S>` below is the skill's letter: c, l or d.

### Stage A: foundations

| # | Task | Done when |
|---|---|---|
| s01 | Start. Branch `claude/gc-skills1` from `origin/main`. | `git show origin/main:.claude/rules/project/improve-proactively.md` contains `I4 Repeats`; `python scripts/process/workflow_scan.py --summary` prints one line. If I4 is not on main, branch from `origin/claude/gc-skills1-plan` and record that in the ledger. |
| s02 | Ledger checker `scripts/process/goal_ledger_check.py` (standard library only) with tests in `tests/hooks/` (marked `repo_scan` if they read the repository; no wall-clock assertions). Rules: every row has one of the seven status words; `DONE` needs a proof cell holding a backticked command and a result after `->`, an evidence path that exists, and a `Verified by` cell; `DECLINED` needs both pass rates as numbers; `PARKED` needs `#<issue>`; `N/A` and `BLOCKED-OWNER` need a reason of 5 words or more; a malformed row is an error, never skipped. Prints `LEDGER COMPLETE: <counts>` and exits 0 only when no row is `TODO` or `IN PROGRESS` and no row has an error; otherwise `LEDGER OPEN: <counts>` plus one line per fault, exit 1. | Failing tests written first, then green (both lines quoted); three planted faults (a `DONE` row with no evidence file, a `DONE` row with no verifier, an unknown status word) each give exit 1; a run on the real ledger prints `LEDGER OPEN` with the true counts. |
| s03 | `workflow_scan.py --check-skills`: the draft rules applied to `.claude/skills/*/SKILL.md`, plus "at least 3 folders under `evals/`" for a skill named with `--require-evals <name>`. The six skills that exist today are reported, never failed. | Tests first, then green; a real run lists the six skills with their line counts. |
| s04 | The core proof (see the top of this file), on a real failed log fetched with `gh api` and saved under the draft's `evals/<case>/files/`. | The three read-backs of the proof hold; the evidence files are in `docs/process/skill-evals/ci-red-triage/iteration-0/`. |
| s05 | Trigger test proven safe: from a scratch folder holding an empty `.claude/` folder and a copy of one draft, run `python -m scripts.run_eval` with one request, one run, one worker. | The result line is quoted; `git status --short` in the checkout is empty before and after; no file was left in the checkout's commands folder. |

### Stage B: one skill at a time, in this order: `ci-red-triage` (c), `live-test-day` (l), `defect-class-fix` (d)

| # | Task | Done when |
|---|---|---|
| `<S>1` | Test cases. At least 3 case folders under the draft's `evals/`, each from a real dated case in its `cases.md`, in the layout of skill-creator's `references/schemas.md` (`prompt.md` with its settings block, `case.yaml` with `schema_version`, `name`, `expected_outcome`, real input files under `files/`). At least 3 pass/fail statements per case, each about the result itself, each checkable from the outputs. | Every folder has the three parts; a verifier reads each statement and confirms it can be judged from an output file without opinion. |
| `<S>2` | Iteration 1 runs. For every case, a with-skill helper and a no-skill helper spawned in the same turn, on Sonnet; `eval_metadata.json` written per case; `timing.json` saved from each completion notice. | Each case folder holds `with_skill/outputs/` and `without_skill/outputs/`, both non-empty, and both timing files. |
| `<S>3` | Grade every run per `agents/grader.md` (fields `text`, `passed`, `evidence`), aggregate, add analyst notes, generate the static results page, publish the page as a private Artifact. | `benchmark.json` lists every run; the page link is in the ledger; the analyst notes name any statement that passes both with and without the skill. |
| `<S>4` | Revise the skill from the results (explain why a step matters, cut what earned nothing, bundle a script for work every run repeated, replace non-discriminating statements), then re-run ALL cases with and without into `iteration-2/`. A third iteration is allowed once; then stop. | `iteration-2/benchmark.json` exists; the commit shows what changed in the skill and why. |
| `<S>5` | One with-skill pass of every case on Haiku. | Pass rate recorded in the ledger and in `benchmark.md` as a note. |
| `<S>6` | Verdict against the bar: final with-skill pass rate at least 0.80 AND at least 0.20 above the no-skill rate, counting only discriminating statements. | Ledger row says `PASS` with both rates, or the stage's remaining rows are set `DECLINED` or `N/A` with both rates. |
| `<S>7` | Trigger test (skip with `N/A` for a skill carrying `disable-model-invocation: true`; for it, show instead that the skill loads when named). 20 requests, 10 that should trigger and 10 near-misses that should not, realistic and detailed; `python -m scripts.run_loop` from the scratch folder, `--max-iterations 3`, 2 runs per request (or D5's answer), the session's model id; apply `best_description`. | The before and after descriptions and the held-out score are in the ledger; the request set is saved beside the evidence files. |
| `<S>8` | Independent verification by a verifier that built nothing in this stage: re-derive both pass rates from the `grading.json` files with its own script; read two outputs against their statements; run each bundled script's `--self-test`; run `--check-drafts`. | The verifier's block gives the same rates (to 0.01), `self-test: PASS`, and `PASS` for the draft; any difference reopens the row it concerns. |
| `<S>9` | Go live or hand over. If D1 is yes and `<S>6` is `PASS`: move the folder to `.claude/skills/<name>/` (for `live-test-day`, replace the section "A live test day" of the `lanes` skill with one pointer line), run `--check-skills --require-evals <name>`, confirm the skill count is 15 or fewer. Otherwise: status `BLOCKED-OWNER` with the results-page link and the two rates. | `--check-skills` prints `PASS`; or the hand-over row is complete. |

### Stage C: always-loaded text (only the cuts D2 names)

| # | Task | Done when |
|---|---|---|
| s40 | Apply each cut ticked in D2 (plan section 8). Move text, never drop meaning. | For every removed sentence, a verifier quotes the line where its meaning now lives; `python tools/kit_selftest.py .` BUDGET line quoted before and after. D2 `none` makes this row `N/A`. |

### Stage D: non-skill fixes (file, do not build)

| # | Task | Done when |
|---|---|---|
| s50 | File the five top hook-or-script fixes (plan section 9) as `deferred` issues with their friction-log evidence, through `gh_issue.py`. | Five issue numbers in the ledger. |
| s51 | Write `docs/process/harvest-candidates-2026-12-07.md`: the kit-owned fixes the deep scan found, each with its evidence, for the owner to file in the kit repository. | File exists; each item names its source files. |

### Stage E: close

| # | Task | Done when |
|---|---|---|
| s60 | Pre-push check, push, draft pull request, online checks. If D3 is yes: mark ready and merge through `merge.py`. | `TOTAL PASS` quoted; every online check green or skipped on the head commit; merged, or `BLOCKED-OWNER` with the pull request number. |
| s61 | Handover `docs/process/session-handover-2026-12-07-gc-skills1.md` (DONE / PENDING / BLOCKED / PARKED / NEXT); friction-log rows for anything that met a threshold; statuses of processed rows updated; `docs/process/workflow-scan-reviewed.md` updated. | Files changed in the final commit; `workflow_scan.py --summary` quoted. |
| s62 | Final report (§7). | The checker's `LEDGER COMPLETE` line is printed in the conversation in the same turn. |

## §4 Gates

- Pre-push: `env -u HTTPS_PROXY -u HTTP_PROXY -u https_proxy -u http_proxy -u ALL_PROXY -u all_proxy -u
  TEST_DATABASE_URL -u TEST_ADMIN_DATABASE_URL -u ALEMBIC_DATABASE_URL -u OFO_REQUIRE_DB_TESTS python
  scripts/orchestrator/prepush.py --jobs 2`, with `/usr/local/bin` first on PATH, in the background with a long
  timeout, output to a scratch log; it must end `TOTAL PASS`. Before it: the repo-scan tests on any new test file
  (`python -m pytest tests -m repo_scan -q`), the ruff ratchet, and `python tools/kit_settings.py . --check`.
- The bar for a skill: plan section 4. The numbers come from `benchmark.json`, never from memory.
- A `DONE` claim in chat carries its evidence table.

## §5 Failure budget and hard stops

- HALT (write the handover, print the checker's output, stop): the core proof s04 cannot be produced; a kit file
  would have to be edited; a product source file (`backend/`, `frontend/`) would have to change; any path to a real
  order or the production database; a secret would have to be written.
- Caps: at most 200 helper runs and 300 trigger-test calls in total. At a cap, finish the skill in hand, set the
  remaining rows `PARKED` with an issue, and close through stage E.
- Two rounds per item, then park or decline. A declined skill does not leave the goal unmet: it is a result.
- A row left `PARKED` or `BLOCKED-OWNER` is named in the final report's first lines.

## §6 Done (results)

The goal is met when `python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md` prints
`LEDGER COMPLETE` and exits 0, with the head commit pushed. In words: every row is `DONE`, `DECLINED`, `PARKED`,
`BLOCKED-OWNER` or `N/A`, each with what the checker demands, and nothing is `TODO` or `IN PROGRESS`.

## §7 Final report

Bad news first. One table per skill: cases, with-skill rate, no-skill rate, difference, Haiku rate, trigger score,
verdict, results-page link, live or not. Then: rows parked or waiting on the owner; what was filed; the always-loaded
size before and after; helper runs and trigger calls used against the caps; the evidence table; the checker's final
line. Plain English.

## §8 Authorization trail

- 2026-12-06 (owner, chat): intent confirmed as three steps, points A, B and C; "create a detailed plan for me to
  review ... then goal prompt which will complete this plan"; a task is done only when implemented, tested and
  verified.
- Plan approval and D1 to D5: PENDING. Record the owner's words and time here before the first run.

## §9 Start prompt (paste into a new cloud session started from the branch that holds this file)

```
/goal Complete docs/process/goal-contract-GC-SKILLS1-2026-12-07.md. Read that file, docs/process/skills-plan-2026-12-06.md and docs/process/GC-SKILLS1-ledger.md first and follow the contract's run rules (section 0) exactly: the main session only routes and verifies, helpers do the work, every task is tracked in the ledger, and a row is DONE only with a proof command and result line, an evidence file that exists, and a check by a helper that did not build it. The owner is away: never ask and never wait; write questions to the owner-questions file named in the contract and continue. The goal is met only when the command `python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md` has been run in this conversation in the final turn and its output shows the line `LEDGER COMPLETE` with exit code 0, the head commit is pushed, and the final report of section 7 has been given. It is not met by any statement that the work is done. Stop instead, with the handover written and the checker's output printed, if a hard stop of section 5 is reached or after 400 turns.
```

If `/goal` is not available in the session, paste the same text without the leading `/goal`: the run rules and the
checker are the same, and the session ends its work only on `LEDGER COMPLETE` or a hard stop.

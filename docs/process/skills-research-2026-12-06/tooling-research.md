# Tooling research (D-13): facts for GC-SKILLS1, checked 6 Dec 2026

The plan (section 2.3) and the contract (section 2) state the first block. The second block adds detail.

## Facts the plan and contract state

1. Skill-creator's scripts run in this cloud environment. A benchmark and a standalone results page were produced on a
   test workspace.
2. The trigger test writes a temporary file into the nearest project folder and starts a child session that loads that
   project's hooks. It must run from a scratch copy, never from the checkout.
3. A change under `.claude/skills/` takes the full pre-push check (about 11 to 14 minutes). Files under
   `docs/process/` take the short path.
4. Only the three builder helper types can write files. The verifier is read-only.
5. `claude plugin eval` was not confirmed here. The plan uses skill-creator's own method.
6. `/goal` exists; its judge reads only the conversation. Whether it works in a cloud session is not documented.

## Skill-creator folder

- `SKILL.md`; `agents/` (grader, analyzer, comparator); `eval-viewer/generate_review.py` with `--static <path>`;
  `references/schemas.md`; `scripts/` (aggregate_benchmark, run_eval, run_loop, improve_description, package_skill,
  quick_validate, generate_report, utils).
- The scripts need only the Python standard library and PyYAML.
- `run_eval` flags: `--eval-set --skill-path --description --num-workers --timeout --runs-per-query
  --trigger-threshold --model --verbose`.
- `run_loop` adds a required `--model`, plus `--max-iterations`, `--holdout`, `--report`, `--results-dir`.
- `run_eval` writes a temporary command file into the nearest ancestor folder that holds a `.claude` folder, and
  starts `claude -p` there. So it must be run from a scratch folder.
- A one-request smoke test from a scratch folder returned `Results: 1/1 passed` on 6 Dec.
- `quick_validate` rejects the `when_to_use` field. The live `owner-decision` skill uses it, and Claude Code's own
  documentation allows it.
- `package_skill` leaves out `evals/`.
- Claude Code CLI version: 2.1.337.

## Goal contracts and brief tools (earlier scan)

- Newest contracts: GC-ICLIVE-A to E with a common file (2026-11-24), GC-IC17NOV (11-17), GC-TRACK1 (11-12). No
  goal-contract checker or generator exists.
- GC-TRACK1 layout: header, run rules, decisions, read first, tasks (`# | Task | Done when`), gates, failure budget
  and hard stops, done, final report, authorization trail. GC-SKILLS1 follows it.
- `.claude/skills/lanes/check_brief.py` checks a lane brief; `scripts/orchestrator/make_brief.py` renders one.

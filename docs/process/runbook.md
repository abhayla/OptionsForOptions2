# Runbook: build, test, brief, merge

Moved out of `CLAUDE.md` by ADR-189 (kit 1.14.0, 8 KB always-loaded cap). Process decisions live in the ADRs; this page
says how to run them. Kit commands and kit-owned files: `.claude/kit/GUIDE.md`.

## How the repo fits together
- Traceability chain, checked by `tools/` and CI: `spec/decisions/ADR-###.md` -> `spec/requirements/REQ-###.md`
  (acceptance criteria) -> `work/W-###.md` (`tests_required` covers the ACs) -> code + tests ->
  `evidence/<W-id>/<AC-id>.md` (written by the orchestrator from the checker's reply, never by the builder) ->
  `releases/R-###.md` (rollback written before any deploy). Every artifact is Markdown + YAML frontmatter validated by
  `factory_lint.py`; `trace_check.py` refuses a broken chain or evidence whose `verified_by` is the builder.
- Two code layers. `backend/ofo/` is the domain (engine, scenario, strategy, orders, execution, reconciliation, ...):
  standard library only, tested in `tests/` against fakes. `backend/ofo_app/` is the FastAPI app (routes, PostgreSQL
  stores, Alembic migrations in `backend/ofo_app/alembic/`, Kite clients), tested in `tests_app/` with `pytest-app.ini`.
  `frontend/` is Vue 3 + Vite + Pinia + Tailwind: Vitest unit tests, Playwright e2e against `vite preview` proxying
  `/api` to the real API. The app job is `.github/workflows/app-tests.yml` (project-owned).
- Database tests run as the limited `ofo_app` role (ADR-048); migrations as the owner role. Money stays `Decimal`,
  `NUMERIC` in the DB and a string in API output (`.claude/rules/project/decimal-money-boundaries.md`).
- Real Kite data reaches tests only as recorded fixtures (`tests/fixtures/kite_ws/`, `tests/fixtures/kite_history/`);
  `APP_ENV=test` + `OUTCOME_REPLAY=1` serves recorded frames to the outcome route for e2e.
- Repo-wide guard tests sit at the top of `tests/`; `views/` is generated output, never hand-edited.
- `knowledge/findings/*.json`: one file per failure class; index by `build_findings_index.py`; each `spec_ref` must
  resolve (`check_spec_refs.py`).
- The Claude settings file is GENERATED: edit `.claude/project/hooks.json` or `.claude/project/optouts.json`, then run
  `python tools/kit_settings.py .`. Project rules go in `.claude/rules/project/`, with `paths:` frontmatter.
- The production seatbelt lives in the project's hidden Factory folder and is owner-edited only; a hook blocks any tool
  call naming its paths, so describe it, don't path it.

## Delivery (kit `deliver` skill, ADR-189)
- Tier by the changed files. Tier A = ADR-106's safety set (order building/sending/state, reconciliation, money maths,
  live-data liveness, migrations, auth/tokens/secrets, hooks, and any module the Execute/return routes import; the
  machine list is `SAFETY_SET` in `scripts/orchestrator/safety_set.py`): builder + one Opus checker. Tier B (other
  code): builder + one Sonnet checker. Tier C (docs, records, test-only): CI only. A change takes its riskiest file's tier.
- At most 2 rounds; round 2 re-checks only round 1's findings and the fix's files (15 min / 20 calls). After round 2:
  a CRITICAL or MAJOR on Tier A parks the item unmerged; anything else ships with the findings listed (deferred
  issues). Red CI or a failed core proof is never deferred. No automatic independent review.
- Draft PR first (ADR-191 (2)): a diff that touches a migration, an API reply model or a strategy-socket message is
  pushed as a draft PR; the checker starts only after that head's App tests run is green. Everything else keeps
  ADR-189 (CI after review).
- Mutation tests: Tier A guards only, at most 5 mutants, run by the builder on a scratch copy
  (`scripts/orchestrator/mutation_gate.py`); not a gate.
- After each item (deliver step 10): record minutes, rounds and the cause of each extra round in
  `docs/process/row-review.md`, and apply the fix that removes the cause the same turn.
- Token and time measuring: `python tools/measure_tokens.py --since <YYYY-MM-DD>`.
- No requirement or code before the ADRs it rests on exist. Nothing pending is closed until it is implemented and
  checked. New owner questions are numbered Q204+ in `spec/open-questions.md`; never decide one silently.
- Before any new round on a parked branch, merge main into it and run the guard tests. Checker briefs are narrow and
  say "check against the REQ/ADR text, not this brief; hands-on attacks first". Commit an issue's tracker row the turn
  it is filed. Run independent work in parallel; never wait idle on CI.

## Lanes (parallel cloud sessions)
Full rules: the project skill `.claude/skills/lanes/SKILL.md`. Models: the task picks the model, never the session's
default; Haiku for mechanical work, Sonnet for building, test runs and browser walk-throughs, Opus only for a Tier A
review or a live-database write with "Why Opus" stated, and a lane's results file lists which model did each task.
Context: a finished lane gets a next task in the same session only when it is a related follow-up in the same code;
an unrelated task goes to a fresh lane with a self-contained brief, and the finished lane reports SAFE TO CLOSE.

### Coordinating many lanes (28 Nov)
Rules and cases: `.claude/skills/lanes/SKILL.md`, section "Coordinator: finish line, batches and waves".
Wind-down mode (no new lanes, no new tasks, found findings are not assigned): lesson 21 in the lanes skill.
The coordinator runs the work and does not decide for the owner (what the product does, rule clashes, real orders, main, outside the repo): lesson 22.
Numbers: a full check is a median 23.6 minutes at `--jobs 2`; about 30 percent fail once; 5 items per push cost 6.7
check-minutes per item against 16.9 at 2 items. So: targeted tests and a local commit per item, two pushes per lane
(money-path items first), and the build lane merges in waves with one combined check per wave, not one per branch.
Every report leads with burn-down (open, proven since last report, net).
CI on the build (owner, 28 Nov about 20:00 IST; lesson 13 in the lanes skill): (1) one draft pull request for the build
branch into main (this weekend pull 881), for CI only, never merged, never marked ready before the release decision;
no pull request per lane. (2) CI runs on it after every merge wave; lanes do not wait; a red result goes to the lane that
owns the failing file (a money-path item if it touches one); push once per wave, because a newer push cancels the older
run. (3) A freeze needs a green CI run on the frozen commit, as well as the local check and the review, before a build
goes to a test round. On a draft, `ci.yml` lint-and-test is skipped; domain-tests, coverage and the app-tests jobs (api,
frontend, Execute-screen click-through, chosen by changed paths) run.

## Briefs and dispatch
- Briefs use `docs/process/builder-brief.md` for the constant parts. Every builder/checker brief goes through
  `python scripts/orchestrator/dispatch.py <row> <measure.json> --kind build|fix|verify-r2 --out <brief>
  --worktree <wt> (--in-flight <wt>=<ref> | --no-in-flight)`: it renders with `make_brief.py`, then runs
  `check_brief.py` (spec quotes verbatim, finding brief-rule-from-memory) and `copy_from_check.py` (every
  legacy-reuse map row for the brief's requirements, ADR-047) and `overlap_gate.py`, and refuses a third fix round.
  A hand-written brief runs the two checks itself:
  `python scripts/orchestrator/check_brief.py <brief> && python scripts/orchestrator/copy_from_check.py . <brief>`.
- Every brief carries `Copy from:` (legacy-reuse map rows, ADR-047), `Sensibull:` (screen numbers, ADR-173),
  `Budget:`, `Report: evidence-table`, and: "no new duplicated literal; reuse the existing helper; ruff/mypy baselines
  must not rise; targeted tests only; no regenerated files in the PR".
- Builder worktrees live under the `.claude` folder; reach them through the helpers: `agit.py <agent-id> <git args>`,
  `atool.py <agent-id>`, `agentwt.py <agent-id> status|release`, `aregen.py <agent-id>` (regenerate the findings index
  in a worktree and continue a paused rebase), `regen.py [dir]` (findings index, spec digest, build order),
  `dev_run.py <cwd> <command>` (DATABASE_URL = ofo_dev only, ADR-078).
- Evidence: `python scripts/orchestrator/ev_agent.py <agent-id | worktree> <reply.json>` (refuses while a checker is in
  flight, then runs the kit's `tools/record_evidence.py --root <worktree>`).
- Issues: `python scripts/orchestrator/gh_issue.py kit|app ... --stage <stage>` (a bare `gh issue create` breaks the
  coverage check).

## Before a push
Commands (moved from CLAUDE.md): pre-push `python tools/ci_local.py`; one domain test `python -m pytest tests/<file>.py -k <name>`; one DB test file only, because the host also serves prod: `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/<file>.py` (see "App layer and database").
After any merge of two branches, first run `python scripts/orchestrator/merge_preflight.py` (about 1-10 min): that
frontend/dist is a build of this tree, mypy call/import mismatches in every changed file (a clean textual merge can still break
calls), collect-only of both suites, and the repo-wide scans no per-item build runs. prepush runs it first and stops on
a red one, so it never spends ~35 min on a merge the preflight would reject.
One command, the whole list on a committed, clean tree: `python scripts/orchestrator/prepush.py` (`--full` after a
large merge). Order: the seconds-long checks first (ruff ratchet, coverage check, alembic guard; finding
cheap-check-after-expensive-one), then, when the change touches `frontend/`, `npm run lint` and `npm run build` (the
build before everything that reads `frontend/dist`: the preflight and the domain tests' bundle scan), then the
preflight, ci_local, the domain tests, the app tests and vitest (the changed files' tests; all with `--full`) in
`frontend/` (needs `frontend/node_modules`: a missing one is a FAIL). Every step runs even when an earlier one is red,
except that a red preflight stops the run. `--jobs N` (or `PREPUSH_JOBS`; the option wins; default the CPU count; below 1
or not a number is a usage error, exit 2) runs the preflight, ci_checks, domain tests, app tests and vitest side by side
after the serial cheap checks and the frontend lint and build; `--jobs 1` is the plain serial reference. A red preflight
then stops the steps not yet started and kills the running ones with their whole process tree. Every child gets its own
temp root (`<tempdir>/ofo-prepush-tmp/<repo hash>/<step>`) in both modes. In a cloud container, unset the proxy
variables for the gate: `env -u HTTPS_PROXY -u HTTP_PROXY -u https_proxy -u http_proxy -u ALL_PROXY -u all_proxy python
scripts/orchestrator/prepush.py`; the owner's PC sets none (the gate prints a NOTICE naming any it finds). Docs-only lane (not with `--full`): when every path changed between the merge base and the start sha is a records file
(`tools/change_scope.py` `path_is_docs`; added, modified or deleted; no rename, mode change or symlink; a change to
`change_scope.py` itself or any doubt = full lane), the report and the marker say `docs-only (<n> files)`. The lane
skips nothing: on a docs-only change today's selectors already run no code-only stage (domain tests narrow to the
records tests, the code app selection is empty, no frontend step), so it removes nothing and only adds the `tests_app`
files that read a docs-folder path.

**Documentation-only path, ON by default (owner approved 28 Nov 2026, 09:55 IST: "turn on the faster path for
documentation-only pushes"; this and nothing more).** No flag: `python scripts/orchestrator/prepush.py` takes it by itself
when EVERY file changed since this branch's last passing FULL-run marker (not since `main`) is a markdown file inside a
records folder (`docs/`, `spec/` incl. decision rows, `views/`, `knowledge/`, `work/`, `evidence/`, `releases/`, `plans/`,
`owner-questions/`; added, modified or deleted; plain files; `strict_docs_path` in `prepush.py`, narrower than
`tools/change_scope.py`). The report says `docs-since-pass (<n> files since <sha>)` and the marker names its `anchor`.
It runs: ruff ratchet, coverage, alembic guard, ci_checks, the preflight WITHOUT its two Python-only layers (mypy
interface, collect; every scan, the spec checks and the build check stay), the domain tests the kit selects against the
anchor plus every `tests/` file that reads a docs path, the `tests_app` files that read a docs path, and the frontend steps
as the full lane plans them. It skips: the other domain and app tests and those two preflight layers (measured 490 s
against 1052 to 1138 s for a full push). It NEVER applies to: any other file (code, tests*/, scripts/, tools/, `.claude/`,
`.github/`, alembic, frontend, backend, a root file such as `CLAUDE.md`, any `.json`/`.yaml`/`.csv`/`.html`/image file even
under `docs/` or `spec/`), `--full`, a dirty tree, a change to `change_scope.py`, a branch with no earlier full-run marker
(a fresh container) or a code commit in between that never passed (a failed run leaves no marker, and its code is in the
diff): all of these take the full run. Switch it off with `--no-since-pass` or `PREPUSH_SINCE_PASS=0`. "Changed since the
last pass" for CODE stays OFF (not built, not approved before Monday 30 Nov). Residual risk: a test that reads a records file
by a route the reader scan cannot see (environment-variable path, computed glob, repo-wide `rglob`) is not selected on this
path, so a documentation edit that breaks it shows only in CI. The repo_scan tests and every generated-view check still run.
Ctrl-C kills every running child's process tree and writes no marker. It writes the marker that `git push` and
`land.py` require for that exact HEAD only when every step passed, the tree was clean from start to end, HEAD did not
move and no untracked file sits under backend/, tests*/, scripts/ or frontend/src/, and every planned step has a
passing result (an amend needs a new run; the marker records `mode`: jobs and lane). A push
whose folder the gate cannot find is refused. Bypass, with a reason:
`PREPUSH_GATE_ALLOW=<reason> git push ...` or `land.py --skip-prepush <reason>`.
Underneath, `python tools/ci_local.py` (`--full` after a large
merge) mirrors the kit's `ci.yml` only; `app-tests.yml` (tests_app, frontend lint/unit/e2e, ruff ratchet) runs in
CI. Add, when relevant: `python scripts/ruff_ratchet.py`; `python scripts/orchestrator/pr_close_check.py --pr N`;
`python scripts/orchestrator/coverage.py . --check`; a migration or DB store runs its own test file (below); a
regenerated file its `--check`. Red CI: read `gh run view <id> --log-failed`, fix, push again.

**One gated run per push (owner, 2026-11-26).** The gate itself now runs the seconds-long checks first and the long stages
side by side, so a red ruff, coverage, alembic or spec check shows in seconds and the separate fast pre-check is no longer the rule
once a lane has adopted `chore/gate-speed-1126` (results: `docs/process/gate-speed-2026-11-26.md`). Run prepush in the
background with a 2-hour limit and build the next item in another worktree meanwhile; batch related fixes into one gated
push; a guard that needs a person's edit (reply_inventory notes, ROUTE_ORDER_EDGES, an allow-list) goes to the owner the
moment it is known, not after the gate. Counter: prepush runs per push (target 1). To run the repo scans by hand use `python -m pytest tests -m repo_scan -q` (a bare `pytest` cannot import `tests`).

**Before every pre-push check (28 Nov; steps in `.claude/skills/lanes/SKILL.md`).** (1) Once per container `git fetch --unshallow origin; git fetch origin main`: a cloud clone is shallow with no origin/main, so the ci_checks and app_tests stages fail in under a second, after the other stages ran 10 to 25 minutes. (2) Cheap rules first (ruff on changed files, `python scripts/ruff_ratchet.py`, `python -m pytest tests -m repo_scan -q`, the select_app_tests and broker-name guards, the route tests when a route changed). (3) Background run with timeout 7200000 and `--jobs 2`; on a failure read only the failing stage's log.
A manual full `tests_app` run on one shared database needs `GITHUB_ACTIONS=true` and `OFO_TEST_DB_PER_FILE=1` (Lane TE: without the per-file clone, failures start at the 11th test, then a leaked advisory lock stalls the run; Lane Z2: `OFO_TEST_DB_PER_FILE=1` or `GITHUB_ACTIONS=true`, a fresh template database, one run at a time). The written `db_run.py` test command tests an old test copy of the database at revision 0030 (PC, 28 Nov), so it cannot test a new migration such as 0059; the PC re-ran on a fresh test database.

## Test rounds: cloud first, PC only for what needs the PC
Rule: `.claude/rules/project/cloud-first-testing.md` (owner, 28 Nov). Class every check CLOUD or PC ONLY; walk the plan in a cloud browser first. The full push check never runs on the PC: see "Before a push".
Only the PC found these four on 28 Nov: (1) reads took 24 seconds over the real link to his database; (2) the seed command refused his real snapshot; (3) the frontend server was not restarted after a checkout; (4) the memory stop (1.7 GB free of 15.7).
Set-up lessons from the PC:
- After a checkout restart the frontend server and open one new route through it.
- Test migrations on a fresh test database.
- Select by strategy id; the alert tables are `paper_alerts` and `strategy_alert_style`.
- Until the seed fix is on the PC, use the seed command's mapping for a real snapshot.
- Memory: one browser window, one helper, stop below 3 GB free.

## Merge
- Only `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-char sha>` (or `land.py <worktree> --title T
  --body-file F --reviewed-sha <sha>`, which also pushes, opens the PR and updates a BEHIND branch). Never
  `gh pr checks --watch && gh pr merge`. The gate answers `RE-REVIEW NEEDED` when a later push touches the PR's files
  or a Tier A path.
- Before merging a branch: merge `main` into it, run the changed files' tests, then
  `python scripts/orchestrator/merge_audit.py`.
- PR body: the Spec-deviation block (`Class: none` is valid). Never put fix/close/resolve before `#N` except a whole
  `Fixes #N` line when ALL of the issue is done; for part of one write "addresses item 1 of #N" (`pr-close-check`).
- Batch: one docs PR per batch; dependent items as stacked PRs (Tier A ~1,000 product lines; a migration its own PR).

## Spec and records
- Before any new spec line: `python tools/spec_similar.py . "<text>"`.
- Kit commands (lint, trace, findings index, spec refs, selftest, drift, PR spec block): `.claude/kit/GUIDE.md`.

## App layer and database
- Test database `ofo_test` on the Windows VPS PostgreSQL at 127.0.0.1:5432 (SSH tunnel from another PC). That
  PostgreSQL also serves IPODhan production: targeted test files only, full suites in CI. Secrets from the project
  `.env` and `GLOBAL.env` (`OFO_GLOBAL_ENV` overrides `D:\Abhay\GLOBAL.env`); run DB commands through
  `scripts/orchestrator/db_run.py`, which never prints them:
  `python scripts/orchestrator/db_run.py . python -m alembic -c backend/ofo_app/alembic.ini upgrade head`
  `python scripts/orchestrator/db_run.py . python -m pytest -q -rs -p no:cacheprovider -c pytest-app.ini tests_app/<file>.py`
- `OFO_TEST_DB_PER_FILE=1` gives each `tests_app` file its own database clone (Lane Z2, `RESULTS-lane-z2.md` on `integration/weekend-r2-1128`; Lane TE: without it a manual full run fails from the 11th test, then a leaked advisory lock stalls it). Use it, or `GITHUB_ACTIONS=true`, for any manual run of more than one file on a shared database; with a fresh template database, one run at a time. Single-file runs through `db_run.py` do not need it.
- Which `tests_app` files a backend change can break: `python scripts/orchestrator/select_app_tests.py <worktree>`
  (exit 3 = diff not parsed; fails closed). It also selects a changed `tests_app` test file itself; every test that
  imports (names) a changed or deleted `tests_app` module, test files included, followed transitively; a changed or deleted
  conftest/`__init__` subtree; the tests naming a changed data file; all of them if nothing names a changed non-test file.
  Renames count as delete + add; a git-quoted path name exits 3. It does not follow computed imports. Tests marked `network` hit Zerodha's public instrument list.
- Background worker (REQ-115 AC-6, ADR-286): start it through the supervisor, which restarts it when it dies (1, 2, 4 .. 60 s
  backoff; gives up after 5 restarts in 10 minutes so the heartbeat watch says "stopped"; a clean exit 0 is not restarted):
  `python scripts/orchestrator/supervise_worker.py` (same as `-- python -m ofo_app.background`; run it with the env the worker needs). Stop the supervisor with `taskkill /PID <pid> /T /F`: without /T the worker it started keeps running (measured 12 Nov: the child outlived `taskkill /PID <supervisor> /F`).
- `python scripts/alembic_migration_guard.py` (no empty migrations); `python scripts/generate_openapi.py --out <file>`.
- Frontend, in `frontend/`: `npm run lint`, `npm run format:check`, `npm run test:run`, `npm run build`,
  `npx playwright test` (needs the API and preview servers `app-tests.yml` starts). Stop every server you start.

## Live Kite
Before any live Kite action (API orders need a static IP, ADR-100) plan entry AND exit through the product path, and
validate a probe on a known-good state first. Kite API facts: the user-level `zerodha-expert` skill. Engine-math
reviews: the project skill `options-math-review`.

## Improving how we work
Owner's rule (27 Nov 2026): find the fix for every problem and recommend it without being asked; the owner decides.
- Log friction (a repeat, a long wait, a manual step done 3 times, a workaround): `docs/process/friction-log.md`.
- Turn the log into ranked recommendations at session end or at a second occurrence: the `improve` skill, `.claude/skills/improve/SKILL.md`.
- The rule that makes this a duty: `.claude/rules/project/improve-proactively.md` (extends kit `learning.md`).
- Sweep for unprocessed repeats (log rows, repeated commit shapes, skill drafts, skill count of 15): `python scripts/process/workflow_scan.py [--summary|--json|--check-drafts]`; shown at session start (`scripts/hooks/workflow_scan_start.py`) and in the Stop reminder (`scripts/hooks/friction_log_due.py`). A line `CHECK DID NOT RUN` means a hook failed: read `<git-common-dir>/ofo-friction/last-error`.

## Reference
- `docs/reference/chatgpt/`: the two chat transcripts (primary) and handoff files; reference only, never edited;
  `spec/` wins (ADR-031). Map: `spec/traceability/source-map.md`.
- Legacy repos (`abhayla/algochanakya` main source; `OFO`, `NewOFO`, `OptionsForOptions` reference) are never edited;
  copied code names its source repo, commit and path, meets every hard rule and gets its own tests
  (`spec/technical-design/legacy-reuse.md`, pinned to `bf9faf7`). The engine and order execution are built new.
- Coding standards (REQ-075, ADR-093): a standard is an automatic check or marked review-only; real-world values have
  one home module; per-technology rules load by path from `.claude/rules/project/`.

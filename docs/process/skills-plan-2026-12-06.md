# Plan: project skills built and proven with Anthropic's skill-creator (6 Dec 2026)

Status: DRAFT for the owner's review. Nothing in this plan is started. Standing-direction step: clean-up D-13.
Goal contract that runs it: `docs/process/goal-contract-GC-SKILLS1-2026-12-07.md`.
Ledger that tracks it: `docs/process/GC-SKILLS1-ledger.md`.

## 1. The intent (owner, confirmed 6 Dec 2026)

1. A standing rule in `CLAUDE.md`: repeated processes get automated, by a skill where a skill fits.
2. Scan this project under that rule for the top repeated processes that suit a skill.
3. Create those skills by Anthropic's best practices, using Anthropic's skill-creator skill. The three drafts written
   on 6 Dec are input, not finished work.

Steps 1 and 2 are done (pull request 892 and the research below). This plan is step 3.

## 2. What the research found

Sources: `docs/process/improve-pass-2026-12-06.md` (friction log and 2,009 commit subjects),
`docs/process/skills-research-2026-12-06/deep-scan.md` (255 brief files, 66 handovers, 55 goal contracts, the runbook,
17 rule files and 6 skills, read by content), `docs/process/skills-research-2026-12-06/tooling-research.md`, and
Anthropic's documentation (links in section 9).

### 2.1 Which repeats suit a skill

| Rank | Candidate | Evidence | Can be tested offline on real inputs | Verdict for this plan |
|---|---|---|---|---|
| 1 | `ci-red-triage` | 6 friction rows, about 310 logged minutes, 8 dated cases | Yes: two real failed CI logs | In |
| 2 | `live-test-day` | 9 friction rows, about 135 minutes of live market lost on 2 Dec alone | Yes: the real 2 Dec register (86 rows, none classed) | In, manual start only |
| 3 | `defect-class-fix` | 152 finding records since 15 Oct; no minutes logged | Yes: three named findings | In, but the no-skill baseline decides if it survives |
| 4 | `coordinate-lanes` (a split of the 266-line `lanes` skill) | 55 files, three friction rows (one cost 3 hours) | Partly | Out of this goal: it changes a live skill every lane loads |
| 5 | `session-handover` | 66 files, no time lost logged | Yes | Not yet: below the evidence bar |
| 6 | Extend `owner-decision` (owner-away question file) | 37 files | Yes | Not yet: no time lost logged |
| 7 | `write-goal-contract` | 55 files, none since 24 Nov | Yes | Not yet: may be dormant |

The deep scan's main finding: lane-brief text is already remedied. No brief file has been added since 7 Nov, because
`scripts/orchestrator/make_brief.py` and the `lanes` skill now generate what old briefs repeated. So the true list of
skill-shaped repeats is short. Most remaining repeats need a hook or script (22 friction rows), not a skill.

### 2.2 What skill-creator requires (read in full on 6 Dec)

1. Test cases as folders: a realistic request, what a good result looks like, and checkable pass/fail statements.
2. Each case run twice in the same turn: with the skill and with no skill (the baseline).
3. Grading of every statement with evidence, then one benchmark (pass rate, time, tokens, and the difference).
4. A results page the owner reads, then a revision, then a full re-run.
5. A trigger test: about 20 realistic requests, half of which should not trigger the skill, to tune the description.
6. Style: explain why a step matters; avoid rigid all-capitals rules; bundle a script for work every run repeats.

The 6 Dec drafts skipped steps 2, 3 and 5. So today nobody knows whether any draft beats having no skill.

### 2.3 Tooling facts (checked in this cloud environment)

- Skill-creator's scripts run here: the benchmark and the standalone results page were produced on a test workspace,
  and a one-request trigger test returned `Results: 1/1 passed`.
- The trigger test writes a temporary file into the nearest project folder and starts a child session that loads
  that project's hooks. It must run from a scratch copy, never from the checkout.
- Any change under `.claude/skills/` takes the full pre-push check (about 11 to 14 minutes). Documents under
  `docs/process/` take the short path.
- Only the three builder helper types can write files; the verifier is read-only.
- `claude plugin eval` could not be confirmed in this environment. This plan uses skill-creator's own method.
- Claude Code has a `/goal` command; this project has started 55 goal contracts with `/goal <contract path>`. Its
  judge reads only the conversation, so "done" must be a checker's printed output, not the session's own words.
  Whether `/goal` works in a cloud session is not documented; the start prompt carries a fallback.

## 3. What will be built

| Part | Result |
|---|---|
| A. Foundations | A ledger checker that alone decides "done"; a live-skill check; a proven test harness; a safe trigger-test set-up |
| B. Three skills | `ci-red-triage`, `live-test-day`, `defect-class-fix`: each tested with and without the skill, graded, revised, trigger-tested, independently verified, then live or declined on numbers |
| C. Always-loaded text | The project-owned cuts the owner ticks in decision D2 |
| D. Non-skill fixes | Not built. Filed as issues with their evidence, so they are not lost |
| E. Close | One checked push, a pull request, a handover, and a final report with evidence |

## 4. The bar a skill must clear

| Test | Bar | If it fails |
|---|---|---|
| Structure | `workflow_scan.py --check-drafts` passes; at least 3 test cases from real dated project cases | Fix; it is not a judgement call |
| Value | With-skill pass rate at least 0.80 AND at least 0.20 above the no-skill baseline, on the final iteration | `DECLINED`, with the numbers; the draft stays in `docs/process/skill-drafts/` |
| Statements | No statement that passes with and without the skill is counted (it proves nothing) | Replace the statement, re-grade |
| Second model | One with-skill pass on Haiku, reported | Information only, unless the skill is meant for Haiku helpers |
| Trigger | Held-out trigger score at least 0.80 after tuning (not for manual-only skills) | Reported; go-live needs the owner |
| Independent check | A verifier re-derives the pass rates from the grading files and reads two outputs | Row cannot be `DONE` |
| Rounds | At most 2 revision rounds per skill | Park with an issue, or decline |

## 5. Tasks

Full "done when" lines are in the goal contract, section 3. Summary:

| Id | Task | Model | Done when (short) |
|---|---|---|---|
| s01 | Start: branch from main, confirm pull request 892 is on main | main session | Rule I4 found on main; scan summary printed |
| s02 | Ledger checker with tests | Sonnet builder | Tests green; three planted faults turn it red; run on the real ledger |
| s03 | Check for live skills (`--check-skills`) | Sonnet builder | Tests green; real run lists the six existing skills |
| s04 | Test harness proven on ONE real case (the goal's core proof) | Sonnet builder | One case run with and without the skill, graded, benchmarked, results page produced |
| s05 | Trigger test proven safe | Sonnet builder | One request run from a scratch copy; the checkout stays clean |
| c1 to c9 | `ci-red-triage` through the full loop | Sonnet runs, Haiku pass, verifier | See section 4 |
| l1 to l9 | `live-test-day` through the full loop (trigger test not applicable: manual only) | same | See section 4 |
| d1 to d9 | `defect-class-fix` through the full loop | same | See section 4 |
| s40 | Always-loaded text: the cuts ticked in D2 | Sonnet builder | Every removed sentence found at its new home; the size line quoted |
| s50 | File the top non-skill fixes as issues | Haiku | Issue numbers listed |
| s51 | List kit-owned fixes for the owner to file | Haiku | File written |
| s60 | Pre-push check, push, pull request, online checks | Sonnet | `TOTAL PASS`; checks green |
| s61 | Handover, friction log, reviewed-patterns list | Haiku | Files updated |
| s62 | Final report | main session | Ledger checker prints `LEDGER COMPLETE` |

The nine steps per skill: (1) test cases from real cases, (2) runs with and without the skill, (3) grade, benchmark
and results page, (4) revise and re-run, (5) Haiku pass, (6) verdict against the bar, (7) trigger test, (8)
independent verification, (9) go live or hand to the owner.

## 6. How "done" is tracked

- One ledger, `docs/process/GC-SKILLS1-ledger.md`, one row per task.
- Status words: `TODO`, `IN PROGRESS`, `DONE`, `DECLINED`, `PARKED`, `BLOCKED-OWNER`, `N/A`.
- A row is `DONE` only when it has a proof (the command and its result line), an evidence file that exists in the
  repository, and a "verified by" entry from a helper that did not build it.
- `scripts/process/goal_ledger_check.py` (task s02) enforces that. The goal ends only when it prints
  `LEDGER COMPLETE`. The session cannot mark the goal done by saying so.

## 7. Decisions for the owner

| Id | Decision | Recommendation | Why |
|---|---|---|---|
| D1 | May a skill that clears the bar go live without a second approval? | Yes for the three named skills; the results pages are still delivered, and a live skill is one folder to remove | Otherwise the goal cannot finish unattended; it would stop at "ready for the owner" three times |
| D2 | Apply project-owned cuts to the always-loaded text? Listed in section 8 | Yes, items 1 to 3 only | The text is 9,637 bytes against a cap of 8,192; 6 Dec added 385 of that |
| D3 | May the session merge its own pull request once checks are green? | Yes, as for pull request 892 | Otherwise the skills are not on main when the goal ends |
| D4 | Include candidate 4, the `lanes` split? | No | It changes a skill every lane loads; do it after the method is proven on three new skills |
| D5 | Trigger-test size | 3 rounds, 2 runs per request (about 120 short calls per skill) | Skill-creator's default of 5 rounds and 3 runs is about 300 calls per skill |

## 8. Always-loaded text: the cuts on offer (decision D2)

| # | Cut | Bytes | Where the text goes | Recommended |
|---|---|---|---|---|
| 1 | Rule I1 thresholds and I4 detail in `improve-proactively.md` | 545 | The `improve` skill already holds them | Yes |
| 2 | The `#N` close-keyword hard rule in `CLAUDE.md` | 104 | Enforced by `pr_close_check.py`; one line stays in the runbook | Yes |
| 3 | The Commands bullets in `CLAUDE.md` | 242 | The runbook already repeats them | Yes |
| 4 | The 6 Dec `CLAUDE.md` line on repeated workflows | 115 | Rule I4 says the same | No: the owner asked for this line |
| 5 | A shorter model-routing rule | about 227 | The `lanes` skill | No: the owner's own 13 Nov wording |
| 6 | Read-first items 4 and 5 in `CLAUDE.md` | 458 | The runbook | Owner's call |

Items 1 to 3 remove 891 bytes: 9,637 becomes about 8,746, still 554 over. Getting under the cap needs item 6 or a
kit change (1,321 bytes of kit rules are procedures; that is a harvest issue in the kit repository).

## 9. Not in this goal

- The 22 hook-or-script fixes. The top five (task s50 files them): a stop check for a turn that ends with a
  background run pending; one fast pre-check before the first push; an automatic clock stamp; a branches-against-main
  audit at session start; a coordinator sweep script.
- Kit-owned fixes (helper definitions that briefs keep restating; the `lupa` package check). This session's GitHub
  access does not cover the kit repository, so task s51 only lists them.
- Candidates 4 to 7 of section 2.1.
- Recommendation 10 of 6 Dec (move this loop into the kit after two weeks of use): due 20 Dec 2026.

## 10. Cost, time and risks

| Item | Estimate (a guess, not a measurement) |
|---|---|
| Helper runs | About 35 per skill (two rounds of 3 cases, with and without, plus graders, a Haiku pass and a verifier); about 130 in all |
| Trigger-test calls | About 120 short calls per model-invoked skill; 2 skills |
| Wall-clock | 5 to 8 hours unattended |
| Owner time | About 15 minutes per skill to read a results page; none is needed for the run to finish if D1 is yes |

| Risk | Handling |
|---|---|
| `/goal` may not work in a cloud session | The start prompt works without it: the contract's run rules and the ledger checker are the same either way |
| A skill does not beat the baseline | It is declined on numbers. That is a correct result, not a failure of the goal |
| `live-test-day` cannot be fully proven without a live market | Its test cases are planning tasks on the real 2 Dec register; steps that need a live market stay marked `(proposed)` and are listed for the first live day |
| The trigger test loads project hooks in a child session | Run from a scratch copy; task s05 proves the checkout stays clean before any real use |
| Context grows over many hours | Helpers do the work; the ledger and the contract are files, re-read after every compaction |

## 11. Sources

- Skills: https://code.claude.com/docs/en/skills
- Skill best practices: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- Skills overview: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview
- Goal command: https://code.claude.com/docs/en/goal
- Memory and `CLAUDE.md`: https://code.claude.com/docs/en/memory
- Hooks: https://code.claude.com/docs/en/hooks
- Context and compaction: https://code.claude.com/docs/en/context-window
- Skill-creator: the `anthropic-skills:skill-creator` skill, read in full on 6 Dec 2026.

# Plan: eight project skills built and proven with Anthropic's skill-creator (6 Dec 2026, updated 7 Dec)

Status: DRAFT for the owner's review. On 7 Dec the owner chose eight skills (section 2.1) and plain names (section 2.2).
Nothing in this plan is started. Standing-direction step: clean-up D-13.
Goal contract that runs it: `docs/process/goal-contract-GC-SKILLS1-2026-12-07.md`.
Ledger that tracks it: `docs/process/GC-SKILLS1-ledger.md`.

## Words used here

| Term | Plain meaning |
|---|---|
| Ledger checker | A small program that reads the task list and says whether anything is unfinished |
| Baseline | The same task done without the skill |
| Held-out score | The score on requests the tuning never saw |
| Always-loaded text | Text Claude reads at the start of every session |
| Kit | The shared starter package this project is built on |
| Harvest issue | A request to the starter package's owners |
| Compaction | When old chat is shortened to save space |
| Artifact | A private web page |
| Pre-push check | The full test run before code is sent to GitHub |
| Discriminating check | A check that tells the two runs apart |

## 1. The intent (owner, confirmed 6 Dec 2026)

1. A standing rule in `CLAUDE.md`: repeated processes get automated, by a skill where a skill fits.
2. Scan this project under that rule for the top repeated processes that suit a skill.
3. Create those skills by Anthropic's best practices, using Anthropic's skill-creator skill. The three drafts written
   on 6 Dec are input, not finished work. On 7 Dec the owner widened step 3 to eight skills: "Include all these skills
   in the plan with the new names - 1 to 6, 9, 10".

Steps 1 and 2 are done (pull request 892 and the research below). This plan is step 3, for eight skills.

## 2. What the research found

Sources: `docs/process/improve-pass-2026-12-06.md` (friction log and 2,009 commit subjects),
`docs/process/skills-research-2026-12-06/deep-scan.md` (255 brief files, 66 handovers, 55 goal contracts, the runbook,
17 rule files and 6 skills, read by content), and Anthropic's documentation (links in section 11). The tooling facts
are in section 2.3 of this plan and section 2 of the contract (a short note is in `tooling-research.md`).

### 2.1 Which repeats suit a skill

| Rank | Candidate (new name) | Evidence | Can be tested offline on real inputs | In this goal |
|---|---|---|---|---|
| 1 | `diagnose-failed-github-checks` | 6 friction rows, about 310 logged minutes, 8 dated cases | Yes: two real failed CI logs | Yes. Built first: it proves the method |
| 2 | `run-live-market-test-day` | 9 friction rows, about 135 minutes of live market lost on 2 Dec alone | Yes: the real 2 Dec register (86 rows, none classed) | Yes. Manual start only |
| 3 | `fix-bug-and-all-similar-cases` | 152 finding records since 15 Oct; no minutes logged | Yes: three named findings | Yes. The no-skill baseline decides if it survives |
| 4 | `coordinate-parallel-sessions` (a split of the 266-line `lanes` skill) | 55 files, three friction rows (one cost 3 hours) | Partly | Yes. Built last: every parallel session loads `lanes` |
| 5 | `write-session-handover` | 66 files, no time lost logged | Yes | Yes |
| 6 | `owner-decision` (existing skill, extended with the question file for when the owner is away) | 37 files with "Business call:" | Yes | Yes. Keeps its name |
| 7 | `write-a-goal-contract` | 55 files, none since 24 Nov | Yes | No: may be dormant; no goal contract has been written in December |
| 8 | `upgrade-the-starter-package` | 2 real cases (kit 1.16.0 and 1.21.0) | Not tested | No: two cases are below the bar and it would merge code |
| 9 | `audit-unmerged-branches` | 4 real cases (friction log 6 Dec: 9 branches missed by `UNMERGED-BRANCHES.md`) | Yes | Yes. Bundles an audit script |
| 10 | `merge-parallel-session-branches` | 122 merge commits; the scripts exist in `scripts/orchestrator/` | Partly | Yes. Manual start only; it merges |

Candidates 7 and 8 are the two left out. Both have too little evidence to justify the cost of a full test loop.

**What changed on 7 Dec.** The earlier recommendation was three skills (candidates 1 to 3). The owner chose 1 to 6, 9
and 10 against that. It changes the cost and time (section 10: about 300 helper runs, about 720 trigger-test calls, 14
to 20 hours instead of 5 to 8), and it adds two edits to live skills (`lanes` and `owner-decision`), which this goal
only drafts. Candidates 9 and 10 may turn out better as plain scripts (decision D6).

The deep scan's main finding: lane-brief text is already remedied. No brief file has been added since 7 Nov, because
`scripts/orchestrator/make_brief.py` and the `lanes` skill now generate what old briefs repeated. So the true list of
skill-shaped repeats is short. Most remaining repeats need a hook or script (22 friction rows), not a skill.

### 2.1a Names

The owner asked that names be "self-explanatory, user-friendly, and easy to understand from their name". The rule used:
a name starts with a verb, has no abbreviations, is lowercase with hyphens, and is 64 characters or fewer.

| Old name | New name | One line, in plain words |
|---|---|---|
| `ci-red-triage` | `diagnose-failed-github-checks` | Find why GitHub checks failed and what to fix first |
| `live-test-day` | `run-live-market-test-day` | Plan and run a test day against the live market, paper orders only |
| `defect-class-fix` | `fix-bug-and-all-similar-cases` | Fix a bug and every other case of the same kind |
| candidate 9 | `audit-unmerged-branches` | List branches whose work is not on main yet, with two checks per branch |
| candidate 10 | `merge-parallel-session-branches` | Merge the branches of parallel sessions in a safe order |
| candidate 5 | `write-session-handover` | Write the end-of-session handover in the project's five-part shape |
| candidate 6 | `owner-decision` (kept) | Record an owner decision; now also write the question file when the owner is away |
| candidate 4 | `coordinate-parallel-sessions` | What the coordinator does: sweep, close and archive sessions |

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
  and a one-request trigger test returned `Results: 1/1 passed`. Anthropic's validator `quick_validate` is part of the
  same folder; it rejects the `when_to_use` field, which the live `owner-decision` skill uses.
- The trigger test writes a temporary file into the nearest project folder and starts a child session that loads
  that project's hooks. It must run from a scratch copy, never from the checkout.
- Any change under `.claude/skills/` takes the full pre-push check (about 11 to 14 minutes). Documents under
  `docs/process/` take the short path.
- Only the three builder helper types can write files; the verifier is read-only.
- `claude plugin eval` could not be confirmed in this environment. This plan uses skill-creator's own method.
- Claude Code has a `/goal` command; this project has started 55 goal contracts with `/goal <contract path>`. Its
  judge reads only the conversation, so "done" must be the printed output of commands the session ran, not its own
  words.
  Whether `/goal` works in a cloud session is not documented; the start prompt carries a fallback.

## 3. What will be built

| Part | Result |
|---|---|
| A. Foundations | A ledger checker (the small program that alone decides "done"); a skills check; a proven test harness; a safe trigger-test set-up |
| B. Eight skills | Six new skills (`diagnose-failed-github-checks`, `run-live-market-test-day`, `fix-bug-and-all-similar-cases`, `audit-unmerged-branches`, `merge-parallel-session-branches`, `write-session-handover`), one extended skill (`owner-decision`) and one split (`coordinate-parallel-sessions`, out of `lanes`): each tested, graded, revised, trigger-tested where it starts by itself, independently verified, then handed to the owner in a packet with a recommendation. Three have no draft yet; step 1 writes it from real project sources, and a skill with fewer than 3 real dated cases is declined at step 1. Nothing goes live in this goal; the results page is a file in the repository (`review.html`) and also a private web page if publishing works |
| C. Always-loaded text | The project-owned cuts the owner ticks in decision D2 |
| D. Non-skill fixes | Not built. Filed as issues with their evidence, so they are not lost |
| E. Close | One checked push, a pull request, a handover, and a final report with evidence |

## 4. The bar a skill must clear

Two skills have their own bar, because they change a skill that is live today. Their baseline is the current live skill,
not "no skill". For `owner-decision`: the new version passes at least 0.80, is at least 0.20 better than the old one on
the owner-away cases, and is not worse than the old one on at least 2 cases of the existing routine. For
`coordinate-parallel-sessions`: the new skill plus the shortened `lanes` together pass at least 0.80 and are not more
than 0.05 below today's `lanes`, a helper session that is not the coordinator still passes with the shortened `lanes`,
and `lanes` gets at least 100 lines shorter. The other six use the table below.

| Test | Bar | If it fails |
|---|---|---|
| Structure | `workflow_scan.py --check-drafts` passes; at least 3 test cases from real dated project cases | Fix; it is not a judgement call |
| Value | With-skill pass rate at least 0.80 AND at least 0.20 above the no-skill baseline, on the final iteration | `DECLINED`, with the numbers; the draft stays in `docs/process/skill-drafts/` |
| Statements | All statements are counted in the bar. A statement that passes with and without the skill (not a discriminating check) is named in the analyst notes and replaced for the next run | Replace the statement, re-run |
| Second model | One with-skill pass on Haiku, reported | Information only, unless the skill is meant for Haiku helpers |
| Anthropic's validator | `quick_validate` passes | Fix; if only the `when_to_use` field is rejected, report it |
| Trigger | Held-out score (on requests the tuning never saw) at least 0.80 after tuning; not for manual-only skills (`run-live-market-test-day`, `merge-parallel-session-branches`) or declined skills | Reported in the owner packet |
| Independent check | A verifier re-derives the pass rates from the grading files and reads two outputs | Row cannot be `DONE` |
| Rounds | At most 2 revision rounds per skill | Park with an issue, or decline |

## 5. Tasks

Full "done when" lines are in the goal contract, section 3. Summary:

| Id | Task | Model | Done when (short) |
|---|---|---|---|
| s01 | Start: branch from main (or the plan branch), confirm rule I4 | main session | Rule I4 found on main, or the plan branch recorded as base; scan summary printed |
| s02 | Ledger checker with tests | Sonnet builder | Tests green; planted faults (missing id, wrong status word, builder equals verifier, wrong verdict, empty evidence file) turn it red; run on the real ledger |
| s03 | Skills check (`--check-skills`, with `--require-evals` and `--drafts`) | Sonnet builder | Tests green; real run lists the six existing skills |
| s04 | Test harness proven on ONE real case (the goal's core proof) | Sonnet builder | One case run with and without the skill, graded, benchmarked, results page produced |
| s05 | Trigger test proven safe | Sonnet builder | One request run from a scratch copy; the checkout stays clean |
| c1 to c9 | `diagnose-failed-github-checks` through the full loop, ending in an owner packet | Sonnet runs, Haiku pass, verifier | See section 4 |
| l1 to l9 | `run-live-market-test-day` (trigger test not applicable: manual only) | same | See section 4 |
| d1 to d9 | `fix-bug-and-all-similar-cases` | same | See section 4 |
| u1 to u9 | `audit-unmerged-branches` (draft written in step 1) | same | See section 4 |
| m1 to m9 | `merge-parallel-session-branches` (draft written in step 1; manual only) | same | See section 4 |
| h1 to h9 | `write-session-handover` (draft written in step 1) | same | See section 4 |
| q1 to q9 | `owner-decision`, extended (compared with the live skill) | same | q bar, section 4 |
| p1 to p9 | `coordinate-parallel-sessions`, split from `lanes` (compared with the live `lanes`) | same | p bar, section 4 |
| s40 | Always-loaded text: the cuts ticked in D2 | Sonnet builder | Every removed sentence found at its new home; the size line quoted |
| s50 | File the top non-skill fixes as issues | Haiku | Issue numbers listed |
| s51 | List kit-owned fixes for the owner to file | Haiku | File written |
| s60 | Pre-push check, push, pull request, online checks | Sonnet | `TOTAL PASS`; checks green |
| s61 | Handover, friction log, reviewed-patterns list | Haiku | Files updated |

The final report is not a task row. The last turn of the run runs the ledger checker and prints its raw output.

The nine steps per skill: (1) test cases from real cases, (2) runs with and without the skill, (3) grade, benchmark
and results page (`review.html`, committed, and a private web page if publishing works), (4) revise and re-run, (5)
Haiku pass, (6) verdict against the bar, (7) trigger test, (8) independent verification, (9) owner packet. Going live
is not a step of this goal: it happens after the owner's yes (see "What you do after the run").

Build order, riskiest last: `diagnose-failed-github-checks` first (it proves the method and cannot be parked), then
`run-live-market-test-day`, `fix-bug-and-all-similar-cases`, `audit-unmerged-branches`,
`merge-parallel-session-branches`, `write-session-handover`, `owner-decision`, and last `coordinate-parallel-sessions`,
because every parallel session loads `lanes` and a mistake there would reach all of them. A skill with no draft starts
by writing one from real cases; if fewer than 3 real dated cases exist, it is declined at step 1 and the owner still
gets a short packet saying why.

## 6. How "done" is tracked

- One ledger, `docs/process/GC-SKILLS1-ledger.md`, one row per task (82 rows: 5 + 72 + 5). Status words: `TODO`, `IN
  PROGRESS`, `DONE`, `DECLINED`, `PARKED`, `BLOCKED-OWNER`, `N/A`.
- A row is `DONE` only with a proof (the command and its result line), an evidence file in the repository, and a
  "verified by" entry from a helper that did not build it.
- The ledger checker (`scripts/process/goal_ledger_check.py`, task s02) decides when the goal is done. The session
  cannot mark the goal done by saying so. Six protections:
  1. The list of 82 task ids is fixed. None can be removed, added or repeated.
  2. "Not applicable" and "waiting on the owner" are allowed only on named rows. Rows that prove the method cannot be
     parked.
  3. A declined skill's numbers are recomputed by the program from the result files, against that skill's own bar. A
     status that disagrees with them is rejected.
  4. Every proof is a saved raw output. The proof line must be found in that file.
  5. The builder cannot sign as its own checker.
  6. The program's fingerprint (sha256) is recorded by the verifier, so the program cannot be quietly changed.

## 7. Decisions for the owner

| Id | Decision | Recommendation | Why |
|---|---|---|---|
| D1 | Go-live: the owner approves each skill from its packet after the run. Alternative: pre-approve the eight now. | Approve each from its packet (this is also the default if you do not answer) | Pre-approving before any result exists would go against the rule set on 6 Dec (I4, the improve skill and D-13) that the owner approves each skill |
| D2 | Apply project-owned cuts to the always-loaded text? Listed in section 8 | Yes, items 1 to 3 only | The text is 9,637 bytes against a cap of 8,192; 6 Dec added 385 of that |
| D3 | May the session merge its own pull request once checks are green? | Yes, as for pull request 892 | Otherwise the packets are not on main when the goal ends |
| D4 | Include the `lanes` split and candidates 5, 6, 9 and 10? | **Decided by the owner, 7 Dec: yes** ("Include all these skills in the plan with the new names - 1 to 6, 9, 10") | My earlier recommendation was no. The goal only drafts the two live-skill changes; nothing live is edited |
| D5 | Trigger-test size | 3 rounds, 2 runs per request (about 120 short calls per skill) | Skill-creator's default of 5 rounds and 3 runs is about 300 calls per skill |
| D6 | For information, not a question: candidates 9 and 10 may turn out to be better as plain scripts. If the no-skill comparison shows no gain, they are declined on numbers | None needed | The test decides, not a guess made now |

## What you do after the run

1. Read eight owner packets, one per skill (about 15 minutes each, about 2 hours in all). Each has the numbers, the
   verdict and a recommendation in plain words.
2. Say yes or no to each skill.
3. A short follow-up (about 20 minutes plus one pre-push check) puts the approved skills live: move the folder, run
   the skills check, run the full pre-push check, open a pull request. For `owner-decision` the approved version
   replaces the live folder; for `coordinate-parallel-sessions` the new skill is added and `lanes` is replaced by the
   shortened version.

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
kit change (1,321 bytes of kit rules are procedures; that is a harvest issue, a request to the starter package's
owners).

## 9. Not in this goal

- The 22 hook-or-script fixes. The top five (task s50 files them): a stop check for a turn that ends with a
  background run pending; one fast pre-check before the first push; an automatic clock stamp; a branches-against-main
  audit at session start; a coordinator sweep script.
- Kit-owned fixes (helper definitions that briefs keep restating; the `lupa` package check). This session's GitHub
  access does not cover the kit repository, so task s51 only lists them.
- Candidates 7 and 8 of section 2.1 (`write-a-goal-contract`, `upgrade-the-starter-package`).
- Recommendation 10 of 6 Dec (move this loop into the kit after two weeks of use): due 20 Dec 2026.

## 10. Cost, time and risks

| Item | Estimate (a guess, not a measurement) |
|---|---|
| Helper runs | About 35 per skill (two rounds of 3 cases, with and without, plus graders, a Haiku pass and a verifier); about 300 in all for eight skills. Cap in the contract: 500 |
| Trigger-test calls | About 120 short calls for each of the 6 skills Claude starts by itself: about 720. Cap in the contract: 800 |
| Wall-clock | 14 to 20 hours, likely more than one session, so the goal is written to resume from the ledger; each skill's evidence is pushed after its step 9 |
| Owner time | None during the run. Review happens after it: about 15 minutes per owner packet, 8 packets |

| Risk | Handling |
|---|---|
| `/goal` may not work in a cloud session | The start prompt works without it: the contract's run rules and the ledger checker are the same either way |
| A skill does not beat the baseline | It is declined on numbers. That is a correct result, not a failure of the goal |
| All eight skills may be declined | That would mean the project's rules already cover these processes and a skill adds nothing; it is a valid result, and the report says so in its first line |
| `run-live-market-test-day` cannot be fully proven without a live market | Its test cases are planning tasks on the real 2 Dec register; steps that need a live market stay marked `(proposed)` and are listed for the first live day |
| The trigger test loads project hooks in a child session | Run from a scratch copy; task s05 proves the checkout stays clean before any real use |
| Changing two live skills (`lanes` and `owner-decision`) | Nothing live is edited by the goal. The proposed versions sit in the drafts folder and go live only after the owner's yes; they are compared with the live skill, not with no skill |
| The skill list grows to up to 13 of a cap of 15 | 6 live today plus 6 new (12) plus the split-out `coordinate-parallel-sessions` (13); `owner-decision` and the shortened `lanes` add no folder. The goal checks the count after the owner's yes |
| More skills means more text read each session (about 100 words each, the description line) | Descriptions are tuned short in step 7; the packet reports the added size |
| The run is long and a session may end part-way | The ledger is the memory: a new session started with the same prompt resumes from it |
| Context grows over many hours | Helpers do the work; the ledger and the contract are files, re-read after every compaction (old chat being shortened) |

## 11. Sources

- Skills: https://code.claude.com/docs/en/skills
- Skill best practices: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- Skills overview: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview
- Goal command: https://code.claude.com/docs/en/goal
- Memory and `CLAUDE.md`: https://code.claude.com/docs/en/memory
- Hooks: https://code.claude.com/docs/en/hooks
- Context and compaction: https://code.claude.com/docs/en/context-window
- Skill-creator: the `anthropic-skills:skill-creator` skill, read in full on 6 Dec 2026.

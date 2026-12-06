# GC-SKILLS1 ledger

Contract: `docs/process/goal-contract-GC-SKILLS1-2026-12-07.md` (full "done when" lines in its section 3). Plan:
`docs/process/skills-plan-2026-12-06.md`. Checked by `python scripts/process/goal_ledger_check.py` (task s02). The
list holds exactly 82 ids, each once: s01 to s05, nine steps for each of the eight skills c, l, d, u, m, h, q, p (72),
and s40, s50, s51, s60, s61. The final report is not a row. A new session resumes from the first row that is not closed.

Skills: c `diagnose-failed-github-checks`, l `run-live-market-test-day`, d `fix-bug-and-all-similar-cases`,
u `audit-unmerged-branches`, m `merge-parallel-session-branches`, h `write-session-handover`, q `owner-decision`
(extended), p `coordinate-parallel-sessions` (split out of `lanes`).

Base commit of origin/main at s01: 315ec07a0213e1b834f1aa63c7d8c1256a08fbd3

Pull request: 894 (draft, opened 7 Dec 2026).

Run branch base at s01: `origin/claude/gc-skills1-plan` at `c365cc814abe6d6db57fbf3eb80b5d288154c9cf` (the contract was not on `main`, so the plan branch is the base; recorded 7 Dec 2026 00:45 IST).

Status words: `TODO`, `IN PROGRESS`, `DONE`; `DECLINED` (step 1 of u, m, h, with
`cases-found.md`; step 6 of every skill);
`N/A` (s40; step 7 of any skill; steps 2 to 8 only of a skill declined at step 1; step 9 never);
`BLOCKED-OWNER` (s60 only); `PARKED` (with `#<issue>`; never on s01 to s05, c1 to c9, s60, s61). Step 8 is always
required, except `N/A` on a skill declined at step 1; a skill declined at step 6 still needs it. A row is `DONE` only
with a proof (a backticked command, then `->` and its result line, found in
`docs/process/skill-evals/GC-SKILLS1-proofs/<id>.txt`), a tracked evidence file under `docs/process/skill-evals/`, and
a `Verified by` helper that is not the `Built by` helper. `<id>-verify.md` sits beside the proof: the main session saves
the verifier's reply verbatim, and its first line is `Verifier: <helper type> <date and time IST>; built nothing in
this task`. Step 6 rows are checked against the final `benchmark.json` and the bar of that skill (q and p read
`old_skill`). After every row that becomes `DONE`, `DECLINED`, `N/A`, `PARKED` or `BLOCKED-OWNER`, commit and push the
ledger, that row's proof files and its evidence. Update a row in the same turn its state changes.

| Id | Task | Status | Built by | Proof (command -> result line) | Evidence file | Verified by |
|---|---|---|---|---|---|---|
| s01 | Start: branch from main or the plan branch, confirm rule I4 | DONE | main session | `python scripts/process/workflow_scan.py --summary` -> Workflow scan: 2 log rows unprocessed (oldest 1 days; 0 repeat by hand), 3 commit shapes repeated 3+ times, 0 file-name shapes repeated 3+ times, 3 drafts awaiting the owner, skills 6 of 15. Run the improve skill. | `docs/process/skill-evals/GC-SKILLS1-proofs/usage.md` | verifier helper (Sonnet), 7 Dec 00:42 IST |
| s02 | Ledger checker with tests | DONE | builder helper (Sonnet), two rounds | `python -m pytest tests/hooks/test_goal_ledger_check.py -q -p no:cacheprovider` -> 85 passed in 9.81s | `docs/process/skill-evals/GC-SKILLS1-proofs/s02.txt` | verifier helpers (Sonnet), round 1 at 00:48 and round 2 at 00:53 IST, 7 Dec; fingerprint in `checker.sha256` |
| s03 | Check for skills (--check-skills, --require-evals, --drafts) | DONE | builder-b helper (Sonnet) | `python -m pytest tests/hooks/test_workflow_scan.py -q -p no:cacheprovider` -> 71 passed in 1.76s | `docs/process/skill-evals/GC-SKILLS1-proofs/s03.txt` | verifier helper (Sonnet), 7 Dec 00:44 IST |
| s04 | Core proof: one real case with and without the skill, graded, benchmarked, results page | DONE | builder helpers (Sonnet): case builder, two run helpers, two graders, benchmark and page helper | `python -c "import json,os;d='docs/process/skill-evals/diagnose-failed-github-checks/iteration-0/';b=json.load(open(d+'benchmark.json'));print('runs', sorted((r['configuration'],r['result']['pass_rate']) for r in b['runs']), 'review_bytes', os.path.getsize(d+'review.html'))"` -> runs [('with_skill', 1.0), ('without_skill', 1.0)] review_bytes 74992 | `docs/process/skill-evals/diagnose-failed-github-checks/iteration-0/benchmark.json` | verifier helper (Sonnet), 7 Dec 00:54 IST |
| s05 | Trigger test proven safe from a scratch copy | DONE | builder-c helper (Sonnet); main session for the git status before and after | `bash /tmp/claude-0/s/959783440651/scratchpad/run_s05.sh claude-fable-5-2` -> Results: 1/1 passed | `docs/process/skill-evals/GC-SKILLS1-proofs/s05.txt` | verifier helper (Sonnet), 7 Dec 00:57 IST |
| c1 | diagnose-failed-github-checks: Test cases from real dated cases | DONE | builder helper (Sonnet), two rounds; a Haiku helper for one answer-key sentence (owner-questions Q5) | `python scripts/process/workflow_scan.py --check-skills --require-evals diagnose-failed-github-checks --drafts` -> PASS diagnose-failed-github-checks: 3 cases | `docs/process/skill-evals/diagnose-failed-github-checks/cases-and-statements.md` | verifier helpers (Sonnet), 7 Dec 01:03, 01:08 and 01:10 IST; three real logs, none reconstructed |
| c2 | diagnose-failed-github-checks: Iteration 1 runs, with and without the skill | DONE | six builder-c run helpers (Sonnet), spawned in one turn; timing saved by the main session from each completion notice | `python -c "import os;d='docs/process/skill-evals/diagnose-failed-github-checks/iteration-1/';c=sorted(x for x in os.listdir(d) if os.path.isdir(d+x));print('cases', len(c), 'complete runs', sum(1 for x in c for g in ('with_skill','without_skill') if os.path.getsize(d+x+'/'+g+'/outputs/diagnosis.md')>0 and os.path.getsize(d+x+'/'+g+'/timing.json')>0))"` -> cases 3 complete runs 6 | `docs/process/skill-evals/diagnose-failed-github-checks/iteration-1/api-job-one-failing-test/eval_metadata.json` | verifier helper (Sonnet), 7 Dec 01:13 IST |
| c3 | diagnose-failed-github-checks: Grade, benchmark, analyst pass, results page | DONE | three builder-c graders and one builder-c benchmark-and-page helper (Sonnet). Artifact page: not published (the generated page loads a script from cdn.sheetjs.com, which the Artifact page rules do not allow, and the page may not be altered); `review.html` is committed | `python -c "import json,os;d='docs/process/skill-evals/diagnose-failed-github-checks/iteration-1/';b=json.load(open(d+'benchmark.json'));s=b['run_summary'];print('runs', len(b['runs']), 'with_skill', s['with_skill']['pass_rate']['mean'], 'without_skill', s['without_skill']['pass_rate']['mean'], 'notes', len(b['notes']), 'review_bytes', os.path.getsize(d+'review.html'))"` -> runs 6 with_skill 0.42 without_skill 0.4667 notes 10 review_bytes 125251 | `docs/process/skill-evals/diagnose-failed-github-checks/iteration-1/benchmark.json` | verifier helper (Sonnet), 7 Dec 01:13 IST |
| c4 | diagnose-failed-github-checks: Revise and full re-run (iteration 2) | DONE | two builder revision helpers, twelve builder-c run helpers, six graders, two benchmark-and-page helpers (Sonnet). Iteration 2: 0.62 with, 0.47 without; a third iteration was used once (allowed): 1.00 with, 0.47 without as first graded (one statement was later regraded, see c6) | `python -c "import json,os;B=chr(124);r='docs/process/skill-evals/diagnose-failed-github-checks/';o=[];[o.append((i, json.load(open(r+i+'/benchmark.json'))['run_summary']['with_skill']['pass_rate']['mean'], json.load(open(r+i+'/benchmark.json'))['run_summary']['without_skill']['pass_rate']['mean'])) for i in ('iteration-2','iteration-3')];print('benchmarks', o, 'changes_rows', sum(1 for l in open(r+'CHANGES.md',encoding='utf-8') if l.startswith(B) and not set(l.strip()) <= set(B+'-: ')))"` -> benchmarks [('iteration-2', 0.62, 0.4667), ('iteration-3', 1.0, 0.4667)] changes_rows 25 | `docs/process/skill-evals/diagnose-failed-github-checks/iteration-2/benchmark.json`, `docs/process/skill-evals/diagnose-failed-github-checks/CHANGES.md` | verifier helper (Sonnet), 7 Dec 01:29 IST |
| c5 | diagnose-failed-github-checks: Haiku pass | DONE | three builder-c run helpers on Haiku (model id claude-haiku-5-5 in each transcript), a Sonnet grader, a Haiku copy helper. Haiku pass rate 1.00 (6/6, 7/7, 6/6); caveat: the domain run saw answer-key lines by accident and disclosed it. Noted in `iteration-3/benchmark.md` | `python -c "import json;s=json.load(open('docs/process/skill-evals/diagnose-failed-github-checks/haiku-pass/haiku-pass-summary.json'));print('haiku pass', sorted((k, v['passed'], v['total']) for k, v in s['cases'].items()), 'mean', s['mean_pass_rate'])"` -> haiku pass [('api-job-one-failing-test', 6, 6), ('domain-job-missing-module', 7, 7), ('frontend-job-playwright-with-noise', 6, 6)] mean 1.0 | `docs/process/skill-evals/diagnose-failed-github-checks/haiku-pass/haiku-pass-summary.json`, `docs/process/skill-evals/diagnose-failed-github-checks/haiku-pass/RUN-RECORD.md` | verifier helper (Sonnet), 7 Dec 01:34 and 01:36 IST (round 1 in `c5-c6-verify-round1.md`) |
| c6 | diagnose-failed-github-checks: Verdict against the bar | DONE | third-opinion grader (builder-c, Sonnet) for the one disputed statement; numbers from the final iteration (3). Bar MET: with skill 0.9444, without skill 0.4683, difference 0.4762 (bar 0.80 and 0.20). One statement was regraded from pass to fail by a majority of three (`iteration-3/regrade-api-statement-4.md`); before that the rate read 1.00 | `python -c "import json,glob;d='docs/process/skill-evals/diagnose-failed-github-checks/iteration-3/';b=json.load(open(d+'benchmark.json'))['run_summary'];r={c:[(lambda e:sum(1 for x in e if x['passed'] is True)/len(e))(json.load(open(f))['expectations']) for f in sorted(glob.glob(d+'*/'+c+'/grading.json'))] for c in ('with_skill','without_skill')};w=sum(r['with_skill'])/3;n=sum(r['without_skill'])/3;print('verdict numbers: with_skill', round(w,4), 'without_skill', round(n,4), 'difference', round(w-n,4), 'benchmark', b['with_skill']['pass_rate']['mean'], b['without_skill']['pass_rate']['mean'], 'bar met', w>=0.8-1e-9 and w-n>=0.2-1e-9)"` -> verdict numbers: with_skill 0.9444 without_skill 0.4683 difference 0.4762 benchmark 0.9433 0.4667 bar met True | `docs/process/skill-evals/diagnose-failed-github-checks/iteration-3/benchmark.json` | verifier helper (Sonnet), 7 Dec 01:34 and 01:36 IST (round 1 in `c5-c6-verify-round1.md`) |
| c7 | diagnose-failed-github-checks: Trigger test | DONE | builder helper (Sonnet) wrote the 20 requests and the record; the main session ran the loop (owner-questions Q6). Round 1 invalid (run settings, Q7); round 2 (3 at once, 120-second limit): held-out 6 of 8 (0.75) before, 7 of 8 (0.875) after; 250 calls. The score is a rough hint only (2 runs per request). BEFORE: Triages a red CI run on a branch or pull request before any fix or second run. It saves the failed job's log, groups the failures, classes each group (INFRA, STALE, REAL, FLAKY), searches for other members of the class, says whether a re-run could change the result and whether the local check could have caught it, then hands one class-level fix to the deliver skill. Use when a GitHub Actions run is red, before editing anything or starting another run. Ships nothing itself. AFTER (applied; three small wording changes from the tuned text, listed in `c7.txt`): Use this skill FIRST, before reading any log, running any gh command, proposing a fix or starting a re-run, whenever a remote CI result is red, meaning a GitHub Actions run, a job, or a check on a pull request or branch that failed. This repo's CI has its own required procedure (plain `gh run view` is refused in cloud sessions, a run costs up to 2 hours), so do not investigate a failed run by hand even when the request looks simple or names the run id, PR number, job or error. Covers every question about a failed remote run, such as why it failed, whether it is our code, the runner or set-up, an outdated test or a flaky one, which failed or retried Playwright results count, whether a re-run is worth it, why the local check missed it, and summarising a log too long to read. Diagnosis only; it changes and ships nothing. Not for tests failing only on the user's own machine, local tool runs such as ci_local.py, CI that is already green, speeding up slow workflows, or writing workflow files. | `python -c "import json;r=json.load(open('docs/process/skill-evals/diagnose-failed-github-checks/trigger-test/round-2/results.json'));h=r['history'];print('trigger test round 2: iterations', r['iterations_run'], 'held-out before', h[0]['test_passed'], 'of', r['test_size'], 'after', r['best_test_score'])"` -> trigger test round 2: iterations 3 held-out before 6 of 8 after 7/8 | `docs/process/skill-evals/diagnose-failed-github-checks/trigger-test/trigger-eval.json`, `docs/process/skill-evals/diagnose-failed-github-checks/trigger-test/round-2/results.json` | verifier helper (Sonnet), 7 Dec 01:44 IST |
| c8 | diagnose-failed-github-checks: Independent verification | DONE | main session (brief and the saved outputs of the four checks); the verification itself is the verifier's. Same rates (0.9444, 0.4683), two outputs read with no disagreement, self-test: PASS, PASS for the draft, validator line `Skill is valid!` | `python docs/process/skill-drafts/diagnose-failed-github-checks/scripts/group_failures.py --self-test` -> self-test: PASS | `docs/process/skill-evals/GC-SKILLS1-proofs/c8.txt` | verifier helper (Sonnet), 7 Dec 01:44 IST; built nothing in this stage |
| c9 | diagnose-failed-github-checks: Owner packet | DONE | builder-c helper (Sonnet), two rounds. Recommendation in the packet: approve, with the cautions stated first. Nothing was moved into `.claude/skills/` | `python -c "t=open('docs/process/skill-evals/diagnose-failed-github-checks/OWNER-PACKET.md',encoding='utf-8').read().split(chr(10));h=[i for i,l in enumerate(t) if l.startswith('## ')];e=[t[i] for n,i in enumerate(h) if not ''.join(t[i+1:(h[n+1] if n+1<len(h) else len(t))]).strip()];print('owner packet headings', len(h), 'empty', len(e), 'lines', len(t))"` -> owner packet headings 12 empty 0 lines 102 | `docs/process/skill-evals/diagnose-failed-github-checks/OWNER-PACKET.md` | verifier helper (Sonnet), 7 Dec 01:49 and 01:51 IST |
| l1 | run-live-market-test-day: Test cases from real dated cases | DONE | builder helper (Sonnet); a Haiku helper for the four corrections of round 2. Three planning cases from real records of 28 Nov and 2 Dec; the draft carries `disable-model-invocation: true` | `python scripts/process/workflow_scan.py --check-skills --require-evals run-live-market-test-day --drafts` -> PASS run-live-market-test-day: 3 cases | `docs/process/skill-evals/run-live-market-test-day/cases-and-statements.md` | verifier helper (Sonnet), 7 Dec 01:56 and 02:01 IST |
| l2 | run-live-market-test-day: Iteration 1 runs, with and without the skill | TODO |  |  |  |  |
| l3 | run-live-market-test-day: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| l4 | run-live-market-test-day: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| l5 | run-live-market-test-day: Haiku pass | TODO |  |  |  |  |
| l6 | run-live-market-test-day: Verdict against the bar | TODO |  |  |  |  |
| l7 | run-live-market-test-day: Trigger test (manual start only, so N/A) | TODO |  |  |  |  |
| l8 | run-live-market-test-day: Independent verification | TODO |  |  |  |  |
| l9 | run-live-market-test-day: Owner packet | TODO |  |  |  |  |
| d1 | fix-bug-and-all-similar-cases: Test cases from real dated cases | TODO |  |  |  |  |
| d2 | fix-bug-and-all-similar-cases: Iteration 1 runs, with and without the skill | TODO |  |  |  |  |
| d3 | fix-bug-and-all-similar-cases: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| d4 | fix-bug-and-all-similar-cases: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| d5 | fix-bug-and-all-similar-cases: Haiku pass | TODO |  |  |  |  |
| d6 | fix-bug-and-all-similar-cases: Verdict against the bar | TODO |  |  |  |  |
| d7 | fix-bug-and-all-similar-cases: Trigger test | TODO |  |  |  |  |
| d8 | fix-bug-and-all-similar-cases: Independent verification | TODO |  |  |  |  |
| d9 | fix-bug-and-all-similar-cases: Owner packet | TODO |  |  |  |  |
| u1 | audit-unmerged-branches: Write the draft, then test cases from real dated cases | TODO |  |  |  |  |
| u2 | audit-unmerged-branches: Iteration 1 runs, with and without the skill | TODO |  |  |  |  |
| u3 | audit-unmerged-branches: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| u4 | audit-unmerged-branches: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| u5 | audit-unmerged-branches: Haiku pass | TODO |  |  |  |  |
| u6 | audit-unmerged-branches: Verdict against the bar | TODO |  |  |  |  |
| u7 | audit-unmerged-branches: Trigger test | TODO |  |  |  |  |
| u8 | audit-unmerged-branches: Independent verification | TODO |  |  |  |  |
| u9 | audit-unmerged-branches: Owner packet | TODO |  |  |  |  |
| m1 | merge-parallel-session-branches: Write the draft, then test cases from real dated cases | TODO |  |  |  |  |
| m2 | merge-parallel-session-branches: Iteration 1 runs, with and without the skill | TODO |  |  |  |  |
| m3 | merge-parallel-session-branches: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| m4 | merge-parallel-session-branches: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| m5 | merge-parallel-session-branches: Haiku pass | TODO |  |  |  |  |
| m6 | merge-parallel-session-branches: Verdict against the bar | TODO |  |  |  |  |
| m7 | merge-parallel-session-branches: Trigger test (manual start only, so N/A) | TODO |  |  |  |  |
| m8 | merge-parallel-session-branches: Independent verification | TODO |  |  |  |  |
| m9 | merge-parallel-session-branches: Owner packet | TODO |  |  |  |  |
| h1 | write-session-handover: Write the draft, then test cases from real dated cases | TODO |  |  |  |  |
| h2 | write-session-handover: Iteration 1 runs, with and without the skill | TODO |  |  |  |  |
| h3 | write-session-handover: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| h4 | write-session-handover: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| h5 | write-session-handover: Haiku pass | TODO |  |  |  |  |
| h6 | write-session-handover: Verdict against the bar | TODO |  |  |  |  |
| h7 | write-session-handover: Trigger test | TODO |  |  |  |  |
| h8 | write-session-handover: Independent verification | TODO |  |  |  |  |
| h9 | write-session-handover: Owner packet | TODO |  |  |  |  |
| q1 | owner-decision: Working copy in the drafts folder, then test cases from real dated cases | TODO |  |  |  |  |
| q2 | owner-decision: Iteration 1 runs, with the new version and with the current live skill (old_skill) | TODO |  |  |  |  |
| q3 | owner-decision: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| q4 | owner-decision: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| q5 | owner-decision: Haiku pass | TODO |  |  |  |  |
| q6 | owner-decision: Verdict against the q bar | TODO |  |  |  |  |
| q7 | owner-decision: Trigger test | TODO |  |  |  |  |
| q8 | owner-decision: Independent verification | TODO |  |  |  |  |
| q9 | owner-decision: Owner packet | TODO |  |  |  |  |
| p1 | coordinate-parallel-sessions: Working copy in the drafts folder, then test cases from real dated cases | TODO |  |  |  |  |
| p2 | coordinate-parallel-sessions: Iteration 1 runs, with the new version and with the current live skill (old_skill) | TODO |  |  |  |  |
| p3 | coordinate-parallel-sessions: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| p4 | coordinate-parallel-sessions: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| p5 | coordinate-parallel-sessions: Haiku pass | TODO |  |  |  |  |
| p6 | coordinate-parallel-sessions: Verdict against the p bar | TODO |  |  |  |  |
| p7 | coordinate-parallel-sessions: Trigger test | TODO |  |  |  |  |
| p8 | coordinate-parallel-sessions: Independent verification | TODO |  |  |  |  |
| p9 | coordinate-parallel-sessions: Owner packet | TODO |  |  |  |  |
| s40 | Always-loaded text: the cuts named in D2 | TODO |  |  |  |  |
| s50 | File the five top hook-or-script fixes as issues | TODO |  |  |  |  |
| s51 | List kit-owned fixes for the owner | DONE | builder-c helper (Haiku), two rounds and one phrase fix (owner-questions Q5); file `docs/process/harvest-candidates-2026-12-07.md`, 6 items | `python -c "import re;B=chr(124);t=open('docs/process/harvest-candidates-2026-12-07.md',encoding='utf-8').read();print('harvest items', len(re.findall('(?m)^(?:[0-9]+[.]'+B+'['+B+'] *[0-9]+ *['+B+'])', t)), 'source files named', len(set(re.findall('docs/process/[A-Za-z0-9_./-]+', t))))"` -> harvest items 6 source files named 8 | `docs/process/skill-evals/GC-SKILLS1-proofs/s51.txt` | verifier helper (Sonnet), 7 Dec 01:27, 01:30 and 01:32 IST |
| s61 | Handover, friction log, reviewed-patterns list | TODO |  |  |  |  |
| s60 | Pre-push check, push, pull request, online checks, merge if D3 allows | TODO |  |  |  |  |

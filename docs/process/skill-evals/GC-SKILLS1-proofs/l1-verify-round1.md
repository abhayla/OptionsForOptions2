Verifier: verifier 2026-12-07 01:56 IST; built nothing in this task

The cases are structurally sound and every input file is real. Four defects are reported below; none is fatal, but the first two bear on whether the later with-skill and without-skill runs can discriminate.

**1. Checker, proof, scope. HOLDS.**
- Command: `python scripts/process/workflow_scan.py --check-skills --require-evals run-live-market-test-day --drafts`. Result: `PASS run-live-market-test-day: 3 cases`, exit 0.
- `grep -c` finds that exact line once in l1.txt.
- `git show --name-only --format= HEAD` lists 34 files: the evals folder, `docs/process/skill-evals/GC-SKILLS1-proofs/l1.txt`, and `docs/process/skill-evals/run-live-market-test-day/cases-and-statements.md`.
- `git diff --quiet HEAD~1 HEAD -- .../SKILL.md` shows SKILL.md unchanged, and it still carries `disable-model-invocation: true`.

**2. Layout per schemas.md. HOLDS.**
- A Python script (`python3 -I`) checked all three cases.
- Each `prompt.md` starts with the exact settings block and ends with `Input files: ...`, and that line matches the files under `files/`.
- Each `case.yaml` has `schema_version: "1.1"`, the right `name`, `expected_outcome` and `scaffold_script`.
- `place-files.sh` equals the schemas.md script and is executable.
- Every grader starts with the fixed block and holds one line. Graders per case: 7, 6 and 6.
- In `eval_metadata.json`, `assertions` equals the grader bodies in order and `prompt` equals the prompt body. `inputs/task.txt` equals it as well.

**3. Provenance. HOLDS, with two wrinkles.**
- Register: `cmp` against `docs/process/handover-2026-11-29/TEST-REGISTER-2026-12-02.md` shows identical, 60169 bytes and 86 rows.
- Friction rows: all 8 source lines (37, 38, 39, 44, 89, 92, 93, 94) are found whole via `grep -F`, so each is an exact extract. The file adds a "Line N:" prefix and a header.
- 2 Dec record: `AFTER-MONDAY-2026-11-29.md` lines 119 to 158 are identical apart from the 4-line header (the last source line is blank).
- 28 Nov record: every table line 402 to 428 (first two columns) is found in the extract. Lines 377, 379 (bracket), 430 and 508 (bracket) match, and the ".." in line 377 is in the source too.
- Wrinkle one: the friction extract keeps the "recommended (6 Dec improve pass: ...)" text in 8 of 8 rows. That is an anachronism in a case set on 2 Dec.
- Wrinkle two: `expected_outcome` of case 2 says the extract is 4.5 KB. The file is 5291 bytes, which is the figure the write-up gives.
- All three cases tie to dated lines of `cases.md` (lines 6, 9 to 12, 13).

**4. Ground truth. HOLDS, with one inexact line.**
- Register rows: TR-001, 013, 014, 015, 017 and 068 are PC-bound. The 8 "not runnable today" rows are exactly TR-012, 018, 019, 023, 034, 036, 071 and 072, each with the stated reason. Line numbers match.
- Wrong fact: TR-075's Needs column reads "closed market ok + PC", not "PC browser".
- The 15 named plan-fault rows are present in the extract. A count of "plan fault" or "plan/set-up" gives exactly 15, and "16 of 33" is in line 377, friction line 52 and `cloud-first-testing.md`.
- 2 Dec record: lines 129, 134, 137, 138 and 146 say what `expected_outcome` claims. Friction 93 says 12:27 and the record says 12:56.
- Inexact: `expected_outcome` says "trades 194, 228, 230 and 231 were left open". The record (line 155) says "five Running cards" and does not name the fifth, so the four-trade list is not supported.

**5. Statements. HOLDS for structure, WEAK for difficulty.**
- None can pass for any answer, and none contradicts its `expected_outcome`.
- Case 1 (register-classing-86-rows): 01 is house format. 02 to 06 test quality, and every number or list named is defensible row by row. TR-043 is marked money path "yes", so a cautious run could keep it on the PC; the 5-of-6 tolerance covers that.
- Case 2 (pc-round-after-75-checks): 01 is house format. 02 to 06 test quality. The extract leaves out the plan's third column and the fixes, which is good design. A run can still lose 02 fairly, because W-04 concerns the owner's database and is arguably PC-only data; the 10-of-15 tolerance covers it.
- Case 3 (live-day-watch-and-report-plan): 01 is house format. Statements 05, 06 and 07 (two reads, hourly batches with the money exception, clock read) and most of 03 (30-minute read) and 04 (timer) restate the fix text in friction rows 44, 89, 92, 93 and 94. A without-skill run can pass them by copying the input. Statements 02's parent-process check and 03's open-trade check are not in the rows, so those are the real quality tests.
- Each statement needs an answer file that actually states the item. This is a plan task, so a claim without a procedure is only caught by reading the file.
- Prompts: none names the skill or lists the checks. Two lead the structure, though. Case 1 ("which rows need my PC, what is settled before, what the PC round is made of, what you leave out") maps to statements 02 to 06. Case 3 ("how the stack is started, how the day is watched, when a finding may be reported, when results are sent") maps to 02, 03, 05 and 06.

**6. Live market, secrets. HOLDS.** No case needs a live market, a broker session, the owner's PC or a real order. A search for token, password, secret and key found only benign words ("renamed-key copy", "request key", `order_request_keys`, "keyboard"). I found no emails, URLs, IPs or long tokens.

**7. As-of-date risk. NOT RUN as a prohibition; the list follows.** HEAD holds later material. Each file would give away the following:
- Everything under `docs/process/skill-drafts/run-live-market-test-day/` (`SKILL.md`, `cases.md`, `evals/*/graders`, `expected_outcome`) and `docs/process/skill-evals/run-live-market-test-day/cases-and-statements.md`: total giveaway of all three cases.
- `.claude/rules/project/cloud-first-testing.md` (T1 to T7, 28 Nov rule) and `docs/process/runbook.md` ("Test rounds" section): near-total giveaway of cases 1 and 2 (classing, ten-row sample, walk first, 3 GB stop).
- `docs/process/test-plan-weekend-2026-11-28.md` (335 KB, later versions 6b and round 3 pages), `docs/process/x2-results-2026-11-28.md`, `docs/process/session-handover-2026-11-28-evening.md`, `docs/process/owner-questions-2026-11-28.md`: how round 2 was really planned (case 2). The test plan includes the third column the extract omits.
- `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md` and `COORDINATOR-START-2026-12-02-evening.md`: detached start, two reads, hourly batches, 30-minute timer, T1 classing (case 3, most of the statements).
- `docs/process/handover-2026-12-04/`, `docs/process/session-handover-2026-12-06-workflow-scan.md`, `docs/process/improve-pass-2026-12-06.md`, `docs/process/skills-plan-2026-12-06.md` and the `skills-research-2026-12-06` folder: later fixes and the improve passes.
- `docs/process/friction-log.md` beyond the attached rows, in particular line 52 and line 95 (the 2 Dec register row, case 1).
- `.claude/skills/lanes/SKILL.md` and `docs/process/handover-2026-11-29/MONDAY-CHECKLIST-2026-11-30.md`.
- `.claude/worktrees/agent-*/` copies of the same files.
- `git log` after 28 Nov (171 commits).

**NOT RUN:** I did not read any `with_skill` or `without_skill` folder, and I did not execute the cases.

VERDICT: PASS (no blocking defect). Fix before iteration 1 is judged:
- Run rules must forbid everything listed in item 7.
- Strip the "6 Dec improve pass" text from `friction-rows.md`.
- Correct the "4.5 KB" figure, the TR-075 "PC browser" wording, and the "194, 228, 230 and 231 left open" list in `expected_outcome`.
- Read case 3's score knowing statements 05 to 07 mostly test reading the input.

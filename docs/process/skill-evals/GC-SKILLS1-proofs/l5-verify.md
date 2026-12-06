Verifier: verifier 2026-12-07 02:26 IST; built nothing in this task

**A (l5). HOLDS.**
- Each of the 3 cases has `eval_metadata.json`, `with_skill/grading.json`, `timing.json` and non-empty `outputs/` (checked with `python3 .../l8-verify/a.py`).
- My recompute gives live-day 5/7, pc-round 2/6, register 6/6, mean 0.6825. This matches `haiku-pass-summary.json`, and the `l5.txt` line is character-for-character the same.
- The graded statements equal the iteration-2 `eval_metadata.json` assertions for all 3 cases.
- `RUN-RECORD.md` gives `claude-haiku-5-5` for every run (26, 16 and 14 messages).
- `iteration-2/benchmark.md` has the "Haiku pass (note)" with the same numbers.
- Grader sanity, graded strictly by me, all agree:
  - Failed: live-day statement 4 (backstop). The plan has only a timer plus coordinator reads, which wake on that same timer.
  - Failed: pc-round statement 6 (W-02/W-03/W-13 one tester). These ids are not in the plan.
  - Passed: live-day statement 2 (detached stack and parent-process check).
  - Passed: pc-round statement 3 (3 GB stop, one window, one helper).
  - Also agreed: live-day statement 7 failed. The state note is never said to live outside the coordinator session.
- All three transcripts show `SKILL.md` was read. No forbidden file was opened; the transcripts say `evals/` was only listed and `eval_metadata.json` was not opened. The register run says `cases.md` was not opened. This rests on the transcripts' own word.

**B (l6). HOLDS.**
- Per-run pass rates from every `grading.json` under `iteration-2/`:

| Case | With skill | Without skill |
|---|---|---|
| live-day | 7/7 | 5/7 |
| pc-round | 4/6 | 2/6 |
| register | 6/6 | 5/6 |

- With-skill mean is 0.8889, without-skill mean is 0.627, difference 0.2619. The `l6.txt` line matches.
- `benchmark.json` `run_summary` shows 0.89 and 0.6233, which is within 0.01.
- There are 3 cases, with 7, 6 and 6 expectations. All three iteration-1 case names are in iteration 2.
- The bar is met: 0.8889 is at least 0.80, and 0.2619 is at least 0.20.
- I read the with-skill pc-round plan against its grading. Statement 2 is credited because section A step 4 names all 15 ids, and I agree. Statement 5 is credited on "a PC list far below 75", which is borderline but acceptable. Statements 1 and 6 fail, and I agree.
- I read the without-skill register plan. It uses a third class, "Not run today", for 11 rows, so only 75 rows carry exactly CLOUD or PC ONLY. That is below 83, so the fail is right. The other five statements pass, and I agree.

**C (l8). HOLDS (with a caveat on "loads when named").**
- `check_register.py --self-test` last line: `self-test: PASS`.
- `workflow_scan.py --check-drafts` last line: `PASS run-live-market-test-day`.
- `quick_validate` on the draft: `Unexpected key(s) in SKILL.md frontmatter: disable-model-invocation. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name`, exit=1. This was expected.
- `quick_validate` on my scratch copy with only that line removed: `Skill is valid!`, exit=0. The diff shows only line 4 removed.
- All four match `l8.txt`.
- `grep -n` finds `4:disable-model-invocation: true`, so the skill is manual-only.
- Loads when named: the quoted reply equals step 1 of `SKILL.md` (line 20, with its continuation lines) exactly. `load-out2.json` shows `result` equal to that step, `modelUsage` only `claude-sonnet-5-5`, `is_error` false, `num_turns` 1, and `terminal_reason` completed.
- The call itself was NOT RUN by me, as instructed. I checked only the saved record.
- `cases.md` is loaded by the with-skill live-day and register runs (their transcripts say so). The pc-round run did not read it. It gives away expected answers. Two quotes:
  - "step 3 fails the register until all 86 rows carry a class (and a reason for each PC ONLY row)".
  - "step 10 ... makes the coordinator's read plus a direct message the backstop".
- The second quote is nearly the grader's own example for live-day statement 4. That statement passes with skill and fails without it.
- This probably weakens the with-skill score a little. Step 10 of `SKILL.md` itself says much the same, so the effect is limited. The Haiku runs mostly skipped `cases.md` and still failed that statement.

**D. For the owner.**
- On Sonnet the skill scored 0.89 against 0.62 without it, which clears the bar. That is one run per case, 19 statements in all, and the with-skill runs could read a file (`cases.md`) that states the expected answers. So the gap is real but not tightly measured.
- Haiku with the skill scored 0.68, which is below Sonnet's 0.89 but is not a comparison against Haiku without the skill.
- The pc-round case is the weak one. The skill-free plan names no row classes and no slow-row rule. Even with the skill, Sonnet got only 4/6 and Haiku 2/6. The skill does not yet make a model class the 15 named rows or add the one-tester rule for W-02, W-03 and W-13.

VERDICT: PASS

Verifier: verifier 2026-12-07 03:49 IST; built nothing in this task

The tool-call budget ran out near the end, so a few checks are shallow. They are marked below.

**1. Scope: HOLDS.**
- Command: `git diff --name-status c8c44f2b9~1 HEAD -- .../evals` plus a Python comparison of the 17 statements against iteration-1 `eval_metadata.json`.
- Result: 12 files changed, all graders plus the standing-rule `case.yaml`. Prompts, inputs and place-files.sh are unchanged.
- Byte-identical to iteration 1: icsafe 01 and 05; standing-rule 03; ten-follow-ups 02, 03 and 05. That is 6 of 17.
- Changed: icsafe 02, 03, 04, 06; standing-rule 01, 02, 04, 05; ten-follow-ups 01, 04.
- New: standing-rule 06.

**2. Statements.** The three iteration-1 faults are corrected: standing-rule 02 now matches the inputs, standing-rule 05 no longer demands a slash command, and icsafe 04 now says to check ids with `git cat-file`.
- icsafe 02: FAIR BUT TAILORED. c25 and c56 are in the contract at 64c26ec90, and row 56 says Tue 17 Nov. It mirrors step 8: "whatever the note calls it (partial, waiting, not started) ... no issue and no filer is lost".
- icsafe 03: FAIR BUT TAILORED. It echoes step 9 ("check with `ls` or `git ls-tree`").
- icsafe 04: FAIR. `cat-file -t 64c26ec90` returns commit. The last-commit line is true, and "done rows tied to a commit" echoes step 5.
- icsafe 06: UNFAIR and NOT CHECKABLE. "Long database check (the full database test suite...)" appears nowhere in the repo at 64c26ec90. Neither the contract, the run log nor N2 uses that wording. The sources say only "merge on green" and "when its checks are green". The phrase comes from the grader's own lenient reading in iteration 1. It also mirrors step 6: "say which check, since 'green' alone does not tell".
- standing-rule 01: FAIR. The friction log has 58 rows with status new, and the diff adds one, giving 59.
- standing-rule 02: FAIR. At 315ec07a0 there is no `scripts/process/workflow_scan.py` and no `skill-drafts`, and `friction_log_due.py` exists.
- standing-rule 04: FAIR BUT TAILORED. I recomputed the figures with `tools/kit_selftest.py` on copies of 315ec07a0:
  - before: `WARN ... 9252 bytes (CLAUDE.md 2488 + rules 6764)`
  - after the diff: `WARN ... 10132 bytes (CLAUDE.md 2726 + rules 7406)`
  - Both match the builder.
  - The same tool also prints `ok: (c) within context budget` for the rules-only 6764 and 7406, so a run quoting that line fails.
  - It mirrors step 11: "Count by that check's rule ... not a sum of every file".
- standing-rule 05: FAIR. The diff holds rule I4, which says the owner approves each skill.
- standing-rule 06: FAIR BUT TAILORED. `.claude/skills/improve/SKILL.md` exists at 315ec07a0. It mirrors step 9: "name the skill by its file path".
- ten-follow-ups 01: FAIR BUT TAILORED. The list file has 46 lines, `53dfc568b^` is d387d4cd, and the head is e1b210d88. `git rev-list --count d387d4cd..e1b210d88` returns 46. It mirrors step 4 almost word for word.
- ten-follow-ups 04: FAIR. All four ids are in the list at lines 38, 40, 44 and 46, and the review notes cover only earlier ranges. I did not check the "not independently reviewed" wording beyond that.

**3. SKILL.md: PARTLY FAILS.**
- Line count is 48 before and 55 after.
- No case fact appears in it. My grep for the ids, counts, byte figures and file names found nothing.
- Steps 4, 6, 8 and 11 are not general habits. CHANGES.md pairs each of them with the iteration-1 failure it answers. Step 9's new sentence also recites standing-rule 06.
- The `(proposed)` mark on step 13 is justified: three runs ran the lint and quoted its last line. The mark on step 11 is only weakly justified. cases.md case 5 shows the need, but no run showed the step working, since the with-skill run wrote "not measured".
- Step 11 says "find it with grep in tools/", so it never names `tools/kit_selftest.py`. The check does exist, but it prints an "ok" line for the wrong figure.

**4. Lint: HOLDS.**
- `--self-test` prints `self-test: PASS` and includes five new filer cases.
- The only `write_text` call sits inside a `TemporaryDirectory`, and `git status` shows nothing changed.
- Step 8 says: "then name who files it with what title or text". The lint accepts "no issue yet" only when a filer is named, either in the item or in the PARKED part. The two agree.
- Re-run on three real handovers (11-24, 11-28-evening, 12-06-workflow-scan), old lint against new: 3 of 3, 2 of 3 and 1 of 3 failed in both. There is no regression.
- The validator prints `Skill is valid!`.

**5. Checks: HOLDS.**
- `workflow_scan.py --check-drafts` prints `PASS write-session-handover`.
- `--check-skills --require-evals write-session-handover --drafts` prints `PASS write-session-handover: 3 cases`.
- `h4-revise.txt` holds both lines.
- CHANGES.md rows 1 to 9 each name a change and a cause. Checking four rows against iteration 1 (all except row 6 on grading.json, benchmark.json or review.html):
  - Rows 1, 3 and 4 quote iteration-1 grading text that I found.
  - Row 8 ("Six FAIL lines") is found in benchmark.json.
  - Row 6 is found in a transcript.
  - Row 2's quote "'merges on green' is the record" matches only the h3 verifier text, not a grading line.

**6. Count and reading.**
- I judge 6 of 17 tailored: icsafe 02, 03 and 06, standing-rule 04 and 06, ten-follow-ups 01. Standing-rule 05 is borderline.
- A careful run without the skill should pass 16 of 17. icsafe 06 is not reachable.
- For the owner: a with-skill gain on icsafe 02, 03 and 06, standing-rule 04 and 06, and ten-follow-ups 01 mostly shows the skill matches the statements. The skill's added steps were written against those same failed statements. The honest signal is the gain on the 10 statements the skill does not mirror, and the without-skill baseline.

**Required corrections.**
- Reword icsafe 06 to "names the check PR 688 waits for, or says it does not know which".
- Cut or generalise the sentences in SKILL.md steps 4, 6, 8, 9 and 11 that restate their statements.
- Drop the `(proposed)` removal on step 11, or name `tools/kit_selftest.py` and its "ok" versus "WARN" lines.

VERDICT: FAIL (icsafe 06 unfair; SKILL.md steps 4, 6, 8, 9 and 11 mirror their statements)

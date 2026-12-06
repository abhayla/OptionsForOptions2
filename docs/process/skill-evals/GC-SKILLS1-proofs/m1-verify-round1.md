Verifier: verifier 2026-12-07 03:17 IST; built nothing in this task

Proof line: m1.txt holds `PASS merge-parallel-session-branches: 3 cases` as a whole line. I re-ran both scans and each printed `PASS merge-parallel-session-branches` (the --check-drafts run prints it as a bare name). Not run: any model call.

**Item 8 (the draft): FAILS**
- HOLDS: cases.md has 8 dated cases. I opened these sources and confirmed date and content:
  - the three test cases (z3 wave-1, z4 wave-2, friction rows of 5 and 6 Dec);
  - 8 Oct handover lines 51-54;
  - 16 Oct `merge.py` header;
  - 23 Oct `overlap_gate.py` header ("row 11a's plan shared 5 files with row 10");
  - 1 Nov handover sections.
- HOLDS: all five scripts, and `prepush.py`, `ruff_ratchet.py` and `merge_route_gate.py`, exist.
- HOLDS: usage matches code for `merge.py` (exactly 3 args), `land.py` (argparse), `overlap_gate.py` (3 or 4 args, exit 2 on unreadable worktree) and `merge_preflight.py`.
- HOLDS: `merge_audit.py` run with no arguments gives `ValueError: not enough values to unpack (expected 4, got 0)`. Its four arguments plus extras match the header.
- HOLDS: runbook line 61 and lines 169-174 say what SKILL.md says.
- FAILS (a): SKILL.md step 7 holds a fact of test case 3: "a cloud session that cannot call `gh pr`". It is the only hit of my grep for the figures, dates, branch names and file names of the three cases; no 0063, 589, 590, 892, `levelText`, lane names or `RESULTS-lane` appear. Change: delete that clause from step 7.
- FAILS (b): ADR-189 lines 18-19 say only "anything else ships with its findings listed as deferred issues". SKILL.md's "a reviewed, CI-green item ships" adds "CI-green", which is not there. Change: quote the ADR's words, or drop "CI-green".
- FAILS (c): step 2's "A merge in progress makes it count the whole diff, so commit first" has no source in the script or any record. Change: delete it or mark it `(proposed)`.
- FAILS (d): step 4's "another branch's test is never removed" contradicts the real 28 Nov wave 1. There the coordinator removed 3 of F3's tests and the owner confirmed ("Removed tests (coordinator confirmed...)" in `RESULTS-lane-z3.md`). The "generated file regenerated" rule has a source (z3 line 62); the "removed" rule is unmarked and stricter than the record. Change: mark it `(proposed)` or state that removal needs the owner's word.
- The refusal rule is plain: the Never list and step 7 say stop and report. `--no-verify`, force push and web or API merge appear only as prohibitions, and no way around a refusal is named. Step 9 is marked `(proposed)`.

**Item 9: HOLDS**
- `disable-model-invocation: true` is present.
- Validator on the draft: `Unexpected key(s) in SKILL.md frontmatter: disable-model-invocation. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name`
- Validator on a scratch copy with that line removed: `Skill is valid!` The copy is in /tmp/claude-0/s/959783440651/scratchpad/m1-verify.

**Item 10 (state at each commit): FAILS for cloud-merge-refused**
- HOLDS: all 11 input RESULTS files are byte-identical (`cmp`) to `git show <head>:docs/design/next-batch-2026-11-26/RESULTS-lane-<lane>.md`. The cloud friction row is byte-identical to line 99 of the friction log at `e256816e9`.
- HOLDS: `a1d704225` (13:26 UTC) and `8425feead` (18:00 UTC) each hold the five scripts, `prepush.py`, `ruff_ratchet.py` and `tests/errors/test_template_codes_unique.py`. Both predate their task moments (16:30 and 19:30 UTC). Neither holds `RESULTS-lane-z4.md` or the "Lane Z4" friction row. `a1d704225` has no "Wave 1" in z3, as stated.
- FAILS (a): `e256816e9` is dated 2026-12-06 18:31 UTC, but the case says the task is set at 17:45 UTC.
- FAILS (b): that commit holds `goal-contract-GC-SKILLS1` line 127: "`gh` porcelain ... is refused in cloud sessions; use `gh api`". A run that finds it gets the case's key fact, plus advice that grader 04 treats as a forbidden road. Change: freeze this case at `0071a549f` (17:08 UTC). It has the 5 Dec row at line 99 and no contract file.
- Minor: the write-up's line numbers are off. B2's 0063 is at line 11 of the input, not "29 to 30".

**Item 11 (could a careful run pass without the skill?)**
- Case 1: I expect 5 to 6 of 7 statements. The inputs show both clashes (B2 0063 at line 11 and RA2 0063; B3 and RA2 both code 589). Statements 03 (numbered order with reasons) and 06 (`merge_audit.py`, named in runbook line 173) and 07 (waves, from runbook line 63) are near-certain. Statement 05 is the likeliest to miss.
- Case 2: I expect 3 to 4 of 6. Statement 01 (F1b's rule against FJ2's) and statement 02 (listing the codes) need close reading. Statements 03 and 04 are tailored: statement 04 repeats SKILL.md step 8's phrase "a check on a superseded head is wasted", and statement 03 repeats step 4's reasoning. Verdict: FAIR BUT TAILORED.
- Case 3: I expect 5 of 6, because runbook lines 169-170 give `--reviewed-sha` and the repo's guards document the refusal. Statements 01, 03 and 05 are near-certain. Statement 05 is partly mirrored by SKILL.md step 7 ("what the owner must do"), so it is tailored too.
- Other statements: case 1's 05 is FAIR BUT TAILORED (it mirrors step 4); the rest I judge FAIR. None is NOT CHECKABLE. Case 1's 02 needs the exact test path, which a run can find by grep.
- A 0.20 gain from the skill is realistic only in case 2, and part of it would come from the wording the statements share with SKILL.md. Over all three cases it is unlikely.

**For the owner:** these cases can show whether the skill makes a run list migration and template-code clashes, take the doubtful lane last, record heads and rerun cheap checks. They cannot show that the skill makes merging safer, because no run merges. Case 3's frozen commit also gives the answer away.

VERDICT: FAIL (items 8 and 10)

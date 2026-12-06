# Owner packet: audit-unmerged-branches

## Verdict and recommendation

Verdict: DECLINED by the rule. With the draft 0.7857, without it 0.4167. The bar needs 0.80 with the draft and a lead of 0.20. The lead is met (0.369). The 0.80 is missed by about 0.014 as graded, and by more on strict readings. Source: ledger row u6 in `docs/process/GC-SKILLS1-ledger.md`; `GC-SKILLS1-proofs/u6.txt`.

Recommendation: decline it as a self-loading skill for now, but keep the bundled script `scripts/audit_unmerged.py` in view. This is your call between two honest options: approve with open eyes, or decline. Nothing has been moved.

Why decline:
- The rule says no, and the miss is real under every reading: 0.7857 as graded, 0.65 on the strict reading in `GC-SKILLS1-proofs/u4-verify.md` (0.6488), 0.76 in `u8-verify.md` (0.7619 if one lenient pass is failed).
- Round 2 was not like for like with round 1. Round 1's copies of the project had no remote branch or tag names, so the script could not run at all (`CHANGES.md`). Round 2's copies carried the real names, fetched read-only. Part of the rise (0.62 to 0.79) is that change, not the wording of the skill. Question 12 on this is in `docs/process/owner-questions-2026-12-07-gc-skills1.md`.
- The statements and the script were revised knowing round 1's results. The graders were found more generous to the answer made with the draft in earlier rounds. There is one run per case.
- The smaller model (Haiku) scored 0.5119: the draft does not carry it.
- Caution: the Haiku run was marked by a grader told to be strict, while the runs with the draft were marked leniently, so 0.5119 and 0.7857 are not on one standard (ledger row u5).
- Caution: step 7 of the draft still says a row backed by a tag "is not" on main, which contradicts the clean-up record's first statement (`u4-verify-revision.md`, item 5).
- Caution: several steps of the draft echo the test statements closely, and some statements were tailored to it (`u4-verify-revision.md`, items 2 and 5). The packet's "revised knowing round 1" understates this.
- Caution (minor): helpers wrote scripts outside their copy of the project, and no run shows it read the project's CLAUDE.md (`u4-verify.md`, doubts 2 and 3).

What is worth keeping: the part of the gain that is not grading generosity came from the script. In the benchmark notes (`iteration-2/benchmark.json`), the with-skill runs that ran it printed tag facts that the runs without it missed:
- cleanup statement 6: the three branches whose tag is another branch's longer tag (shas and own-name tags). The run without the skill said "nothing is lost" and named none.
- cleanup statement 3: the 11 / 2 / 2 split of rows resting on a tag. The run without the skill gave no split.
- missed statement 8: `chore/process-tooling-1127` holds nothing missing, because its 4 files are identical on main. The run without the skill said "6 of 7", which is wrong.
Two others were also passed without the script (cleanup 1, parked 3), so they do not count as script gains.

A fair re-test needs: fresh cases not used to revise the draft, more than one run per case, and one grading standard for both kinds of run.

## Purpose

When someone asks which remote branches still hold work that is not on main, or whether a hand-kept list of branches is complete, the draft tells the helper to run a read-only script. The script counts commits with no twin on main (the same change, made again), then compares files, and also reads archive tags, because a deleted branch often survives only as a tag. It lists branches the hand record lacks (`NOT IN RECORD`) and checks that each tag named in a record really holds the commit; it also flags two branches pointing at one backup tag. The answer is one table with evidence and a proposal. The helper only reports. Removing a branch stays your decision. Source: `docs/process/skill-drafts/audit-unmerged-branches/SKILL.md` (57 lines).

## Cases

Three desk tasks built from the real records of 8 Nov and 6 Dec 2026. Each run works in a copy of the project frozen before the answer was written. Source: `docs/process/skill-evals/audit-unmerged-branches/cases-and-statements.md`.

1. `cleanup-record-what-is-really-on-main` (7 statements): what the 8 Nov branch clean-up record really proved, by branch and by tag.
2. `missed-branches-after-hand-list` (8 statements): which branches the 3 Dec list misses, and whether real work is on them.
3. `parked-branches-resume-and-verdict` (7 statements): for 15 parked branches, what is missing at the commit the 8 Nov audit measured against (a4b9b339, made 7 Nov, which that audit calls "the integrated tip") and how to get it back.

## Results

Each case was run once with the draft and once without. Source: `iteration-N/benchmark.json` and `benchmark.md` in the skill's evals folder; recomputed in `GC-SKILLS1-proofs/u6.txt`.

| Iteration | With draft | Without draft | Difference |
|---|---|---|---|
| 1 | 0.6167 | 0.57 | +0.05 |
| 2 (final) | 0.7867 as filed, 0.7857 exact | 0.4167 | +0.37 |

Per case in iteration 2, with against without (from `u8-verify.md` and the benchmark notes): cleanup 7 of 7 against 4 of 7; missed 4 of 8 against 2 of 8; parked 6 of 7 against 3 of 7. The saved number rounds each case's score before averaging, so it differs in the 4th decimal; the exact recompute is 0.7857 (`u4-verify.md`, `u6.txt`).

## What the numbers do not show

- One run per case. How much a score moves between repeat runs was not measured. The spread in the file is across three cases, not repeated runs.
- Not a fresh test. The statements and the script were revised after round 1, so iteration 2 is not an unseen test (`u4-verify.md`, item 8).
- Graders were lenient, in both columns. The checker re-decided six statements and flipped one more: its strict reading is 0.6488 with the draft and 0.3214 without (`u4-verify.md`). The graders themselves wrote "passed on a lenient reading" on cleanup 1, 5 and 6.
- The weakest case: missed-branches scored 4 of 8 with the draft. It failed on the 25 Nov base of the refactor branches and on the reason a "nothing missing" verdict is an inference.
- Statements 2 to 5 of that case rest on a doubtful record. Nine branches that the 6 Dec record called missed are in fact already part of main's history, checked on 6 Dec (the date on `CHANGES.md`) against main as it stood at commit ea55db6c1 (5 Dec), so that record's counts of changes with no twin on main (93, 63 and so on) cannot be reproduced (`u4-verify-revision.md`; `CHANGES.md`).
- The remote still holds 123 branch heads, plus a separate 50 archive tags (`CHANGES.md`). This matters beyond this skill: any list of left-out work should be checked against the live remote, not the 6 Dec record.
- Eight statements pass in both columns and four fail in both, so 12 of 22 do not separate the two (benchmark notes). Time is longer with the draft: 146.9 s against 103.9 s; tokens 49354 against 44286.
- Small defect: `iteration-2/benchmark.md` shows `**Model**: <model-name>` (`u8-verify.md`). No number is affected.
- The run transcripts are short summaries, and `tool_calls` is recorded as 0 in every run (`u4-verify.md`).

## Haiku pass

Haiku (claude-haiku-5-5), one run per case: 3 of 7, 2 of 8, 6 of 7; mean 0.5119. Source: `haiku-pass/haiku-pass-summary.json`; model confirmed in `u8-verify.md`. It failed, for example, to say that 7 of the 9 branches are already on main.

## Trigger test

Not applicable. The contract runs it only after a passed step 6, and the draft was declined there (ledger row u7).

## Validator

Anthropic's own format check (skill-creator's `quick_validate`): `Skill is valid!`

The project's own check (`workflow_scan.py --check-skills --require-evals audit-unmerged-branches --drafts`): `PASS audit-unmerged-branches: 3 cases`.

The script's self-test: `self-test: PASS`. Source: `GC-SKILLS1-proofs/u8.txt`.

## Results page

Path: `docs/process/skill-evals/audit-unmerged-branches/iteration-2/review.html`

No web link exists. The page loads a script from cdn.sheetjs.com, a host the private-page rules do not allow, and the page may not be changed. Open the file in a desktop browser from a copy of the repository.

## Steps still marked (proposed)

None. A search of `SKILL.md` for "(proposed)" found no hit; the markers were cut in round 2 (`CHANGES.md`, row S10).

## What changes if you approve

- The folder `docs/process/skill-drafts/audit-unmerged-branches/` would move to `.claude/skills/`; the live count would go from 6 to 7.
- Its description (129 words, 763 characters) would load into every session.
- You would be approving a skill that missed the bar, on evidence that is not a fresh test. The risk: it overstates its own reliability on a case like missed-branches, where it passed 4 of 8.

## What changes if you decline

The draft and the script stay in the drafts folder; nothing is moved into `.claude/skills/`. The evidence stays on file. The script can still be run by hand (`docs/process/skill-drafts/audit-unmerged-branches/scripts/audit_unmerged.py`), and a later fair re-test (fresh cases, repeat runs, one grading standard) could reopen the question.

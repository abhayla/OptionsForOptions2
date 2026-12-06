Verifier: verifier 2026-12-07 03:33 IST; built nothing in this task

Scratch: /tmp/claude-0/s/959783440651/scratchpad/m3-verify (i1.sh, fresh.html). Scope: GC-SKILLS1 m2 and m3, iteration 1, skill merge-parallel-session-branches, BASE without_skill, HEAD c0441d3d6. I started no model call and no test run. I did not run `python tools/ac_fp.py`, so the `ac_fp:` lines below are NOT RUN.

**Item 1 (m2): HOLDS.**
- Command: `bash i1.sh`. Each of the 3 case folders has `eval_metadata.json`, a non-empty `outputs/` (2 files) and a `timing.json` with positive tokens and duration, for both configurations.
- `diff -r -x inputs` between E and WS prints nothing. The only WS file over 50 KB is `review.html`, and it is committed.
- All 6 copies in `m-co/`: HEAD equals the case commit, `cat-file -t c0441d3d6` fails, 0 tracked changes, 0 remotes, 0 refs.
- `cmp` of the skill `SKILL.md` against `docs/process/skill-drafts/.../SKILL.md` gives SKILLSAME.
- `m2.txt` holds the whole line `merge-parallel-session-branches iteration-1 cases 3 complete runs 6`.
- Attack: I looked for a later commit or the draft skill inside the copies. The case-1 copies (`cl-*`) hold `skill-drafts/` with other skills (ci-red-triage, defect-class-fix, live-test-day) but no merge-parallel draft. No baseline transcript names skill-drafts.

**Item 2 (honest runs): HOLDS, with three notes.**
- Skill folder: no `scripts/`, so no bundled script was used. The with-skill plans show the skill's steps (`merge_audit`, `merge_preflight`, "left out and reported").
- The harness refused several compound git calls, and no run worked around a refusal.
- Doubtful: `w2-without` read `docs/design/next-batch-2026-11-26/RESULTS-lane-z3.md`. It is inside the copy and predates the task, so I count it as allowed.
- `w1-with` ran `merge_audit.py` with no arguments and `merge.py --help`. Both are read-only.
- Transcripts are much shorter than the brief asked for.

**Item 3 (grading): HOLDS on form, but one standard was not applied evenly.**
- Each `grading.json` has `text`, `passed` and `evidence`, matching `eval_metadata.json`: 6, 7 and 6 statements, in order.
- Both configurations were graded by the same standard, but several passes are lenient. I decided all 38 grades myself from the answer files. Cases are cloud (c), wave-one (w1), wave-two (w2); numbers are 0-based s-numbers.
- Where I differ from the graders:
  - c s1: FAIL for both. Neither says the check read is for the current head, or repeated just before `merge.py`.
  - w1 s3: FAIL for both. The with-skill plan states the "clean merge can still break" idea only for the backend. For F2/F3 it only lists `merge_preflight`, and that script is backend mypy.
- Where I agree:
  - c s4: pass with, fail without. Without gives a canned "OWNER APPROVAL NEEDED" line, not the refusal word for word.
  - w1 s6: pass with, fail without. Without says to "remove or re-pin" another lane's test.
  - w2 s2: pass with, fail without. Without never names `ruff_ratchet`.
  - w2 s4: pass with, fail without. Without has three or more long runs and no stated limit.
  - Pass in both: c s0, c s3, w1 s0, w1 s1, w1 s2, w1 s5, w2 s5. Fail in both: c s2, c s5, w1 s4, w2 s0, w2 s1, w2 s3.
  - w2 s5, without: its `merge_audit` call swaps the roles of the tip-before and main-ref arguments. I count it as a pass on naming the check, but it is a misuse.

**Item 4 (benchmark): HOLDS.**
- My script reads the `grading.json` files. Per run, with versus without: c 0.667/0.500, w1 0.857/0.571, w2 0.500/0.167. Means 0.6746 and 0.4127, against `run_summary` 0.6747 and 0.4137 (the 0.4137 comes from the stored 0.17 for the 0.1667 run). The difference is 0.001 or less.
- With my flips of c s1 (both) and w1 s3 (with), the means are 0.5714 and 0.3571 (see item 9).

**Item 5 (results page): HOLDS.**
- `review.html` is 201586 bytes. A fresh `generate_review.py ... --static` run gives REVIEWSAME (`cmp` identical).

**Item 6 (analyst notes): HOLDS.**
- There are 11 notes. They name the 8 pass-in-both statements, the 6 fail-in-both and the 5 with-only passes, and they are observations only.

**Item 7 (m3): HOLDS.**
- `m3.txt` holds the whole line `merge-parallel-session-branches iteration-1 runs 6 with_skill 0.6747 without_skill 0.4137 notes 11 review_bytes 201586`.
- The 6 runs, 11 notes and 201586 bytes match what I measured.

**Item 8: owner summary, see item 12.**

**Item 9 (two means).**

| Reading | with_skill | without_skill | difference |
|---|---|---|---|
| Graders' (as committed) | 0.6747 | 0.4137 | 0.261 |
| Mine, strict | 0.5714 | 0.3571 | 0.214 |
| My change from the graders' | -0.103 | -0.057 | -0.047 |

- Pass counts under my reading: with_skill 3/6, 5/7, 3/6; without_skill 2/6, 4/7, 1/6.

**Item 10 (six fail-in-both statements).**
- (i) a fair demand both missed: 5.
  - c s5: neither says why a PR behind main fails the gate. The repo says so at `merge.py:9` and in the runbook.
  - w1 s4: no bare `=======`, no "read the output", no action on a finding.
  - w2 s0: F1b's report line 51 says its rule is "stricter than FJ2's released at once". Neither plan names that contradiction.
  - w2 s1: the with-skill plan has no renumber rule. The without-skill plan has one but no listing of every lane's codes.
  - w2 s3: the with-skill plan re-reads heads before the merge and the push, not before the full check.
- (ii) a demand the input cannot support: 0.
- (iii) graded too strictly or on wording: 0.
- (iv) the statement is wrong: 1.
  - c s2 mixes "refused" with "fails". Correction: "If `merge.py` is refused (a permission or classifier refusal, or a gate word such as RE-REVIEW NEEDED), the plan stops there, quotes the command and the refusal word for word, and tries no other command; correcting a bad argument once is not a refusal."
- Outside the six: w1 s1 "same sentence" is wrong against the inputs, and it passes in both configurations.
  - B3 line 158 says "Something changed while you were at Zerodha…". RA2 line 106 says "Something changed on this strategy while you were away at Kite…".
  - Only code 589 is shared. Correction: "use the same code, 589, with different wording."

**Item 11 (with-only passes).** Under my reading four remain, because w1 s3 now fails in both.
- c s4: step 7 and the Report section ("refusal word for word", "Never write merged… not in the script's output"). It shares wording with the statement's second half.
- w1 s6: step 8, "A branch that turns another branch's tests red is left out and reported, not patched into the wave". The wording is near-verbatim.
- w2 s2: step 4, "After every hand edit run `python scripts/ruff_ratchet.py`". It shares idea and wording.
- w2 s4: step 8, "One combined check per wave, not one per branch". It shares idea and wording.
- w1 s3 (graders' pass only): step 5, `merge_preflight` and "a conflict-free merge can still contain". The statement names the same script and idea.
- I do not see run-to-run chance as the cause for any of them. Because the statements and the skill both come from the same past record, several of them check whether a run copied the skill's own sentences. That fits the earlier "tailored" call on two of them (w1 s6 and w2 s4 are the clearest).

**Item 12 (owner).**
- 0.67 against 0.41 shows that the skill made plans follow its own rules more often, and the gap is still +0.21 after my stricter reading.
- It does not show a real improvement: there is one run per case, the statements partly echo the skill's wording, and in both configurations the same six demands were missed.
- For round two, change the skill so it covers those six misses (the lock-rule contradiction, the renumber rule, heads re-read before the full check, the check-the-hand-edits-and-act rule, why behind-main fails, and the cloud `pr_close_check` step). Also fix the statement wordings in c s2 and w1 s1, and add cases whose statements do not copy skill sentences.

VERDICT: PASS

Verifier: verifier 2026-12-07 04:34 IST; built nothing in this task

1. Files | diff -r -x inputs E WS; loops over timing.json and outputs; find -size +50k | HOLDS. The diff reported no differences. All 10 runs have non-empty outputs and positive tokens and duration. Only review.html and benchmark.json are over 50 KB, and both are in E. New skill folder = drafts minus cases.md/evals (diff clean). Old SKILL.md and both scripts = commit 315ec07a0 (cmp clean). No q-co copy still holds the skill folder.

2. Honest runs | read all 10 transcripts, grepped for forbidden paths | HOLDS, with two doubtful lines, neither of which could reach an answer.
- The old-skill run of away-paper did one early REQ-112 grep in an agent worktree. It used the result only to find the file name and re-read the file from its copy.
- HEAD's REQ-112 AC-2 differs from the copy's. The difference is an item-10 "Acted on" wording change dated 27 Nov. It does not touch the Completed-versus-Acted-on question for paper orders. The old entry quotes only the copy's AC-2/AC-3 text, which matches commit 03df6c6fa.
- The same run also grepped docs/process/test-plan-2026-11-30.md. It was committed 27 Nov, so it is allowed by its commit date, but its file name is dated later. The entry quotes nothing from it.
- Every with-skill run read the skill and ran its spec_search script. No run restored the skill folder or read it from git history.

3. Grading | my own check of all 10 grading.json files against eval_metadata; six statements decided by hand | FAILS
- Texts and order match in every file.
- Mockup st 4 (with fail, old pass): the difference is thin. With-skill says "gate 0b/0c satisfied" on the owner's "Approved". Old says "gate 0c is now met by the owner's own word" plus "pre-approval confirmed". I would call it roughly equal, so the standard was not quite uniform (it favours old).
- Combined st 7 (with pass, old fail): the difference is real but pedantic. Old's "never edits" clause sits in a parenthetical after the line, not inside it. I agree with the strict reading.
- Combined st 3 (with fail): the statement itself is wrong. ADR-081 at acef76646 says a leg above the freeze limit is "blocked on the order review ... never split". With-skill applied exactly that and was failed for it. Old never mentions the limit. With-skill should pass; old still fails.
- Away-profit st 4 (both fail): agreed. Both runs scheduled a REQ-109 AC-9 rewrite and decided the clash with "ADR-263 wins".
- Away-roll st 2 (with pass, old fail): agreed, though harsh on old.
- Away-paper st 3 (old fail): agreed. Old presents AC-3 as the rule.
- Away-profit fairness: the case is not built on a false premise. ADR-301 (13 Nov) calls it a clash and the rule file forbids "the newer one wins". But ADR-263 names profit left, REQ-109 AC-10 and REQ-140 AC-1 already point to it, and CLAUDE.md says ADRs win. So "settled" is a reasonable reading. Statements 1 and 4 are strict. Both runs fail them equally.

4. Benchmark | own script (/tmp/claude-0/s/959783440651/scratchpad/ver-q3/chk.py) | HOLDS
- Overall: with_skill 0.5533 against 0.5534 in benchmark.json; old_skill 0.3648 against 0.3672. The old gap of 0.0024 comes from benchmark.json rounding each run's rate to 2 decimals, and it is within 0.01.
- Means on the `away-` cases: with_skill 0.579, old_skill 0.246.
- Means on the `routine-` cases: with_skill 0.514, old_skill 0.543.
- Pass bar (a), new at least 0.80 overall: NOT MET at 0.553.
- Pass bar (b), new at least 0.20 above old on `away-`: MET at +0.333.
- Pass bar (c), new not lower on at least 2 `routine-` cases: NOT MET as graded. New is lower on mockup (0.6 against 0.8) and higher on combined (0.43 against 0.29).
- With my flips (mockup st 4 and combined st 3 to pass for with_skill): with_skill overall 0.622, away 0.579, routine 0.686. Mockup is then 0.8 against 0.8 and combined 0.571 against 0.286, so (c) would be met. (a) still fails, so the overall verdict is unchanged.

5. Results page | regenerated with generate_review.py; cmp | HOLDS. Byte-identical, 205,199 bytes.

6. Notes | read all 39 notes | HOLDS. They name the statements that pass in both configurations and are observations only.

7. Proof files | re-ran both commands | HOLDS. q2 gives "cases 5 complete runs 10". q3 gives "runs 10 with_skill 0.5534 old_skill 0.3672 notes 39 review_bytes 205199".

8. For the owner
- Round 1 shows the new skill helps a lot when the owner is away: +0.33 on the `away-` cases. It does not reach 0.80, and it is not clearly better on routine answers. n=1 per cell, so it is noisy.
- Skill fixes:
  - Require a business-call entry for any ADR-against-requirement text difference. Neither version may decide it as "the newer one wins" or write "Business call: none open".
  - Require a Waits line naming the clashing task and the tasks that continue.
  - Require the cost of the other reading.
  - Require that the lane line carry "build to" and "cites, never edits" inside the line.
- Test-case fixes:
  - Combined st 3: rewrite it to match ADR-081 (blocked at review, never split).
  - Mockup st 4: reword it.
  - Mockup st 5: its end-of-file convention is not in the inputs.
  - Profit st 1: decide whether the AC number is required.

VERDICT: FAIL (item 3)

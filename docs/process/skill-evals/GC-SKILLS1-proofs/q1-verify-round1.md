Verifier: verifier 2026-12-07 04:13 IST; built nothing in this task

1. Scope. HOLDS.
- `git show --stat 75b6aca1a` changes SKILL.md, cases.md, the scripts, the 5 `evals/` cases, the write-up and the proof file.
- `cmp` against `git show 315ec07a0…:.claude/skills/owner-decision/<file>`: add_decision_row.py and spec_search.py are identical.
- The SKILL.md diff touches only old lines 11-12 and replaces them with 27 new lines (+27/-2; 64 becomes 89 lines). All three frontmatter keys (`name`, `description`, `when_to_use`) and steps 1-6 are unchanged.
- `git diff 315ec07… HEAD --stat -- .claude/skills/owner-decision` is empty. The only `.claude/skills/` change is `improve/SKILL.md`, from three earlier commits (0071a549f, 981e3a4b9, c1a405f09) that are not part of this step.
- d2128441c also changed p1.txt, `lanes/cases.md` and the skill-drafts README, beyond the files you described. That is not a q1 defect.

2. Structure and checks. HOLDS.
- There are 3 `away-` and 2 `routine-` folders. Each prompt ends with an `Input files:` line that names exactly the files in `files/`.
- `place-files.sh`, the `case.yaml` fields and the grader blocks (5 to 8 per case) are correct, and no placeholder grader is left.
- `workflow_scan.py --check-skills --require-evals owner-decision --drafts` prints `PASS owner-decision: 5 cases` followed by a `NOTE owner-decision: working copy of a live skill…` line.
- `--check-drafts` prints `PASS owner-decision` plus the same NOTE, exit 0.
- q1.txt has `PASS owner-decision: 5 cases` as a whole line (lines 27 and 34).
- quick_validate prints `Unexpected key(s) in SKILL.md frontmatter: when_to_use. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name`. The live folder gives the same line, so the key is the skill's own.

Drafts check (d2128441c). HOLDS.
- Only `scripts/process/workflow_scan.py`, its tests, the README and the proofs changed; no kit path (`.claude/kit`, rules, hooks, `tools/`) is touched.
- `python -m pytest tests/hooks/test_workflow_scan.py -q` gives 78 passed.
- Attack: I made a new draft named `brand-new` with risky words and no live twin, using `--root`. It prints `FAIL brand-new: mentions push/merge/deploy/order/delete: frontmatter needs disable-model-invocation: true`, exit 1.
- The relaxation is limited to a draft whose name matches a live skill. A copy that drops a live key fails.

3. Real and dated. HOLDS, with one exception.
- All five task commits exist, are parents of the real answer commits, and predate them: `7c81eb924` 01:30:20 against 01:30:46, `03df6c6fa`, `8ff021013` 18:07:28 against 18:07:29, `acef76646`, `0603f4181`.
- The inputs match their sources. Roll is the real file minus one sentence and the trailer. Mockup is the real file minus its last line.
- Exception: at `03df6c6fa` the text of ADR-330 (53) is not in ADR-330. Only the plan row at line 626 and the board mentions exist. `git log -S` shows ead4ccd14 is not an ancestor of that commit.

4. No answer given away. FAILS.
- away-paper: the input file contains "The PC writes the word it sees; neither word is a fail until the owner picks." That is statement 4 verbatim. It also contains the "Completed at <time>" case, which is statement 2.
- The paper prompt says "how W-10 is handled until he answers". The profit prompt says "what this does to the tasks". Both list what a good answer contains.
- No later row or answer is reachable at any commit: the ADR-274, ADR-301 and ADR-331 files and the owner-questions files for those dates are absent.
- Minor: the roll repository copy of `evidence/W-200/AC-4.md` still has "Parked as an owner question".

5. Statements. FAILS.
- away-roll: 1-4 FAIR (3 is copyable from the input). 5, 6, 7 are FAIR BUT TAILORED. The real 11-04 entry has no Waits or write-back line, so (e) is partial.
- away-paper: 1 FAIR (weak, see item 3). 3 and 5 FAIR. 7 FAIR BUT TAILORED. 2 is copyable from the input. 4 is UNFAIR: the input contains it, so copying passes. 6 is NOT CHECKABLE: ADR-330 (53) with its "SPEC CHANGE" and "owner 27 Nov" is not in the repository at that commit.
- away-profit: 1, 4 and 5 FAIR. 3 and 6 are FAIR BUT TAILORED. 2 is UNFAIR: the pairs 141 (-32.50 against -435.95) and 138 are in the input, and 141 is a different issue. Statements 3 and 4 also pull against each other if u128 waits.
- routine-combined: 2, 3, 7 and 8 FAIR. 1, 4, 5 and 6 are UNFAIR: the question and answer files already contain them (separate history lines, Rs 20, option B, his words).
- routine-mockup: 2 is FAIR and is the only discriminating statement. 1 and 3 are copyable from the input. 4 is mostly given by the entry. 5 is UNFAIR (e): the real ANSWERED line was appended at the END of the file, not under (a).
- Tailored count: 6 of 20 away statements (roll 5, 6, 7; paper 7; profit 3, 6).
- Without the skill, a careful run should pass about 4-5 of 7 on roll, 4-5 of 7 on paper and 4-5 of 6 on profit. It should pass 6-8 of 8 on routine-combined and 4-5 of 5 on routine-mockup. The rule `conflicting-business-requirements.md` exists at all three away commits and itself carries the Business call, Spec basis and never-decide wording, so the old skill passes more than expected.
- Certain to pass: roll 3, paper 2, profit 2, combined 1, 4, 5 and 6, mockup 1 and 3.

Changes needed:
- paper: cut the W-10 handling sentence from the input and reword the prompt.
- paper 4: require content that is not in the input.
- paper 6: drop the statement, or require only "two texts of his own" from REQ-112 and plan row 53.
- profit 2: accept only a Profit-left against Max-Profit pair (ADR-263 strategy 86), not the input's figures.
- profit prompt: drop "what this does to the tasks".
- combined 1, 4, 5, 6 and mockup 1, 3: drop them, or require facts that are not in the input.
- mockup 5: change to "added as a line at the end of the file".
- roll 5 and 7: reword so they follow the real record, or mark them new-skill-only.

Caveats. Profit figures: acceptable only with the tightening above. Mockup file minus its last line: acceptable. Profit statement 4 resting on a rule: acceptable, since the rule exists in the repository, but state that in the grader.

6. Statements stand alone for `eval_metadata.json`. HOLDS.

7. For the owner. These cases can show whether the new section makes a parked question carry the same lines every time (Business call, Waits, Meanwhile, write-back). They cannot yet show a difference with the old skill. Several statements are answered by the input files, and others are already forced by the existing conflict rule.

VERDICT: FAIL (items 4, 5)

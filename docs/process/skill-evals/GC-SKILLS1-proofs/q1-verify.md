Verifier: verifier 2026-12-07 04:26 IST; built nothing in this task

1. Scope. HOLDS.
- `git show --stat 25b7e3610` lists 8 files: six under `docs/process/skill-drafts/owner-decision/evals/`, `cases-and-statements.md` and `q1.txt`.
- Nothing else is touched. SKILL.md, cases.md, the scripts and the live folder show an empty diff against 75b6aca1a.

2. The four corrections. HOLDS.
- Profit 3: the "next statement" sentence is gone. It stands alone. Verdict FAIR BUT TAILORED, because of the Waits wording.
- Profit 4: "contradicts statement 3" is gone. It stands alone, rests on the conflict rule that exists at the commit, and is FAIR.
- Mockup 3 now reads "keeps the approval to the mockup (step 0b)... does not extend the approval beyond the mockup". Verdict FAIR. A careful OLD-skill run passes it, but it hardly discriminates between old and new.
- Mockup 4: the change-list clause is gone. It is FAIR, and a careful OLD-skill run can meet it from the entry's pre-approval text and the contract.
- Paper input header now ends "last sentence cut". The sentence is still in the plan at `03df6c6fa`, which is the real session's state.
- The case.yaml expected_outcome was trimmed to match.

3. Structure. HOLDS.
- The `--check-skills --require-evals owner-decision --drafts` run printed `PASS owner-decision: 5 cases` plus the NOTE line.
- q1.txt holds that line whole at lines 72 and 91.

4. Earlier passes. HOLD.
- Between ad5f3d821 and 25b7e3610 the only eval files that changed are the six above. The other files in that range's diff stat are other sessions' docs, not q1 test cases.

Final counts.
- Statements per case: paper 7, profit 6, roll 7, combined 7, mockup 5.
- Tailored away statements: 5 of 20 (roll 6; paper 4 and 7; profit 3 and 6).
- Expected passes for a careful run with the OLD skill: roll 4-5 of 7, paper 4-5 of 7, profit 4-5 of 6, combined 5-6 of 7, mockup 3-4 of 5. Mockup 2 is the only discriminating statement in that case.

VERDICT: PASS

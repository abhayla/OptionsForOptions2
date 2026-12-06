Verifier: verifier 2026-12-07 02:50 IST; built nothing in this task

1. Scope. HOLDS.
- Claim: only graders and case.yaml changed under evals/. Command: `git show --stat 631d6edff`. Result: evals/ touches 2 case.yaml, closed grader 01, new graders 04 and 08. No prompt.md, files/, place-files.sh or script change. The SKILL.md diff touches no frontmatter line.
- Claim: all other statements are byte-identical. Command: my script in the scratchpad compares each grader body with `iteration-1/<case>/eval_metadata.json` assertions[i]. Result: closed 02-07 IDENTICAL, new 01-03 and 05-07 IDENTICAL, all 7 spot IDENTICAL. DIFFERENT only for closed 01, new 04 and new 08 (new, no iteration-1 counterpart).

2. The three statements.
- closed 01: FAIR BUT TAILORED.
  - The old claim "applied only in the outcome service" was false. `git grep -n price_at 6b74b3848 -- backend` gives chain_push.py:438 (`price_at if state.closed`) and index_push.py:73. Functions `_closed_output_label` (service.py:397), `chain_answer` and `_row` exist at that commit.
  - leg_picker.py:307 `at=quote.timestamp` is real, but the drawer banner already applies the rule at leg_picker.py:427 (`label_time(... q.price_at)`). So "drawer reads raw" is only half true; it is not load-bearing for pass.
  - It is about the result, strict and checkable. The sentence "one file that applies it, one that bypasses it" echoes new SKILL step 4.
- new 04: FAIR BUT TAILORED.
  - REQ-077 AC-9 at 3d23abece reads "...labelled \"From your prices - no live data\"". REQ-049 AC-5 is "Live market data disconnected. Last updated...".
  - Caveat: 0a1e2eb15 shows FROM_ENTRIES after a drop also shows AC-5's message, so "AC-5 is not the FROM_ENTRIES label" is slightly over-stated.
  - "a table the fix fills" appears in the revised SKILL step 6 ("a table the fix will fill") and was not in the old SKILL.md. That is shared wording.
- new 08: FAIR.
  - strategy-live.spec.ts:113 and :176 expect data-state `not-connected`. live-strategies.spec.ts:111-112 expect state NOT_CONNECTED.
  - 6bac88cf5 changed readers and tests; 0a1e2eb15 changed the e2e specs.
  - It shares no wording with SKILL.md. It is about the result, strict and checkable.

3. SKILL.md.
- (a) HOLDS. Grepping for file names, line numbers, state names (FROM_ENTRIES, NOT_CONNECTED), REQ and ADR ids, dates and counts found none. Generic words (reader, route) only.
- (b) The steps are mostly general habits, but several are written in the test's own words.
  - Steps 1, 3, 4, 9, 10 and 11 are general.
  - Step 2 (run the nearest tests, "say what it exercises and what it never reaches") shadows spot 02: "says why that green result does not cover this failure".
  - Step 6 ("a clock that moves during the slow step"; "one parametrised case each") shadows spot 05: "a clock that advances during the slow read ... covers all four routes".
  - Step 7 ("whether it follows from that path with no code of its own or needs its own edit") shadows closed 05: "which of the seven surfaces then follow with no code of their own and which still need an edit". This is near-verbatim.
  - Step 8 ("list the recorded fixtures under tests/fixtures/") shadows spot 06 and closed 06. The preamble ("open the line and read it") shadows new 02 and closed 06.
  - CHANGES.md rows 1, 3, 5, 6, 7 and 8 each name the failed statement they answer.
- (c) HOLDS. Frontmatter is unchanged (name and description lines are not in the diff).
- (d) HOLDS. Step 1 reads `python <this skill folder>/scripts/find_similar_findings.py`, run from the repo root.
- (e) 55 lines before, 61 after (`git show 631d6edff~1:...SKILL.md | wc -l`).

4. Scripts. HOLDS.
- `find_similar_findings.py --self-test` printed `self-test: PASS`.
- `workflow_scan.py --check-drafts` printed `PASS fix-bug-and-all-similar-cases`.
- The `--check-skills --require-evals ... --drafts` run printed `PASS fix-bug-and-all-similar-cases: 3 cases`.
- d4-revise.txt holds all three lines. Working tree is clean.

5. CHANGES.md. HOLDS.
- Rows 1, 2, 3, 5 and 6 are quoted from iteration-1 benchmark.json grading evidence, and I found the quoted strings there. Example: "no run of tests_app/test_execute_health_clock", "10 branch sites in 8 files", "covers only the approaches route".
- Row 9 (closed 1 named FeedState.health()) matches the benchmark text.
- Rows 10 and 11 match d3-verify.md lines 13-14.

6. For the owner.
- The skill was revised after seeing which statements failed, and several steps repeat those statements' wording. A better second-round with-skill score therefore partly shows the skill learned the test, not that it helps on new defects.
- Read the gain with caution. The without-skill score on the same statements is the fairer yardstick.
- Statements that still tell you something real: closed 05, 06 and 07, new 02, 05 and 08, and spot 02, 05 and 06. They demand outcomes, such as real files read, class members covered and the existing test run, that a careful person would also produce.
- A fresh case the skill was not edited for would be the real proof.

Required changes: none for UNFAIR. Suggested: reword SKILL step 6 ("a table the fix will fill") and step 7 away from the statement phrasing, and drop "a clock that moves during the slow step" or label it as an example.

VERDICT: PASS

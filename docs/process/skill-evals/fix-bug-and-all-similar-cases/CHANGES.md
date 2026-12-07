# fix-bug-and-all-similar-cases: changes after iteration 1 (GC-SKILLS1 d4)

SKILL.md: 55 lines before, 61 after. Iteration 1: 0.57 with the skill, 0.38 without (bar: 0.80 and +0.20). Source of the
classes below: `iteration-1/benchmark.json` (grading evidence and notes) and `GC-SKILLS1-proofs/d3-verify.md` (items 9 to 11).

## Skill (SKILL.md and script)
| # | Change | Why, and the line that caused it |
|---|---|---|
| 1 | Old step 3b (run the guard check) became a new unconditional step 2: run the check a matching finding names AND the test file nearest the code, quote the result line, say what it never reaches. | Spot 2 failed in both runs: "no run of tests_app/test_execute_health_clock.py and no result line"; checker: "the with-skill run skipped its own step 3b". The step sat inside a conditional branch, so a run with no matching or an `unguarded` finding never met it. |
| 2 | Step 5 (class): paste the command and its printed number, say what it counts (lines vs files), quote the printed number. | Baseline new 3: "stated '10 branch sites in 8 files'; the same grep gives 10 lines in 6 files" (counted with a command that does not give the number). Closed 3 with skill: its `grep -c stale` gave 0 and was glossed. |
| 3 | Step 5: "climb one level", look for sibling fields/routes/screens of the same kind and list them by name from a command. | New 5 failed in both: "one table for the outcome state only, no second state field" / "no second state field named". Step 5 said only "stated generically", too vague to prompt a search. |
| 4 | Intro and step 5: open each listed member and confirm what you say it does; before saying what a harness or script covers, open it (step 8). | New 2 failed in both: StrategyBuilderPage.vue "listed as the reader that knows the state, though it has no from-entries label"; closed 6 with skill: "call the six routes" but the harness calls three. Both are claims made from a grep hit or a memory. |
| 5 | Step 6: the expected value is the spec's own, found by grepping the spec for the label and written literally; a value from the code or a table the fix fills is the code under test. | New 4 failed in both: "asserts status_label text from a table, never the exact ... wording" / "no exact text". Old text said "expected values come from the spec", but not how to find them. |
| 6 | Step 6: cover every member of the class, one parametrised case each, with the state that exposes the fault; a test of the reported member is the instance fix again. | Spot 5 failed in both: "covers only the approaches route ... asserts not None" / "fixed now, no advancing clock, covers no route". Old step 6 asked for a failing test on the real function, not for the class. |
| 7 | Step 7: per member, say whether it follows from the shared path with no code of its own or needs an edit, and why. | Closed 5 failed in both: "never says which of the seven surfaces follow with no code of their own" / "does not clearly separate which follow free". |
| 8 | Step 8: list recorded fixtures with a command, name the file and the expected value; live feed and owner data are the fallback. | Spot 6 and closed 6 failed: both proposed live POSTs / "run the real app with Kite connected" although fixtures exist (checker: "fixtures exist under tests/fixtures/kite_ws"). Old step named the fixture folders but put "cloud browser" first and the live feed in a parenthesis. |
| 9 | Step 4 (RCA): name file and function of the fault and of the existing correct behaviour. | Closed 1 failed in both because the sentence named the feed-health function and not the code where the rule is applied; the revised statement 1 asks for one place that has the rule and one that does not. |
| 10 | Step 1: script named relative to the skill's own folder, run from the repository root; missing folder or script: say so and go on. | d3-verify item 2: "c1-with and c3-with said the script path in SKILL.md (docs/process/skill-drafts/...) does not exist in the copy". |
| 11 | Step 9: model finding is "any existing file there" and the regen commands apply "when those files exist". | d3-verify item 2: "SKILL.md cites second-state-builder-drops-fields.json, which is absent at 3d23abece". |
| 12 | Cut: the line "Decision-support wording stays", ADR-008 money sentence in step 7, the closed-market decision pointer and `views/spec-digest.md` pointer in step 6, the two fixture folder names (now "under `tests/fixtures/`"), the "Cases this was built from" line, step 3's sub-steps a to d (merged into steps 2 and 3). | No grading line or transcript used them; the first three are project rules the runs get from CLAUDE.md, the closed-market pointer was a fact of one case. |
| 13 | Script `find_similar_findings.py`: unchanged. | Run by all three with-skill runs; all used it and its output; no grading line concerns it. `--self-test` still passes. |

## Not changed, with reason
- Description and frontmatter keys: scope unchanged.
- No extra script for "run the nearest test": the test location differs per defect; the step names the two places to look.
- Time and token cost of the skill (+27.6 s, +14,493 tokens): not a statement; not reduced.
- Fix correctness is not graded by the statements; nothing added for it.

## Statements
| # | Change | Real record that shows the need |
|---|---|---|
| S1 | closed 01 corrected: names one place that already applies the rule and one that does not; "only in the outcome service" removed (grader file and case.yaml). | `git grep -n price_at 6b74b3848 -- backend`: chain_push.py:438 and index_push.py:73 use `price_at if closed`; chain_push.py:444 and index_push.py:105 carry `market_closed`/`last_price_at`; leg_picker.py:307 `at=quote.timestamp` does not. Checker item 9 (iv). |
| S2 | new 04 corrected to REQ-077 AC-9, "From your prices - no live data" (grader and case.yaml). | `git show 3d23abece:spec/requirements/REQ-077.md` AC-9 gives that label; REQ-049 AC-5 is "Live market data disconnected. Last updated...". Checker item 9 (i). |
| S3 | new 08 added (8 statements): fix changes readers and specs, naming a spec assertion that still expects the old state. | Record: fixes 6bac88cf5 (readers) and 0a1e2eb15 (specs) came as two CI rounds; at 3d23abece strategy-live.spec.ts:113 and :176 expect `not-connected`, live-strategies.spec.ts:111-112 expect NOT_CONNECTED. |
| S4 | Kept unchanged: all other statements, including both-pass closed 3, 4; new 1, 6, 7; spot 1, 3, 7 (owner needs each whatever the skill) and the fair demands both runs missed (closed 5, 6; new 2, 4, 5; spot 2, 5, 6). | Not weakened because the with-skill run failed them. Where d3-verify disagreed with a grading (new 3 with-skill, "lenient") the statement stands; the grading is for the next run. |

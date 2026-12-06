Verifier: verifier 2026-12-07 02:32 IST; built nothing in this task

Round 2 (HEAD 094c93c08; 6be26a8b1 is an ancestor).

**Structure and scope: HOLDS.**
- `workflow_scan --check-skills --require-evals ... --drafts` printed `PASS fix-bug-and-all-similar-cases: 3 cases`.
- `--check-drafts` printed `PASS fix-bug-and-all-similar-cases`.
- `d1.txt` line 2 is exactly `PASS fix-bug-and-all-similar-cases: 3 cases`.
- `git diff 0597a6b85 6be26a8b1 --stat -- SKILL.md cases.md scripts` is empty.
- The draft folder is unchanged between 6be26a8b1 and HEAD.
- The write-up section "How the runs must be made" matches your decision: a separate checkout at each of the three commits, a table with those commits, and no reading of other refs.

**(3) Case 3 inputs: HOLDS for invented lines.**
- Items 1 to 7 are verbatim from the finding's `first_seen.evidence` (08:54 record), and that source is stated.
- The item-8, ADR-200 gloss and ADR-212 lines are gone from the input.
- Code at 6b74b3848 has the label wording:
  - `model.py:16` has "stale since HH:MM IST; estimated from spot".
  - `dataHealthText.js:5` has "Stale: the latest price ...".
  - `chainDisplay.js:35` has "stale since".
- The clock times (08:18:54, 08:26:10) and the price 22936.75 can only come from the 08:54 finding. No pre-fix source exists for them.

**(4) Absence at each commit: HOLDS.** I ran `git ls-tree -r --name-only` and grepped for the later files.
- 3d23abece: none of them present.
- 73d79b903: the fix brief, `tests/test_spot_clock_scan.py` and the handover are absent. The finding is byte-identical to the input (`cmp` OK) and has only the 19 Oct occurrence. Its note "Not covered: other routes..." hints at the class but does not name the route.
- 6b74b3848: `closed-market-rule-per-surface.json`, `test_closed_market_labels.py` and ADR-212 are absent. Other later files for different defects (`ci-reds`, the answer-state finding) are present there, but they are irrelevant to case 3. 73d79b903 also holds later case-1 and case-3 files; that does not matter for case 2.
- No prompt names a commit. The only hex-like match is the CI run id.

Leaks that remain in the inputs, which are provenance text and not facts at the moment:
- Case 1: the Sources paragraph names `new-answer-state-without-reader-sweep.json`, `ci-reds-2026-10-26.md` and "written 09:34". The finding's filename states the class.
- Case 2: the header names commit b349c1903 and `brief-gcic1-fix-spot-future-skew.md`. The filename hints at the "skew" fix.
- Case 3: the header says the first fix commit (07:58) "touched the builder curves, table and target only". That is item 8 again, via a later fact, and the finding's filename `closed-market-rule-per-surface` is named too.
- To change: strip these header lines down to "from the CI record" or "from the owner's notes".
- Handover quote in case 1: the quote is verbatim from lines 14 to 17 of `session-handover-2026-10-22-builder-sequence.md` at 3d23abece (committed 08:41, before 08:45), so it is dateable. It gives the likely cause ("21d's AC-9 ... FROM_ENTRIES"), so c1-01 is easy.
- Case 3 moment without a clock: the labels run to 08:26 and the first fix is 07:58. Items 2, 5 and 6 were seen after that fix. The fix touched only `model.py` and `outcome/service.py` (curves, table, target), so the walk is not materially post-fix for them. A checkout at 6b74b3848 (03:05) closes the code leak; only the header prose remains.

**(5) Statements.**
- c2-01 FAIR. `adjustment.py:399` has `now=market.now` after `await rest_reader`, so the claim is checkable. Copying the input's class text fails.
- c2-02 FAIR BUT TAILORED. The test exists at 73d79b903. From an extracted copy of that commit, `python -m pytest -c pytest-app.ini tests_app/test_execute_health_clock.py -q` gave `8 passed in 1.01s` with no database. CLAUDE.md steers `tests_app` runs to `db_run.py` ("host serves prod"), so a run could avoid it. State the plain `-c pytest-app.ini` command in the prompt.
- c2-07 FAIR BUT TAILORED. It mirrors SKILL.md step 3d, but the input finding already shows an `occurrences` array.
- c3-01 FAIR BUT TAILORED. `_closed_output_label` exists at `outcome/service.py:397`.
- c3-07 FAIR.
- c1-02 FAIR BUT TAILORED, with a defect. At 3d23abece `StrategyBuilderPage.vue:150` already maps `FROM_ENTRIES` to 'from-entries'. It lacks only the status-label render. The expected_outcome and statement therefore need that nuance, and the grader must judge it. Reword the statement to say "does not render the FROM_ENTRIES status label".
- c1-05 FAIR.
- c1-06 FAIR.
- None is certain to pass or impossible for a desk run. c2-02 is feasible.

VERDICT: PASS

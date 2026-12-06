Verifier: verifier 2026-12-07 04:28 IST; built nothing in this task

1. Scope | `git show --stat --format= --name-only daf807536` | Exactly 5 files: CLAUDE.md, improve-proactively.md, runbook.md, s40.txt, s40-moves.md. No kit, hook, agent, tools or skills path. Cuts 4, 5 and 6 were not made: CLAUDE.md still has the repeated-workflows line, the model-routing rule and Read-first items 4 and 5. | HOLDS

2. Nothing dropped | Full diff, `cat` of `.claude/skills/improve/SKILL.md`, `sed` of runbook lines 95 and 176, and `pr_close_check.py` lines 1 to 40. Greps run by reading those files directly, not by re-running the builder's grep commands. | Every removed clause has a home that says the same or more:
- I1 thresholds (second time, wait over 10 minutes, third manual step, workaround, owner had to ask) are at SKILL.md lines 13 to 17.
- "A skill by default" and "stronger remedy when one exists" are at SKILL.md line 25 (the "default is a skill" sentence) and line 26 ("stronger kind above it").
- "The owner approves each skill" is at SKILL.md line 43 and is still in CLAUDE.md ("the owner approves each").
- "Live or in the past record": SKILL.md line 18 holds only "past record". The new I4 says "seen a third time" with no restriction, so live cases are still covered. Nothing is lost, but "live" is no longer named.
- `Fixes #N`: runbook line 176 carries the same wording, and pr_close_check.py enforces it. `pytest tests/test_pr_close_check.py` passes.
- The three commands, including "one file only (host serves prod)", are now on runbook line 95. That line also points to "App layer and database", a heading that exists (runbook line 184).
- I1 now sends the reader to the skill for the thresholds. The skill is loaded only on demand, so the thresholds are no longer always in context. This is the move the owner approved in D2 and no meaning is lost.
- No removed text is without a home. Minor: `docs/process/goal-contract-builder-sequence-2026-10-22.md` line 149 still cites CLAUDE.md "Commands". It is a dated historical file and is not wrong in effect. | HOLDS

3. Structure | Read the files | The rule file still starts with `# Scope: global (this project)`. It keeps the owner's quote, I1 to I4 each on one line, and the Counter line. CLAUDE.md item 4 still reads "How to build, test, brief, merge: `docs/process/runbook.md`". | HOLDS

4. Numbers | `python tools/kit_selftest.py .`, `git show daf807536~1:CLAUDE.md | wc -c`, `wc -c` on the rule files | The BUDGET line is "9029 bytes (CLAUDE.md 2224 + rules 6805) over the 8192 cap", the same as the "after" line in s40.txt.
- Before: CLAUDE.md was 2603. The four global rules were spec-first 2083, run-discipline 2637, evidence-and-proof 1317 and improve-proactively 997, which add up to 7034. The total was 9637, so the "before" line matches.
- Saving: 379 from CLAUDE.md plus 229 from the rule, 608 in total.
- The total is NOT under the cap. It is still 837 over (9029 minus 8192).
- Why 608 and not 891: the plan's 545 for cut 1 was wrong. The I1 and I4 text together was only 230 + 261 = 491 bytes, so 545 could never be saved, and the builder removed 229 (997 down to 768). Meaning was not given up to get a smaller number. The skill really does hold the removed detail. The plan's figure was simply overestimated. | HOLDS

5. Proof | s40.txt, `python tools/kit_selftest.py .`, `python -m pytest tests/test_pr_close_check.py -q`, `python tools/check_control_bytes.py .` | s40.txt holds `s40 moves rows 12 cuts ['1', '2', '3']`. I did not re-run that python one-liner. The s40-moves.md table has 12 rows and they match what I read. kit_selftest ends "all checks passed" with exit 0; its only warning is the BUDGET line, and the graph lint line shows "3 errors, 0 notes" without failing. pytest gives 39 passed. check_control_bytes gives "ok (6602 tracked files)". | HOLDS

NOT RUN: I did not re-run the builder's per-row grep commands. I confirmed each file:line by reading the files directly. The scratch folder was created but holds only /tmp/claude-0/s/959783440651/scratchpad/ver-s40/selftest.txt.

VERDICT: PASS

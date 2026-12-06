---
name: defect-class-fix
description: Carries a found defect from root cause to a recorded finding: checks for an existing finding of the same class, sizes the class, writes the failing test first, fixes the class not the instance, proves it on one real input, adds a detection change and writes the finding file. Use when a defect, regression or owner-reported fault is found or a CI red turns out to be a real product fault.
---

# Defect class fix (kit rule E5, `.claude/rules/kit/evidence-and-proof.md`)

A fix for the instance alone comes back as the next instance. Name the population the defect belongs to and fix that.
Decision-support wording stays: a fix never makes the product advise.

## Steps
1. Search the findings first. Pick 3 to 5 words that name the mechanism (not the screen), then run:
   `python docs/process/skill-drafts/defect-class-fix/scripts/find_similar_findings.py <words>`
   (after approval: `.claude/skills/defect-class-fix/scripts/find_similar_findings.py`). It prints the top 5
   findings with their detection status. If one matches the class, extend it in step 8 (add an `occurrences` entry
   and update `detection`); do not write a second file. Zero hits proves only that the words failed: try a second word set.
2. Write the root cause (RCA) in one sentence: why it happened, not what was seen.
3. Write the class: the population, stated generically, and its size from a data filter you can re-run (a grep, a
   query, a repo scan). Record the count before the fix, for example "14 tests build live legs with the market
   closed".
4. Write the failing test first and run it; quote its red result. Take expected values from the spec or an
   independent computation, never from the code under test. A fixture must be a state that can occur (a closed
   market has no live legs).
5. Fix the class, not the instance: one code path that every case passes, in preference to another detector. Money
   stays exact decimal and one engine owns every P&L number (ADR-008).
6. Run the data filter again; the class size after is the proof of the class fix. Then ONE real-data proof: run the
   fix on a real row, file or screen (not a fixture) and quote the output.
7. Detection change: add or extend the check that would catch the next member of the class, or write
   `No detection change: <reason>`. `detection.status` is `guarded` only when a named check covers the class.
8. Write `knowledge/findings/<slug>.json` with the fields `id` (the slug), `scope`, `class`, `mechanism`,
   `first_seen` (`date`, `where`, `evidence`), `fix`, `detection` (`status`, `checks`, `note`), `spec_ref` (spec
   sections, `[]` only when none, said in `detection.note`). Model it on
   `knowledge/findings/second-state-builder-drops-fields.json`. Then regenerate the index and check it:
   `python scripts/orchestrator/regen.py . --only build_findings_index.py` then
   `python tools/build_findings_index.py --check`
9. Report with the E4 table, one row per claim:
   `| Claim | Evidence (command run this turn + result line) |`, including the RCA, the class sizes before and
   after, the red then green test, the real-data proof and the detection change.
10. Hand the change to the `deliver` skill; this skill does not ship it. A defect outside the item's done list
    becomes a `deferred` issue with its evidence (run-discipline C4).

Cases this was built from: `cases.md` (same folder).

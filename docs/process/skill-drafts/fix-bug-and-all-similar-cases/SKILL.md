---
name: fix-bug-and-all-similar-cases
description: Carries a found defect from root cause to a recorded finding: checks whether a finding of the same class exists (and whether its check missed), sizes the class, writes the failing test first, fixes the class not the instance, proves it on one real input, adds a detection change and writes the finding file. Use when a defect, regression or owner-reported fault is found, or a CI red turns out to be a real product fault.
---

# Defect class fix (kit rule E5, `.claude/rules/kit/evidence-and-proof.md`)

A fix for the instance alone comes back as the next instance. Name the population the defect belongs to and fix that.
Decision-support wording stays: a fix never makes the product advise.

## Steps
1. Search the findings. Pick 3 to 5 words that name the MECHANISM, not the screen, then run:
   `python docs/process/skill-drafts/fix-bug-and-all-similar-cases/scripts/find_similar_findings.py <words>`
   It prints the top 5; the top 3 with their full class text, detection status and the checks that guard them. Read
   the class text of all three before choosing. A finding matches when the mechanism is the same (what goes wrong
   and why), not when the screen or the words are the same. Zero hits proves only that the words failed: try a
   second word set.
2. If a finding matches and its status is `unguarded`: you extend it (step 9: add an `occurrences` entry) and
   still do steps 3 to 8 for the new instance.
3. If a finding matches and its status is `guarded` and the defect still happened, the check missed. Fix the CHECK
   first:
   a. Open the finding file `knowledge/findings/<id>.json`. The guard is named in `detection.checks` (a test path
      or node id; a prose line names a test that must be found by name) and its blind spots in `detection.note`.
   b. Run that check on the failing input and show it stays green (quote the result line).
   c. Say why it missed (a blind spot, a shape it does not cover) and extend the check until it fails on the
      defect. Only then fix the code.
   d. Record the recurrence as a new `occurrences` entry on the existing finding; do not write a second file.
4. Write the root cause (RCA) in one sentence: why it happened, not what was seen.
5. Write the class: the population, stated generically, and its size from a data filter you can re-run (a grep, a
   query, a repo scan), counted before the fix, for example "14 tests build live legs with the market closed".
6. Write the failing test first, on the real function, and run it; quote its red result
   (`.claude/rules/project/tests.md`). Expected values come from the spec or an independent computation, never from
   the code under test; assert exact values (rendered text, Decimal amounts). A fixture must be a state the product
   can reach: real Kite data only through the recorded fixtures in `tests/fixtures/kite_ws/` and
   `tests/fixtures/kite_history/`, and the states a closed market allows are in the closed-market decisions
   (`views/spec-digest.md`, then `spec/decisions/`).
7. Fix the class, not the instance: one code path that every case passes, in preference to another detector. Money
   stays exact decimal and one engine owns every P&L number (ADR-008).
8. Run the data filter again; the class size after is the proof of the class fix. Then ONE real-data proof: run the
   fix on a real row, recorded fixture or screen walked in a cloud browser (`.claude/rules/project/cloud-first-testing.md`
   T2 and T5; a screen that needs the owner's own data or the live feed is a PC check, T3) and quote the output.
9. Detection change: add or extend the check that would catch the next member of the class, or write
   `No detection change: <reason>`. `detection.status` is `guarded` only when a named check covers the class. Write
   `knowledge/findings/<slug>.json` with `id` (the slug), `scope`, `class`, `mechanism`, `first_seen` (`date`,
   `where`, `evidence`), `fix`, `detection` (`status`, `checks`, `note`), `spec_ref` (spec sections; `[]` only when
   none, said in `detection.note`). Model: `knowledge/findings/second-state-builder-drops-fields.json`. Then:
   `python scripts/orchestrator/regen.py . --only build_findings_index.py` and
   `python tools/build_findings_index.py --check`
10. Report with the E4 table, one row per claim:
    `| Claim | Evidence (command run this turn + result line) |`, covering the RCA, the class sizes before and
    after, the red then green test, the real-data proof and the detection change.
11. Hand the change to the `deliver` skill; this skill does not ship it. A defect outside the item's done list
    becomes a `deferred` issue with its evidence (run-discipline C4).

Cases this was built from: `cases.md` (same folder).

---
name: fix-bug-and-all-similar-cases
description: Carries a found defect from root cause to a recorded finding: checks whether a finding of the same class exists (and whether its check missed), sizes the class, writes the failing test first, fixes the class not the instance, proves it on one real input, adds a detection change and writes the finding file. Use when a defect, regression or owner-reported fault is found, or a CI red turns out to be a real product fault.
---

# Defect class fix (kit rule E5, `.claude/rules/kit/evidence-and-proof.md`)

A fix for the instance alone comes back as the next instance. Name the population the defect belongs to and fix that.
Every statement you make about code is a claim: before you write that a file, reader, route or test does something, open
the line and read it. A name that matches a grep only mentions the thing; it may not do what you are about to say.

## Steps
1. Search the findings. Pick 3 to 5 words that name the MECHANISM, not the screen, then run the script in this skill's
   own folder, from the repository root (it reads `knowledge/findings/` of the working directory):
   `python <this skill folder>/scripts/find_similar_findings.py <words>`
   It prints the top 5; the top 3 with their full class text, detection status and guarding checks. A finding matches
   when the mechanism is the same (what goes wrong and why), not when the screen or the words are the same. Zero hits
   proves only that the words failed: try a second word set. If the folder or script is missing, say so and go on.
2. Run the existing tests nearest the defect before you theorise: the check a matching finding names in
   `detection.checks`, and the test file for the code where the fault showed. Quote each result line (counts). If
   it is green on the failing input, say what it exercises and what it never reaches; that gap is where the new test
   goes. If a test cannot run here (needs a database, a service), say that and why.
3. If a finding matches and is `unguarded`, extend it (step 9: add an `occurrences` entry) and still do steps 4 to 8.
   If it is `guarded` and the defect still happened, the check missed: using step 2, say why (a blind spot, a shape it
   does not cover), extend the check until it fails on the defect, then fix the code. Record the recurrence as a new
   `occurrences` entry on the existing finding; do not write a second file.
4. Write the root cause in one sentence: why it happened, not what was seen. Name the file and function where the
   fault lives, and, where the right behaviour already exists in some places, the file and function that have it and
   those that go around it; the reader should see the divergence, not a general statement.
5. Write the class: the population stated generically, with its size from a command you re-run (a grep, query or
   repo scan), counted before the fix. Paste the command and its printed number; say what it counts (lines, files,
   routes), because `grep -c` counts lines and `grep -l` files, and quote the number the command printed, not one you
   estimated. Then climb one level: the same mistake may sit in sibling fields, routes or screens of the same kind, not
   only the one reported. Find them with a command and list each by name; keep those that exist in the code. Open each
   listed member and confirm what you say it does (reads the value, handles each value, renders it).
6. Write the failing test first, on the real function or entry point, and run it; quote its red result
   (`.claude/rules/project/tests.md` if present). The expected value is the spec's own: find the requirement or decision
   that defines the text or number (grep the spec for the label) and write it literally in the test; a value copied
   from the code or a table the fix will fill is the code under test. Cover every member of the class from step 5, one
   parametrised case each, with the state that exposes the fault (for a time fault, a clock that moves during the
   slow step). A test of the reported member alone is the instance fix again. Use only states the product can reach:
   check the spec for what is allowed in that state, and real data only through recorded fixtures.
7. Fix the class: one code path that every member passes, in preference to another detector or a wider tolerance. Then
   say, for each member of the class, whether it follows from that path with no code of its own or needs its own edit,
   and why; a member that needs an edit is a reason to ask whether the path is really shared.
8. Run the count command again; the class size after is the proof of the class fix. Then ONE real-data proof. First
   list the recorded fixtures under `tests/fixtures/` with a command and name the file and the expected value you would
   see; a live feed, broker session or the owner's own data is the fallback for what no fixture can show
   (`.claude/rules/project/cloud-first-testing.md` T2, T3, T5). Quote the output. Before you say what a harness
   or script covers, open it.
9. Detection change: add or extend the check that would catch the next member, or write `No detection change: <reason>`.
   `detection.status` is `guarded` only when a named check covers the class. Write `knowledge/findings/<slug>.json`
   (model: any existing file there) with `id` (the slug), `scope`, `class`, `mechanism`, `first_seen` (`date`, `where`,
   `evidence`), `fix`, `detection` (`status`, `checks`, `note`), `spec_ref` (`[]` only when none, said in
   `detection.note`). Then `python scripts/orchestrator/regen.py . --only build_findings_index.py` and
   `python tools/build_findings_index.py --check`, when those files exist.
10. Report with the E4 table, one row per claim: `| Claim | Evidence (command run this turn + result line) |`,
    covering the RCA, the class sizes before and after, the red then green test, the real-data proof and the detection
    change.
11. Hand the change to the `deliver` skill; this skill does not ship it. A defect outside the item's done list
    becomes a `deferred` issue with its evidence (run-discipline C4).

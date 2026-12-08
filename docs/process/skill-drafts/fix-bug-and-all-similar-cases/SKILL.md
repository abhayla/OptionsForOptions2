---
name: fix-bug-and-all-similar-cases
description: Use when asked to fix a bug, work out why a check or CI is red (especially a repeat failure), or when the same fault comes back, a regression or an owner-reported fault is found, or a new value or state was added and something still fails. Carries the defect from root cause to a recorded finding: looks for a finding of the same class, sizes the class, writes the failing test first, fixes the class not the instance, proves it on one real input, adds an output-level detection change and writes the finding file.
---

# Defect class fix (kit rule E5, `.claude/rules/kit/evidence-and-proof.md`)

A fix for the instance alone comes back as the next instance. Name the population the defect belongs to and fix that.
Every statement you make about code is a claim: before you write that a file, reader, route or test does something, open
the line and read it. A name that matches a grep only mentions the thing; it may not do what you are about to say.

## Steps
Budget: you have about 20 messages. Put independent reads and greps in one message. By your 8th message create the
report file with the six parts as headings (root cause, class and size, failing test, fix, real-data proof, detection)
and fill each part as you learn it; a part not yet known says `next command: <the command>`. A last message that
says what you will do next is not an answer. Write every path from the repository root.

1. Search the findings. Pick 3 to 5 words that name the MECHANISM, not the screen, then run the script in this skill's
   own folder, from the repository root (it reads `knowledge/findings/` of the working directory):
   `python <this skill folder>/scripts/find_similar_findings.py <words>`
   It prints the top 5; the top 3 with their full class text, detection status and guarding checks. A finding matches
   when the mechanism is the same (what goes wrong and why), not when the screen or the words are the same. Zero hits
   proves only that the words failed: try a second word set. If the folder or script is missing, say so and go on.
2. Run the existing tests nearest the defect before you theorise: the check a matching finding names in
   `detection.checks`, and the test file for the code where the fault showed. Run the finding's named check by itself,
   one file in one command, and quote its own result line (a count for that file alone). Open that test and write:
   it calls `<function>`; it never calls `<function at fault>`. Do not give a reason you have not read in the test. If a
   test cannot run here (needs a database, a service), say that and why. Write `Existing check: <one test file>, <its
   result line>`.
3. If the report or the task names a finding, that is the one you extend (add an `occurrences` entry in step 9) and you
   still do steps 4 to 8. If two findings match, extend the one whose named check should have caught this, and name the
   other in its note. If that finding is `guarded` and the defect still happened, the check missed: say why (a blind
   area, a shape it does not cover), extend the check until it fails on the defect, then fix the code. Record the
   recurrence as a new `occurrences` entry on the existing finding; do not write a second file.
4. Write the root cause as ONE sentence (the checker reads the first sentence): why it happened, not what was seen, with
   the backticked file path and the backticked function name in that sentence, and the line or call order when timing matters.
   Where the right behaviour already exists in some places, the file and function that have it and
   those that go around it; the reader should see the divergence, not a general statement.
5. Class, in two parts.
   5a. The population stated generically, with its size from a command you re-run (a grep, query or repo scan),
   counted before the fix. Paste the command and its printed number; say what it counts (lines, files, routes), because
   `grep -c` counts lines and `grep -l` files, and quote the number the command printed, not one you estimated.
   5b. One level up. Name the KIND of thing the reported member is (a field of this shape, a route that calls this
   helper, a screen that prints this value). Count every declaration of that kind on the producing side with one
   command, and paste it with its number. Write `Siblings: <each by name>`; say for each whether the same fault can
   reach it. The class is the kind, not the reported member; the fix (step 7) and the check (step 9) name at least the
   siblings the fault can reach, or say why they stay out.
   Interface rule: when one side sends a value and another reads it, the class is every reader on the RECEIVING side of
   every field of the same shape in that interface (every state or status field the sender emits), not the one enum's
   readers. Write `Interface: <what is sent>; receiving side: <the readers>`, or `Interface: none (<why>)`. Fix and
   guard cover all those fields; the guard compares the sender's list of values with what each reader handles and goes
   red when a reader misses a value.
   List the members in a table, one row per reader: `path:line` where it reads the value | verdict: `shows` (the
   render or use line), `sets but does not show` (line), or `ignores on purpose` (why). Naming the value is not
   handling it: open the render or use site of every row and record what it shows, with the line.
6. Write the failing test first, on the real function or entry point, and run it; quote its red result
   (`.claude/rules/project/tests.md` if present). The expected value is the spec's own: find the requirement or decision
   that defines the text or number (grep the spec for the label) and write it literally in the test; a value copied
   from the code or a table the fix will fill is the code under test. An assert on "available", "not None" or "no error"
   is not an expected value: write the number or the text. If two spec lines define what must show, assert each as its
   own literal. Cover every member of the class from step 5, one parametrised case each, with the state that exposes
   the fault (for a time fault, a clock that moves during the slow step). A test of the reported member alone is the
   instance fix again. Use only states the product can reach: check the spec for what is allowed in that state. In a
   desk task write `predicted red:` and the line you expect.
7. Fix the class: one code path that every member passes, in preference to another detector or a wider tolerance. Then
   say, for each member of the class, whether it follows from that path with no code of its own or needs its own edit,
   and why; a member that needs an edit is a reason to ask whether the path is really shared.
8. Run the count command again; the class size after is the proof of the class fix. Then ONE real-data proof. The proof
   is a recorded fixture replayed through the fixed path. The fixture gives the real values; your test clock gives the
   state (for example a closed market or a clock that moves). "No fixture shows this state" is never a reason to go
   live. List `tests/fixtures/` (every folder) in one command, open the file you choose, and write its path from the
   root and the literal value you expect to see, read from the file or from the report. A live feed, a broker session
   or the owner's machine is at most a second, optional check, labelled "Optional second check", written after the
   proof, never as the proof. Before you say what a harness or script covers, open it.
9. Detection change: add or extend the check that would catch the next member, or write `No detection change: <reason>`.
   The check exercises outputs, not structure: render or serialise every payload of the affected surfaces in the failing
   state and assert the bad output never appears. Add `Would have caught: <each surface by name>`. The real-data proof
   (step 8) shows the final user-visible output (the cell or card text, or the response field for a non-UI fault), not an intermediate value.
   `detection.status` is `guarded` only when a named check covers the class. Finding file
   `knowledge/findings/<slug>.json` (model: any existing file there): `id`, `scope`, `class`, `mechanism`, `first_seen`
   (`date`, `where`, `evidence`), `fix`, `detection` (`status`, `checks`, `note`), `spec_ref` (`[]` only when none, said
   in `detection.note`); then `python scripts/orchestrator/regen.py . --only build_findings_index.py` and
   `python tools/build_findings_index.py --check`, when those files exist. If the task forbids changes, write the
   finding entry, the check and the hand-over as text in the report; change no file.
10. Report with the E4 table, one row per claim: `| Claim | Evidence (command run this turn + result line) |`
    (root cause, class sizes before and after, red then green test, real-data proof, detection change). Hand the change
    to the `deliver` skill; this skill does not ship it. A defect outside the item's done list becomes a `deferred`
    issue with its evidence (run-discipline C4).
11. Last step before your final message: `python <this skill folder>/scripts/check_defect_report.py <report file>`, from the repository root.
    Fix every FAIL it prints (each FAIL says the wording that passes) and run it again until it prints 0 FAIL.

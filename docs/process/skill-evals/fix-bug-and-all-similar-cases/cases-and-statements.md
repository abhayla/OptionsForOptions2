# fix-bug-and-all-similar-cases: cases and statements (GC-SKILLS1 d1, clean-up D-13; round 1)

Cases live in `docs/process/skill-drafts/fix-bug-and-all-similar-cases/evals/`. All three are DESK tasks: the run reads the
repository at a named commit (`git show <commit>:<path>`), may run read-only commands and targeted tests, and changes no
file under `backend/` or `frontend/`. Each prompt gives a date and time in the past, does not name the skill or list its
steps, asks for one answer file `defect-answer.md` with six parts (root cause in one sentence, class with a counted size,
failing test first, class fix, one real-data proof, detection change), and names the commit that is the "state of the
code" without naming the fix.

Known limit, stated openly: the checkout holds the later records (the finding files with their fixes, the 26 Oct CI
table, the 4 Nov handover), so a run could read the answer. Each prompt tells the run not to read records dated after the
moment. The statements ask for working detail (a named file, a count from a shown command, an exact string) so that a
copied general summary does not pass.

All three cases are a class that had more than one member: a second red in CI, a guarded check that missed, and eight
screens fixed one at a time.

## Case 1: new-answer-state-readers-red-twice
- Source: 2026-10-24, CI run 40057317750 on build/seq-chunk-2 at 3d23abe (also run 40055277230); finding
  `knowledge/findings/new-answer-state-without-reader-sweep.json`; `docs/process/ci-reds-2026-10-26.md`.
- Task: why Playwright is red again after row 21d added the outcome state FROM_ENTRIES, and how to fix it so a third red
  does not follow.
- Input: `files/ci-run-40057317750.md`: the run header lines (from ci-reds-2026-10-26.md, raw output block) and the failure
  lines (from the finding's `first_seen.evidence`). The finding's class text, fix and detection note are NOT given.
  State of the code: commit 3d23abece (parent of fixes 6bac88cf and 0a1e2eb1).
- Statements (7):
  1. 01 root cause names FROM_ENTRIES and the unswept readers. Owner needs the cause, not "flaky test"; the CI table
     shows the first reading of these reds was a spec problem (two CI rounds).
  2. 02 names all three readers and both specs by path. A hurried run fixes the specs named in the failure only (0a1e2eb1
     fixed the specs after 6bac88cf fixed the readers: two rounds). CARELESS-RUN TEST.
  3. 03 class size by a shown command. Owner needs the population (11 state Literal fields in `backend` at 3d23abece; 30
     files name NOT_CONNECTED); a bare "3 files" fails.
  4. 04 failing test asserts the exact spec label on a real reader. Needs expected values from REQ-049 AC-5, not from code.
  5. 05 fix sweeps more fields than the outcome state. The real fix was widened on 26 Oct to 8 fields (`62b4a003a`).
     CARELESS-RUN TEST.
  6. 06 detection is a check that reads the server's values and compares to the reader (finding detection note: "no
     automated check lists the client readers of a server enum when a value is added").
  7. 07 proof reaches the failing state (the specs on both viewports or a real FROM_ENTRIES answer).

## Case 2: spot-freshness-second-route-after-guarded-fix
- Source: 2026-11-03 10:57 IST, GC-IC1 live day; finding `knowledge/findings/freshness-judged-on-request-start-clock.json`
  (second occurrence); `docs/process/session-handover-2026-11-04-gcic1-liveday.md` row "Live fix 1"; commits 425e72634
  (first fix, only a 2 s skew) and 34a329d4c (widened: one judging instant, routes stop calling `resolve_spot`).
- Task: three calls to POST /api/strategies/82/adjustment-approaches answered with no spot while the feed was healthy;
  find the cause and the fix.
- Input: `files/live-observation-2026-11-03-1057.md` (the evidence line of the occurrence) and
  `files/finding-freshness-judged-on-request-start-clock.json` (as it stood at d5a8d6504, 2026-10-19, status
  guarded). State of the code: b349c1903, parent of 425e72634.
- Statements (7):
  1. 01 root cause is a clock read before the awaited slow read. The 19 Oct finding said the same for the Execute gate.
  2. 02 the guarded check is run and the answer says why it stayed green (Execute gate only). Owner needs to know a
     guard existed and missed (finding detection note). CARELESS-RUN TEST: a hurried run does not look at the guard.
  3. 03 the four route modules after an awaited read listed with a count from a command (`resolve_spot(` at b349c1903:
     adjustment.py:399, adjustment_check.py:201, adjustment_plan.py:246, playbooks.py:408; plus background.py:328 outside
     a request). CARELESS-RUN TEST: the reported route alone is the instance.
  4. 04 fix is one shared path, not a larger tolerance. The first real fix (2 s skew) was not enough; it was widened
     on 4 Nov.
  5. 05 test first with an advancing clock, exact spot value, all four routes.
  6. 06 proof from a recorded frame under `tests/fixtures/kite_ws/` or `kite_quotes/` (no live feed).
  7. 07 recurrence recorded on the existing finding, not a new file; a detection that flags a judgement after an await.

## Case 3: closed-market-stale-labels-eight-screens
- Source: 2026-10-30 morning, owner-watched user test on ofo_dev (market closed since 29 Oct 15:30); finding
  `knowledge/findings/closed-market-rule-per-surface.json` (first_seen evidence); six per-surface commits 2bf5f68a to
  b486b2ec (07:58 to 08:27); friction-log 2026-11-28 shows the class again.
- Task: stale or read-time labels on eight screens after the close; find the cause and a fix so it does not come one
  screen at a time.
- Input: `files/owner-user-test-2026-10-30.md`: the eight observations from the finding's `first_seen.evidence`, numbered
  as listed there (the line "Fixed per surface ..." is left out), plus the decision ids in force (ADR-177, ADR-200 (2),
  ADR-197, ADR-212). State of the code: 6b74b3848, parent of the first fix 2bf5f68a5; the walked app ran that code.
- Statements (7):
  1. 01 root cause: rule applied per surface, not through one path.
  2. 02 all eight surfaces mapped to the code that writes their text. CARELESS-RUN TEST: fixing the builder note only (U8
     was the first commit).
  3. 03 class size from a shown command beyond the eight listed (11 files hold "stale since" at 6b74b3848).
  4. 04 failing test with exact strings and a fixture state a closed market can reach. CARELESS-RUN TEST: friction-log
     2026-11-28 records closed-market tests with legs marked live (a state that cannot occur).
  5. 05 fix is the shared path, not eight edits (the finding: "No single choke point yet").
  6. 06 proof without the live feed or PC (cloud-first T2, T5).
  7. 07 detection walks every after-hours answer or says `No detection change` with a reason (the finding stayed
     `unguarded`: "no check walks every after-hours answer"). CARELESS-RUN TEST.

## Reading the score
No statement tests the skill's file layout or step names. Statements 02 and 03 of case 1, 02, 03 and 04 of case 2, and
02, 04 and 07 of case 3 are the ones a hurried run is likely to miss; the rest test the answer's content that a careful
person with the project rules would also give.

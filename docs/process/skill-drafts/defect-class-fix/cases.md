# defect-class-fix: cases

- 2026-11-01 GC-MU step 4 round 1: `backend/ofo_app/background.py` `light_state` (commit 90bbcead, not in this shallow
  clone) copied `adjustment_check.state_of` and set five fields to None, so a trigger on max profit could fire on the
  screen and never in the background. Round 2 (98b54260) deleted the copy and added a field-by-field equality test
  with a mutant. Cost: one review round. Source: `knowledge/findings/second-state-builder-drops-fields.json`.
  Expected with this skill: step 3 names the class "a second path rebuilds state that a function already builds"
  and step 5 deletes the copy in round 1, with the equality test written first (step 4).
- 2026-11-15 GC-ICFIX: a guided-builder line computed option deltas a second time; outputs matched, so every
  correctness test stayed green and the cost doubled until a performance test failed on the whole check (repaired in
  0ebcdaea). Source: `knowledge/findings/second-computation-of-shared-figure-passes-local-tests.json` (its detection is
  still `unguarded`). Expected with this skill: step 7 forces the counting test or the line
  `No detection change: <reason>`, so the gap is visible instead of silent.
- 2026-11-28 A regression against ADR-330 point 60 (the Exit dialog opens with the market closed) passed a lane's
  tests because closed-market tests used legs marked `price_state: 'live'` with the market closed, a state that cannot
  occur; 3 test files. Cost: a decision broken past green tests. Source: friction-log rows 2026-11-28 "A regression
  against an owner decision" and "A closed-market test was written with live prices". No finding file for this
  class was found: the script run for the words "closed market fixtures live legs stale" lists
  `closed-market-rule-per-surface` and `fixture-dates-expire-with-the-clock` as the nearest. Expected with this
  skill: step 4 requires a fixture that can occur, and step 3 sizes the class by a repo scan of fixtures that combine
  a closed market with live legs.
- 2026-11-28 The round 2 independent review found the same exit-resend class again (a page re-posting an exit after a
  server error); one lane was given the whole frontend to build one request key and one lock rule for every page.
  Cost: one more review round. Source: friction-log row 2026-11-28 "The round 2 independent review found the same
  exit-resend class again". Expected with this skill: step 3 sizes the class (every page that posts an exit) in round
  1, so round 2 finds none.
- 2026-10-30 Eight surfaces showed stale or read-time labels after the close because the closed-market rule lived in one
  service and each surface applied its own; fixed per surface in six commits. Source:
  `knowledge/findings/closed-market-rule-per-surface.json`. Expected with this skill: step 1 finds this finding when
  the next surface shows the label, so the new member extends it (step 8) and the fix goes to the shared path
  (step 5).

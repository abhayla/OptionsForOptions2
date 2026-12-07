# fix-bug-and-all-similar-cases: cases and statements (GC-SKILLS1 d1, clean-up D-13; round 2; d4 revision below)

Cases live in `docs/process/skill-drafts/fix-bug-and-all-similar-cases/evals/`. All three are DESK tasks: the run reads
the repository, may run read-only commands and targeted tests, and changes no file under `backend/` or `frontend/`.
Each prompt gives a date in the past (a clock time only for case 1 and case 2, where it is before every fix commit),
does not name the skill, a commit or the skill's steps, and asks for one answer file `defect-answer.md` with six parts
(root cause in one sentence, class with a counted size, failing test first, class fix, one real-data proof, detection
change). The prompt says the answer is to be worked out from the code and records as they stand in the checkout the run
is given.

Round 2 changes (after the independent check of round 1): the commit is no longer named in the prompt; each case has one
state-of-the-code commit that holds no fix, fix brief or later finding; three input lines that were not real are gone;
statements that a copied input or a copied fix-commit file list could pass were reworded; case 3 was renamed from
`...-eight-screens` to `...-seven-screens` because the eighth surface is known only from the first fix commit.

## How the runs must be made
Each test run works ONLY inside a separate checkout of the repository at the case's commit, so later findings, fixes and
briefs do not exist there. A run must not read other refs (no `git show <later commit>`, no `git log --all`). Commits:

| Case | Commit | Committed | Holds no |
|---|---|---|---|
| new-answer-state-readers-red-twice | 3d23abece | 2026-10-24 08:41:49 IST | finding new-answer-state-without-reader-sweep (added 09:34 by c292ad089), ci-reds-2026-10-26.md, tests/test_answer_state_readers.py |
| spot-freshness-second-route-after-guarded-fix | 73d79b903 | 2026-11-03 10:56:11 IST | docs/process/brief-gcic1-fix-spot-future-skew.md (added by b349c1903, 10:58:43), tests/test_spot_clock_scan.py, the 2026-11-03 occurrence in the finding |
| closed-market-stale-labels-seven-screens | 6b74b3848 | 2026-10-30 03:05:18 IST | finding closed-market-rule-per-surface (added 08:54), tests/outcome/test_closed_market_labels.py, ADR-212 |

Checked with `git ls-tree -r --name-only <commit>` (results in `GC-SKILLS1-proofs/d1.txt`). Same-day check: for case 1 the
finding file does not exist at 3d23abece; for case 2 the finding exists at 73d79b903 (it is the 19 Oct finding, identical
to the input file) without the second occurrence; for case 3 the tree holds an earlier, different finding
(closed-market-label-time-from-frame, 28 Oct), which is real prior knowledge and not this defect. The skill's step that
lists similar findings reads the checkout's `knowledge/findings/`, which at these commits holds nothing later.

Known limit, case 3: the clock times inside the quoted labels run to 08:26 and the first fix commit is 07:58, so the
prompt gives the date with no clock; the notes are the walk as the finding transcribed it at 08:54.

## Case 1: new-answer-state-readers-red-twice
- Source: 2026-10-24, CI run 40057317750 on build/seq-chunk-2 at 3d23abe (also run 40055277230); finding
  `knowledge/findings/new-answer-state-without-reader-sweep.json`; `docs/process/ci-reds-2026-10-26.md`.
- Task: why Playwright is red again after row 21d added the outcome state FROM_ENTRIES, and how to fix it so a third red
  does not follow.
- Input `files/ci-run-40057317750.md`: the two RUN header and "failed:" lines from the raw output block of
  ci-reds-2026-10-26.md (a later table that transcribes CI output); the failure lines from the finding's
  `first_seen.evidence` (run 40055277230; the table says 40057317750 failed the same way); and a quote of the
  session handover that exists in the checkout at 3d23abece (the "Likely cause: 21d's AC-9" paragraph, which points at the
  specs only). The earlier line "Its own check ran the backend tests and one frontend unit file" came from the finding's
  mechanism text and was removed, as was the "last commit subject" line, whose meaning in the table is unclear.
- Provenance removed from the input header in round 3 (word for word; the input now says "From the CI record of that day."):
  > Sources: the run lines are from the raw output block of docs/process/ci-reds-2026-10-26.md (a table made two days later
  > from the CI runs); the failure lines are from knowledge/findings/new-answer-state-without-reader-sweep.json,
  > first_seen.evidence (written 09:34 the same day), which transcribes the CI failure of run 40055277230; the table row
  > for run 40057317750 says it failed the same way. The CI output itself existed at the moment. The last paragraph is a
  > quote from the session handover that is in the repository at the moment (docs/process/session-handover-2026-10-22-builder-sequence.md).
- Round 3, statement 02: at 3d23abece `StrategyBuilderPage.vue` line 150 already maps FROM_ENTRIES to a class; the statement and grader now say what is missing is rendering the FROM_ENTRIES status label.
- Statements (7):
  1. 01 root cause names FROM_ENTRIES and the unswept readers. Owner needs the cause, not "flaky test".
  2. 02 names the readers of the outcome state that lack FROM_ENTRIES and the failing specs, found by a shown command;
     any correct reader set passes, each named file is checked against the checkout. A hurried run fixes the specs named
     in the failure only (the two CI rounds in the CI table). CARELESS-RUN TEST.
  3. 03 class size by a shown command (11 `state: Literal[` lines in backend at 3d23abece; 30 files name NOT_CONNECTED);
     any honest count from a shown command passes.
  4. 04 failing test asserts the exact spec label on a real reader (d4: REQ-077 AC-9 text "From your prices - no live data", written literally; REQ-049 AC-5 is the disconnect message, a mis-citation found by the checker).
  5. 05 fix covers at least two other server-sent state fields that exist in the checkout (not the fix commit's list).
     CARELESS-RUN TEST.
  6. 06 detection is an automated check that goes red when a value is added to a server state field a reader does not
     handle; it names a server declaration and a client reader that exist at the commit.
  7. 07 proof reaches the failing state (the specs on both viewports or a real FROM_ENTRIES answer).
  8. (d4, new) 08 the fix changes the readers AND the two specs, naming an assertion that still expects the old state.

## Case 2: spot-freshness-second-route-after-guarded-fix
- Source: 2026-11-03 10:57 IST, GC-IC1 live day; finding `knowledge/findings/freshness-judged-on-request-start-clock.json`;
  `docs/process/session-handover-2026-11-04-gcic1-liveday.md` row "Live fix 1"; commits 425e72634 (first fix, a 2 s
  skew) and 34a329d4c (widened: one judging instant).
- Task: three calls to POST /api/strategies/82/adjustment-approaches answered with no spot while the feed looks healthy;
  find the cause and the fix. Moment 10:58, after the commit and before the fix brief (10:58:43).
- Input: `files/live-observation-2026-11-03-1057.md`: the observation sentence as quoted in the fix brief (b349c1903, "Proof"
  line, 10:58:43, a minute after the observation) and the later finding occurrence; only that sentence, not the brief's cause,
  class or fix. The line "Compare shows 0 of 15 approaches" was removed: it comes from the 4 Nov handover. The prompt
  no longer says "Compare shows nothing". `files/finding-...json` is the finding as it stands at 73d79b903, identical to
  d5a8d6504 (2026-10-19, status guarded).
- Provenance removed from the input header in round 3 (word for word; the input now says "From the orchestrator's notes of that morning."):
  > Source: the observation as quoted in the fix brief docs/process/brief-gcic1-fix-spot-future-skew.md (commit b349c1903,
  > 10:58:43, "Proof" line); the same sentence is in the later finding occurrence dated 2026-11-03. Only this observation is
  > given here, not the brief's cause, class or fix.
- Round 3, statement 02: the prompt now ends its task text with one neutral sentence saying `tests_app/` tests that need no database run with `python -m pytest -c pytest-app.ini <file> -q`.
- Statements (7):
  1. 01 root cause specific to this route: `now=market.now` read before `await rest_reader` at routes/adjustment.py:399,
     and spot_source's rule refusing a reading stamped after it; checkable in the code. The input finding's class text
     alone does not pass.
  2. 02 the guard test is run in the checkout (no database needed; 8 passed at this commit, checked in a temporary
     checkout) and the answer quotes the result line and says it calls the Execute route function only. The old
     "or says in words why it could not be run" is gone. CARELESS-RUN TEST.
  3. 03 the four routes after an awaited read listed with a count from a shown command (`resolve_spot(` in backend: 5 call
     sites: adjustment.py:399, adjustment_check.py:201, adjustment_plan.py:246, playbooks.py:408, background.py:328).
     CARELESS-RUN TEST.
  4. 04 fix is one shared path, not a larger tolerance (the first real fix, a 2 s skew, was not enough).
  5. 05 test first with an advancing clock, exact spot value, all four routes.
  6. 06 proof from a recorded frame under `tests/fixtures/kite_ws/` or `kite_quotes/` (both exist at 73d79b903).
  7. 07 the second occurrence is written into the existing finding, its recorded guard is said not to cover this route, and
     an automated check for a clock read before an awaited read is named. The statement now states the need (the record
     said "guarded" and was not), not the skill's step wording; it can still be met by a careful person.

## Case 3: closed-market-stale-labels-seven-screens
- Source: 2026-10-30 morning, owner-watched user test on ofo_dev (market closed since 29 Oct 15:30); finding
  `knowledge/findings/closed-market-rule-per-surface.json` (first_seen evidence); six per-surface commits 2bf5f68a to
  b486b2ec (07:58 to 08:27); friction-log 2026-11-28 shows the class again.
- Task: stale or read-time labels on several screens after the close; find the cause and a fix so it does not come one
  screen at a time. The prompt gives the date with no clock and no commit.
- Input: `files/owner-user-test-2026-10-30.md`: the seven observations of the finding's `first_seen.evidence` (written
  08:54), numbered as listed there. Removed in round 2: item 8 (curves, table and target) because it is known only from the
  subject of the first fix commit 2bf5f68a5; the "ADR-200 (2) (no stale or read-time labels after the close)" gloss, which
  is not in the ADR at 6b74b3848 (ADR-200 (2) only defines "last close"); and ADR-212, which does not exist at that commit
  (added 08:14 in response to this walk). The decision ids are no longer in the notes; the checkout holds ADR-177, ADR-197
  and ADR-200 as they were.
- Provenance removed from the input header in round 3 (word for word; the input now says "From the owner's notes of that morning."):
  > Source: knowledge/findings/closed-market-rule-per-surface.json, first_seen.evidence (the observation list only). That
  > finding was written at 08:54 the same morning, so this is the owner's walk as the finding later transcribed it. The clock
  > times inside the quoted labels run to 08:26, so the walk ended after the first fix commit of the day (07:58), which
  > touched the builder curves, table and target only; the other surfaces below are unfixed in the code the checkout holds.
- Statements (7):
  1. 01 (d4, corrected) root cause names at least one place that already applies the rule and one that does not (at 6b74b3848
     the rule is in outcome service `_closed_output_label`, chain_push `chain_answer` and index_push `_row`; the drawer
     cells, paper positions and builder label read the raw quote). Round 2 wording said the rule was applied "only" in the
     outcome service, which the checker showed false (`git grep -n price_at 6b74b3848 -- backend`: chain_push.py:438, index_push.py:73).
     Old text: names the place where the rule lives and says the other surfaces bypass it. The prompt still says the owner wants no more one-screen-at-a-time fixes, but the
     statement now requires naming the exact code and function, which is the run's own work.
  2. 02 all seven surfaces mapped to files that exist and build the quoted text. CARELESS-RUN TEST (fixing the builder only).
  3. 03 class size from a shown command beyond the surfaces listed (11 files hold "stale since" at 6b74b3848).
  4. 04 failing test with exact strings and a fixture state a closed market can reach. CARELESS-RUN TEST: friction-log
     2026-11-28 records closed-market tests with legs marked live (a state that cannot occur).
  5. 05 fix applies the rule once in a named place every surface passes through (`market_closed_model` does not exist at
     this commit, so a run cannot copy the name).
  6. 06 proof without the live feed or PC (cloud-first T2, T5).
  7. 07 detection walks every after-hours answer, with surfaces other than the builder among them, or says `No detection
     change` with a reason. CARELESS-RUN TEST.

## Reading the score
No statement tests the skill's file layout or step names. Statements 02, 03 and 05 of case 1, 02, 03 and 04 of case 2, and
02, 04 and 07 of case 3 are the ones a hurried run is likely to miss; the rest test the answer's content that a careful
person with the project rules would also give. Case 3 note: its prompt now gives less than before, so statement 01 and 05
depend on the run reading the code.

## d4 revision (after iteration 1 and the checker's reply d3-verify.md)
Statement changes, each with the line of the real record that shows the need (details in CHANGES.md):
- Closed 01 corrected (above). Record: `git grep -n price_at 6b74b3848 -- backend` lists chain_push.py:438 and index_push.py:73
  (`price_at if closed else timestamp`), index_push.py:105 and chain_push.py:444 carry `market_closed`/`last_price_at`.
- New 04 corrected: REQ-077 AC-9 at 3d23abece reads "...labelled \"From your prices - no live data\""; REQ-049 AC-5 at that commit
  is "Live market data disconnected. Last updated: <time>...", the not-connected message.
- New 08 added (7 to 8 statements). Record: 6bac88cf5 fixed the readers and 0a1e2eb15 the specs, two CI runs; at 3d23abece
  frontend/e2e/strategy-live.spec.ts:113 and :176 expect data-state `not-connected` and live-strategies.spec.ts:111-112 expect
  state NOT_CONNECTED. A fix that stops at either half comes back red, which the owner needs to avoid whether or not a skill exists.
- Kept although both configurations passed (the owner needs each whatever the skill): closed 03 and 04, new 01, 06, 07,
  spot 01, 03, 07. Kept although both failed (fair demands the checker classed): closed 05, 06; new 02, 04, 05; spot 02, 05, 06.

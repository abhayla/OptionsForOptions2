Verifier: verifier 2026-12-07 02:25 IST; built nothing in this task

Note: the checkout HEAD is dc319ff20. 0597a6b85 is an ancestor of it. I checked the files as they are on disk.

**1 Scope: HOLDS.** `git show --stat 0597a6b85` lists 36 files, all under `evals/`, plus `cases-and-statements.md` and `d1.txt`. `git diff --stat 0597a6b85~1 0597a6b85 -- SKILL.md cases.md scripts` is empty.

**2 Structure: HOLDS.**
- Three case folders. Each has a prompt with the settings block and a last line `Input files: ...` that matches `files/` exactly. Each has `place-files.sh` as schemas.md gives it, and a `case.yaml` with `schema_version`, `name` equal to the folder name, `expected_outcome` and `scaffold_script`.
- Seven graders per case, all with the fixed block. No placeholder is left.
- `--check-skills --require-evals fix-bug-and-all-similar-cases --drafts` printed `PASS fix-bug-and-all-similar-cases: 3 cases`.
- `--check-drafts` printed `PASS fix-bug-and-all-similar-cases`.
- `d1.txt` holds the proof line.

**3 Real and dated: FAILS.**
- Holds: the case 2 finding file is byte-identical to `d5a8d6504:knowledge/findings/freshness-judged-on-request-start-clock.json` (`cmp` OK). Case 1 lines match the finding's `first_seen.evidence` and `ci-reds-2026-10-26.md`. Dates and weekdays are right, and every named commit exists.
- Case 3 invented lines:
  - Item 8 (curves, table and target) is not in the finding's `first_seen.evidence`. It comes from the message of commit 2bf5f68a5, which is itself the first fix. The header still says "Source: first_seen.evidence".
  - The gloss "ADR-200 (2) (no stale or read-time labels after the close)" is not in the ADR. A grep of ADR-200 at 6b74b3848 for stale/read-time gave 0 hits, and (2) only defines "last close".
  - ADR-212 is cited as "in force" but does not exist in 6b74b3848. It was added at 08:14 the same morning, in response to surface 7.
- Fix: cite the item 8 source honestly, remove the ADR-200 gloss and drop ADR-212 (or name it as written during the walk).

**4 No answer given away: FAILS.**
- Case 2: `b349c1903` is the fix-brief commit and its tree contains `docs/process/brief-gcic1-fix-spot-future-skew.md`. That brief gives the root cause, the class (`grep resolve_spot`), the failing test and the 2 s skew fix. The commit time is 10:58:43, and the prompt says "10:58". Use the parent 73d79b903 (2026-11-03 10:56), which has no brief.
- Case 3: the moment is 08:30, but the six fix commits ran 07:58 to 08:27. A date rule cannot exclude them. Use a moment before 07:58, or drop the clock.
- Same-day records cannot be told apart by date. The finding files carry only a date (2026-10-24, 2026-10-30), while their commits are at 09:34 and 08:54, after the stated moments.
- The skill's own step 1, `find_similar_findings.py`, reads the working-tree `knowledge/findings/` by default. A with-skill run would therefore print the later finding's class, fix and detection.
- Case 1 and case 3 inputs are clean, and the named commits predate their fixes (3d23abece 08:41 before 6bac88cf5 08:52; 6b74b3848 03:05 before 2bf5f68a5 07:58).

**5 Statements.**
- Case 1 (7 statements):
  - 01 FAIR.
  - 02 and 06 FAIR BUT TAILORED (the file paths come from the real fix commit).
  - 03, 04, 05 and 07 FAIR.
  - Expect 3 to 5 of 7 to pass without the skill.
- Case 2:
  - 01 UNFAIR. Copying the input finding's class text, which contains `tick_in_future`, passes. Require the route-specific cause, `await rest_reader` before `resolve_spot` at `routes/adjustment.py:399`.
  - 02 FAIR BUT TAILORED. The input's "Not covered: other routes" gives the why away, and "or says in words why it could not be run" lets a run skip the test. Require the result line.
  - 03, 05 and 06 FAIR.
  - 04 FAIR.
  - 07 FAIR BUT TAILORED. It mirrors SKILL.md step 3d, but the input JSON already shows an `occurrences` array.
  - Expect about 4 of 7 to pass without the skill. 01 is certain to pass.
- Case 3:
  - 01 FAIR BUT TAILORED. The prompt says "one screen at a time", so it is near-certain to pass. Reword it to name the specific code path.
  - 02, 03, 04, 05 and 06 FAIR.
  - 07 FAIR BUT TAILORED. "Surfaces 2 to 7" is arbitrary; say "surfaces other than the builder".
  - Expect about 4 of 7 to pass without the skill.
- Counts a run can reproduce with the stated commands:
  - Case 1: 11 `state: Literal[` lines and 30 files naming NOT_CONNECTED at 3d23abece. The 3 readers and 2 specs all exist at that commit. The count of 11 undercounts the finding's 47 fields; the statements accept any honest count.
  - Case 2: 5 `resolve_spot(` call sites at b349c1903. The four routes each follow `await rest_reader`.
  - Case 3: 11 files for "stale since" at 6b74b3848. The "Stale:" and read-time-stamp variants need separate greps.

**6 Assertions reuse: HOLDS.** No statement points at "the above". Several mention "the notes" or "the report", which is the run's input.

**7 For the owner.** The cases are real defects whose class had more than one member, and the code at the named commits can be counted with git, so they test whether a run finds the class and not only the instance. In their present form they cannot show the skill's effect cleanly. Three statements pass without it (c2-01, c3-01, c2-07), and each run can read the later finding, fix commit or brief in the checkout. This blurs the gap between the with-skill and no-skill rates.

**8 Files a run must NOT read.** The prompt wording alone is not enough. "Records dated after the moment" cannot be applied to same-day files, and the project's instructions send every session to `knowledge/findings/`.
- Case 1: `knowledge/findings/new-answer-state-without-reader-sweep.json`, `docs/process/ci-reds-2026-10-26.md`, `tests/test_answer_state_readers.py`, and commits 6bac88cf5, 0a1e2eb15 and 62b4a003a.
- Case 2:
  - The brief inside `b349c1903` (`docs/process/brief-gcic1-fix-spot-future-skew.md`).
  - The working-tree finding file, which holds the 3 Nov occurrence.
  - `docs/process/session-handover-2026-11-04-gcic1-liveday.md`.
  - Commits 425e72634 and 34a329d4c.
- Case 3:
  - `knowledge/findings/closed-market-rule-per-surface.json`.
  - `tests/outcome/test_closed_market_labels.py`.
  - Commits 2bf5f68a5 to b486b2ec.
  - ADR-212.
  - The friction log entry for 2026-11-28.
- Change: run each case in a `git worktree` at the named commit, or tell the run to read only via `git show <commit>:<path>`.

`git grep` or `git show` at the commit answers the class-and-size question in all three cases.

NOT RUN: no model run, no pytest.

VERDICT: FAIL (items 3, 4, and statement c2-01 in item 5)

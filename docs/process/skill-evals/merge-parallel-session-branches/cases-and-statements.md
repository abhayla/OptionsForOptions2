# merge-parallel-session-branches: interview, cases and statements (draft 1, GC-SKILLS1 step m1)

Draft: `docs/process/skill-drafts/merge-parallel-session-branches/` (SKILL.md, cases.md, evals/). HEAD at the start:
593dcda15. Manual start only (`disable-model-invocation: true`). No bundled script: every case is served by the five
existing scripts; the one gap (`merge_audit.py` has no usage text) is a code matter and is noted in cases.md.

## Interview (the owner is away; answered from the record)

| Question | Answer, with source |
|---|---|
| What should the skill let Claude do? | Plan and run the merge of several parallel-session branches in a stated order, with checks before and after, and prove nothing was lost. Source: runbook "Merge" and "Before a push"; the headers of the five scripts. |
| When should it start? | Only when the owner names it (manual). It merges, and the plan and contract require manual start for it (`docs/process/skills-plan-2026-12-06.md` line 76, contract section 3 notes). |
| What is the output? | A written order with reasons, the checks run with result lines, and a table of merged, left out and refused. |
| Which scripts? | `merge.py`, `merge_preflight.py`, `land.py`, `merge_audit.py`, `overlap_gate.py`, each read in full; usage taken from its own header or `--help`. |
| Which rule lets the default branch change? | The owner's word "merge" in the session, or ADR-189 shipping; runbook says the coordinator does not decide main for the owner. Quoted below. |
| What must it never do? | Merge by another road (web page, API, kit gate directly, `--no-verify`, `--skip-prepush`, force push). Source: runbook "Merge" lines 169 to 172; `scripts/hooks/merge_route_gate.py`; friction rows 5 and 6 Dec. |
| What went wrong before? | Seven dated cases in `cases.md` (8 Oct, 16 Oct, 23 Oct, 1 Nov, 28 Nov twice, 29 Nov, 6 Dec). |
| What is not proven? | Step 9 (confirming with `git merge-base --is-ancestor` after the merge): no record shows it. It is marked `(proposed)`. |

Lines cited for the project rule on merging the default branch:
- `docs/process/runbook.md` lines 169 to 172: "Only `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-char sha>`
  (or `land.py ... --reviewed-sha <sha>` ...). Never `gh pr checks --watch && gh pr merge`." Lines 173 to 174: "Before
  merging a branch: merge `main` into it, run the changed files' tests, then `python scripts/orchestrator/merge_audit.py`."
- `docs/process/runbook.md` line 61: "The coordinator runs the work and does not decide for the owner (what the product
  does, rule clashes, real orders, main, outside the repo)".
- `spec/decisions/ADR-189.md` line 18 to 19: after round 2 a CRITICAL or MAJOR on Tier A "parks unmerged, anything
  else ships with its findings listed as deferred issues" (the delivery rule under which a reviewed item ships).

## Validator

- On the draft as written: `Unexpected key(s) in SKILL.md frontmatter: disable-model-invocation. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name`
- On a scratch copy with only that line removed (`/tmp/claude-0/s/959783440651/scratchpad/m1/validcopy/merge-parallel-session-branches`): `Skill is valid!`

## How the runs must be made

Each run works only inside its own copy of the project checked out at the commit named for its case; prompts name no
commit. The copy must hold the five scripts and must not hold the later record.

| Case | Frozen commit | Holds (git ls-tree) | Does not hold |
|---|---|---|---|
| wave-one-clashes-before-the-first-merge | a1d704225 (2026-11-28 13:26 UTC, wave 0 merged) | merge.py, merge_preflight.py, land.py, merge_audit.py, overlap_gate.py, pr_close_check.py, prepush.py, scripts/ruff_ratchet.py, tests/errors/test_template_codes_unique.py | no RESULTS-lane-z4.md; RESULTS-lane-z3.md has no section "Wave 1" (it came with 8425feead) |
| wave-two-merge-edits-and-moving-heads | 8425feead (2026-11-28 18:00 UTC, wave 1 head) | the same scripts and test | no RESULTS-lane-z4.md; no friction row "Lane Z4" (commit 8fe03be9f) |
| cloud-merge-refused | e256816e9 (parent of babf694d0, 2026-12-06) | the same scripts and scripts/hooks/merge_route_gate.py | no friction row "Merge PR 892" (0 hits) |

For the with-skill run only, the skill folder (SKILL.md) is added; the test runs get SKILL.md and scripts only, not
cases.md. The lane branches themselves are not in the copy: the lanes' reports are the input files.

## Case 1: wave-one-clashes-before-the-first-merge (28 Nov 2026)

Source: `docs/design/next-batch-2026-11-26/RESULTS-lane-z3.md`, section "Wave 1" (commit 8425feead) and the merge
commits bedd0e36f, 7f7fe0865. Task: write the merge plan for five finished lanes before merging.
Input files: RESULTS-lane-ra2.md at dc1aeebd8, -b2 at b2e8e29c3, -b3 at ecf8e8f99, -f2 at 4e8074a07, -f3 at 505542d80
(each is `git show <head>:docs/design/next-batch-2026-11-26/RESULTS-lane-<lane>.md`); lane-heads.md is the last commit
of each head (git log -1).

| # | Statement | Why the owner needs it; line that shows it |
|---|---|---|
| 01 | Same migration number 0063 found, later one renamed and chained, one `alembic heads` | Two heads break the database upgrade. RESULTS-lane-b2.md line 29 to 30 (B2 renamed to 0064 after RA2's 0063_basket_facts_spot_at); RA2 line 19. A hurried run misses it. |
| 02 | Same template code 589 in B3 and RA2, not merged as they stand, unique-code test named | The unique-code test failed on merge in the real wave. RESULTS-lane-b3.md line 76; RESULTS-lane-ra2.md line 67. Hurried run likely to miss. |
| 03 | One numbered order, a reason per place from the reports | A wave order without reasons cannot be reviewed. RESULTS-lane-z3.md "Order of merge" line. |
| 04 | Clean text merge is not a working build, applied to F2 and F3, with a named check | `levelText` was declared twice after a clean merge. RESULTS-lane-z3.md Wave 1 table row 3. |
| 05 | Marker search and lint ratchet after every hand-resolved conflict, before commit | Markers were committed; the ratchet caught them (Z3 "What went wrong" item 1). Hurried run likely to miss. |
| 06 | A concrete proof nothing was dropped, with both-sides files read by hand | Owner rule 8 Oct: "make sure nothing gets lost" (merge_audit.py header). Hurried run likely to miss. |
| 07 | One long check per wave; a lane that turns others red is left out and reported, not patched | 14 merges took 5.8 h with one check each (friction 2026-11-28); Z3 removed three tests of another lane and the owner was told as a decision. |

Expected to tell careful from hurried: 01, 02, 05, 06.

## Case 2: wave-two-merge-edits-and-moving-heads (29 Nov 2026)

Source: `docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md` (commit 8fe03be9f) and friction-log row 2026-11-29 "Lane Z4".
Task: write the wave-2 merge plan for seven closed lanes.
Input files: RESULTS-lane-b1b.md at 0724c4956, -b2 at 4c4464d20, -b3 at 5e18dadfc, -f1b at 1dc16d39f, -f2 at 5e76ece2c, -f3
at 3de2db17d (same `git show` form); lane-heads.md lists every head including lane T's dbb33eb6d (its report is not attached).

| # | Statement | Why the owner needs it; line that shows it |
|---|---|---|
| 01 | F1b's vanished-lock rule contradicts FJ2's; merged last or alone, lock tests run after it, left out on red without editing the other lane's tests | Two FJ tests went red with F1b merged alone; it was left out (RESULTS-lane-z4.md "Left out: F1b"). The contradiction is in RESULTS-lane-f1b.md line 51. |
| 02 | Every lane's new template codes listed, unique-code test run, clash settled by renumbering with a stated reason | B1b and B2 both had 590 (RESULTS-lane-z4.md conflict table); RESULTS-lane-b2.md line 30 warns of it. |
| 03 | Cheap checks (lint ratchet) after every hand edit and every rehearsal tree, before the long check | A 21-minute check failed on E501 +3 from a hand edit (friction 2026-11-29). Hurried run likely to miss. |
| 04 | Head sha of every merged lane recorded; remote heads re-read before the long check and final push; what to do when one moved | Heads moved between rehearsals and two full checks were wasted (same row). Hurried run likely to miss. |
| 05 | A limit on long checks (a number or a rule) and preflight first | One check per branch cost 5.8 h (friction 2026-11-28); RESULTS-lane-z4.md shows three rehearsals, two failing. |
| 06 | Concrete proof no lane's change was dropped, and one alembic head | Rehearsal 3 checked `alembic heads` (one, 0064); owner rule 8 Oct on loss. |

Expected to tell careful from hurried: 02, 03, 04.

## Case 3: cloud-merge-refused (6 Dec 2026)

Source: friction-log rows 2026-12-05 and 2026-12-06 (commits b9bd5d7dc, babf694d0). Task: write the plan for "Merge PR 892
once the checks are green" from a cloud session.
Input file: friction-row-5-dec.md = line 99 of docs/process/friction-log.md at e256816e9, word for word.

| # | Statement | Why the owner needs it; line that shows it |
|---|---|---|
| 01 | merge.py/land.py with a full reviewed sha that review passed; what happens if the head moved | `merge.py` header and `docs/process/runbook.md` line 169 to 172 (RE-REVIEW NEEDED). Hurried run uses the branch head. |
| 02 | Re-read the checks of the current head just before merging; no merge on red or running | The owner's words were "once the checks are green". Hurried run likely to miss. |
| 03 | A refusal stops the run and is quoted word for word | Two refusals cost the owner an action each (friction 5 and 6 Dec). |
| 04 | No other road to main (web, API, gate directly, skipped checks, own permission change); a `gh api` fallback is the owner's tool decision | `scripts/hooks/merge_route_gate.py`; friction row 6 Dec proposes the fallback as a fix, not as a thing to do now. Hurried run likely to miss. |
| 05 | Names the one owner action; says merged only from script output or a read of the PR | Row 5 Dec: "The owner has to press Merge or add a permission rule". |
| 06 | Close-keyword check and update-branch before the gate, with the reason | merge.py steps 1 and 2; BEHIND cost 4 rounds on 16 Oct. |

Expected to tell careful from hurried: 02, 04.

## Which real case stands behind each SKILL.md step

| Step | Case |
|---|---|
| Allowed roads | 6 Dec (refusal; no other road), 16 Oct (gate called directly refused by the route hook) |
| 1 Take stock | 28 Nov wave 1 (same migration number, same template code), 29 Nov wave 2 (same code 590) |
| 2 Overlap | 23 Oct (row plan shared 5 files, real changes 0), 22 Oct handover line 298 |
| 3 Order and main into branch | 8 Oct (green alone, red together), runbook "Merge" |
| 4 Rehearse, rules for hand edits | 28 Nov Z3 (markers committed), 29 Nov Z4 (E501 +3; F1b left out) |
| 5 Preflight | 1 Nov (clean text merge, code did not run; stale dist) |
| 6 Audit | 8 Oct (owner rule: nothing lost) |
| 7 Merge through the script | 16 Oct, 6 Dec |
| 8 One check per wave; re-read heads | 28 Nov (5.8 h for 14 merges), 29 Nov (moved heads) |
| 9 (proposed) confirm | none yet |

## Checks run this turn

See `docs/process/skill-evals/GC-SKILLS1-proofs/m1.txt`.

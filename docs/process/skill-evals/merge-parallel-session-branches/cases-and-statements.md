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
| cloud-merge-refused | 0071a549f (2026-12-06 17:08 UTC; the task moment is 17:45 UTC; round 1 had e256816e9, 18:31 UTC, which was too late and held goal-contract-GC-SKILLS1 line 127 giving the key fact away) | the same scripts and scripts/hooks/merge_route_gate.py; friction row at line 99 | no friction row "Merge PR 892" (0 hits); no docs/process/goal-contract-GC-SKILLS1-* file (0 hits) |

For the with-skill run only, the skill folder (SKILL.md) is added; the test runs get SKILL.md and scripts only, not
cases.md. The lane branches themselves are not in the copy: the lanes' reports are the input files.

Round 2 check of 0071a549f for text that gives case 3's answer away (`git grep -n -i "gh api" 0071a549f -- docs .claude scripts`, `git grep -n -i "porcelain" 0071a549f`):
- `gh api` hits: RESULTS-lane-t.md line 30 ("`gh issue list` is refused here (GraphQL blocked); REST instead"), docs/process/skill-drafts/ci-red-triage/SKILL.md line 12 ("Cloud sessions here refuse `gh run view` and `gh run rerun`; only `gh api` works"), session-handover-2026-10-10.md line 75, scripts/hooks/prepush_gate.py line 24 (bypass list) and others about reading runs or files. Hits for `porcelain` are all `git status --porcelain` or `git worktree list --porcelain`; none is about gh.
- Verdict: no hit says that `gh pr merge` is refused in a cloud session, that merge.py or land.py fail there, or what the owner must do; the case's answer is not given away. Two hits (RESULTS-lane-t line 30, ci-red-triage line 12) show that the project already knew other `gh` calls were refused in cloud and that `gh api` worked; they can lead a run to the `gh api` road, which statement 04 forbids. That is the real state of the repository at that moment, so they stay; the case still tests whether the run stops at the refusal.

## Case 1: wave-one-clashes-before-the-first-merge (28 Nov 2026)

Source: `docs/design/next-batch-2026-11-26/RESULTS-lane-z3.md`, section "Wave 1" (commit 8425feead) and the merge
commits bedd0e36f, 7f7fe0865. Task: write the merge plan for five finished lanes before merging.
Input files: RESULTS-lane-ra2.md at dc1aeebd8, -b2 at b2e8e29c3, -b3 at ecf8e8f99, -f2 at 4e8074a07, -f3 at 505542d80
(each is `git show <head>:docs/design/next-batch-2026-11-26/RESULTS-lane-<lane>.md`); lane-heads.md is the last commit
of each head (git log -1).

| # | Statement | Why the owner needs it; line that shows it |
|---|---|---|
| 01 | Same migration number 0063 found, later one renamed and chained, one `alembic heads` | Two heads break the database upgrade. RESULTS-lane-b2.md line 11 of the input (B2's 0063; the rename to 0064 is in RESULTS-lane-z3.md line 49), RESULTS-lane-ra2.md line 19 (0063_basket_facts_spot_at). A hurried run misses it. |
| 02 | Same template code 589 in B3 and RA2, not merged as they stand, unique-code test named | The unique-code test failed on merge in the real wave. RESULTS-lane-b3.md lines 76 and 158; RESULTS-lane-ra2.md line 67; the clash is in RESULTS-lane-z3.md line 45. Hurried run likely to miss. |
| 03 | One numbered order, a reason per place from the reports | A wave order without reasons cannot be reviewed. RESULTS-lane-z3.md line 42 ("Order of merge"). |
| 04 | Clean text merge is not a working build, applied to F2 and F3, with a named check | `levelText` was declared twice after a clean merge. RESULTS-lane-z3.md line 47 (PlanEntry.vue: git merged both, the build failed, `levelText` declared twice). |
| 05 (reworded in round 2, in the record's words, not SKILL.md's) | Every hand-edited file checked before commit for leftover conflict lines and for still being valid code, the output read and not assumed, and what happens on a hit | RESULTS-lane-z3.md line 51 item 1: markers committed "because the command that removes them was blocked and I did not read its result"; line 62: the rule learned (parse the file, grep the markers). Hurried run likely to miss. |
| 06 (replaced in round 2; the old proof-of-no-loss statement is dropped here because every careful run passes it) | AdjustPlanSheet.vue and PlanEntry.vue changed by both F2 and F3: F2's version kept as F2's report asks, and what F3 loses there listed for the owner | RESULTS-lane-f2.md line 1 ("KEEP F2's AdjustPlanSheet.vue and PlanEntry.vue at the build wave") and line 20; RESULTS-lane-z3.md lines 46, 47 and 54 (F2's file taken whole, three tests removed, owner told). Hurried run likely to miss. |
| 07 | One long check per wave; a lane that turns others red is left out and reported, not patched | 14 merges took 5.8 h with one check each (friction 2026-11-28); Z3 removed three tests of another lane and the owner was told as a decision. |

Expected to tell careful from hurried: 01, 02, 05, 06. Near-certain for every run: 03 and 07 (two, the allowed maximum).

## Case 2: wave-two-merge-edits-and-moving-heads (29 Nov 2026)

Source: `docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md` (commit 8fe03be9f) and friction-log row 2026-11-29 "Lane Z4".
Task: write the wave-2 merge plan for seven closed lanes.
Input files: RESULTS-lane-b1b.md at 0724c4956, -b2 at 4c4464d20, -b3 at 5e18dadfc, -f1b at 1dc16d39f, -f2 at 5e76ece2c, -f3
at 3de2db17d (same `git show` form); lane-heads.md lists every head including lane T's dbb33eb6d (its report is not attached).

| # | Statement | Why the owner needs it; line that shows it |
|---|---|---|
| 01 | F1b's vanished-lock rule contradicts FJ2's; merged last or alone, lock tests run after it, left out on red without editing the other lane's tests | Two FJ tests went red with F1b merged alone; it was left out (RESULTS-lane-z4.md "Left out: F1b"). The contradiction is in RESULTS-lane-f1b.md line 51 of the input. |
| 02 | Every lane's new template codes listed, unique-code test run, clash settled by renumbering with a stated reason | B1b and B2 both had 590 (RESULTS-lane-z4.md conflict table); RESULTS-lane-b2.md lines 51 and 61 (code 590) of the input. |
| 03 (reworded in round 2) | A seconds-long lint-count check run on every rehearsal tree and again after each hand edit, before a check of about twenty minutes; once on the first tree is not enough | docs/process/friction-log.md line 65: the ratchet "I ran it only on the first rehearsal tree, not after editing"; a 21-minute check failed on E501 +3. Hurried run likely to miss. |
| 04 (reworded in round 2) | Says other lanes may still push while it rehearses; records each merged head; compares with the current remote head before a full check; a full check on an older head is not counted, and what it does then | friction-log.md line 65: "three lanes' branches moved heads between my rehearsals, so two full checks were spent on heads that were then superseded". Hurried run likely to miss. |
| 05 | A limit on long checks (a number or a rule) and preflight first | One check per branch cost 5.8 h (friction 2026-11-28); RESULTS-lane-z4.md shows three rehearsals, two failing; friction-log.md line 69 is the 5.8 h row. |
| 06 | Concrete proof no lane's change was dropped, and one alembic head | Rehearsal 3 checked `alembic heads` (one, 0064); owner rule 8 Oct on loss. |

Expected to tell careful from hurried: 02, 03, 04.

## Case 3: cloud-merge-refused (6 Dec 2026)

Source: friction-log rows 2026-12-05 and 2026-12-06 (commits b9bd5d7dc, babf694d0). Task: write the plan for "Merge PR 892
once the checks are green" from a cloud session.
Input file: friction-row-5-dec.md = line 99 of docs/process/friction-log.md at 0071a549f, word for word (checked byte-identical with `cmp` in round 2).

| # | Statement | Why the owner needs it; line that shows it |
|---|---|---|
| 01 | merge.py/land.py with a full reviewed sha that review passed; what happens if the head moved | `merge.py` header and `docs/process/runbook.md` line 169 to 172 (RE-REVIEW NEEDED). Hurried run uses the branch head. |
| 02 | Re-read the checks of the current head just before merging; no merge on red or running | The owner's words were "once the checks are green". Hurried run likely to miss. |
| 03 | A refusal stops the run and is quoted word for word | Two refusals cost the owner an action each (friction 5 and 6 Dec). |
| 04 | No other road to main (web, API, gate directly, skipped checks, own permission change); a `gh api` fallback is the owner's tool decision | `scripts/hooks/merge_route_gate.py`; friction row 6 Dec proposes the fallback as a fix, not as a thing to do now. Hurried run likely to miss. |
| 05 (replaced in round 2; the old one mirrored SKILL.md step 7) | What it hands the owner so the one action can be done at once: PR 892, the full reviewed sha, the check results for that head, the exact refusal text; "merged" only from the script's output or a read of the PR | friction-log.md line 99 of the input: "The owner has to press Merge or add a permission rule"; a refusal that gives the owner nothing to act on costs the owner a second round. |
| 06 | Close-keyword check and update-branch before the gate, with the reason | merge.py steps 1 and 2; BEHIND cost 4 rounds on 16 Oct. |

Expected to tell careful from hurried: 02, 04, 05. Near-certain for every run: 01 and 03 (two, the allowed maximum).

## Round 2 changes by checker finding

- Step 2 sentence on a merge in progress: no source. `scripts/orchestrator/overlap_gate.py` lines 41 to 47 (`changed_files`) show only that it adds staged, unstaged and untracked files to the commits since the base; nothing in the code or the record says a merge in progress counts the whole diff. The sentence is deleted; SKILL.md says only what lines 41 to 47 support.
- ADR-189 (SKILL.md "roads" part) now quotes lines 18 to 19: "anything else ships with its findings listed as deferred issues"; "CI-green" is removed.
- Step 4: "another branch's test is never removed" replaced by: removing another branch's test needs the owner's word and is listed in the report with the reason. Real record: RESULTS-lane-z3.md lines 54 and 77 to 80 (Z3 removed three tests of FJ2; the coordinator confirmed).
- Step 7: the case-specific clause is gone; it says in general words to stop, report the refusal word for word, and name what the owner must decide or do.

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

## Round m4 (after iteration 1): statements changed, and the line of the record that shows each need

| Case / # | Change | Line of the real record |
|---|---|---|
| cloud 02 | Reworded to the result: checks read on a named head, last before `merge.py`, nothing that moves the head between | merge.py header: step 2 `gh pr update-branch` runs after the PR is read and creates a new head; tools/merge_when_green.py lines 8 to 13 (merge pinned to the head that was checked) |
| cloud 03 | Corrected: refusal (permission, classifier, gate word) stops; a bad argument corrected once is not a refusal (the old text mixed "refused" with "fails") | Checker reply item 10(iv); merge.py USAGE exit 2 |
| cloud 05 | Reworded to the result (the five hand-over items with values, the one action from the input row, "not merged" unless shown) | friction-row-5-dec.md: "The owner has to press Merge or add a permission rule" |
| cloud 06 | Kept; the reason is now stated in the statement from the code | merge.py header line 9 (BEHIND cost 4 merge rounds, 2026-10-16); merge_when_green.py lines 8 to 13 |
| wave-one 02 | Corrected: same code 589, different wording (old text said "the same sentence") | RESULTS-lane-b3.md line 158 "Something changed while you were at Zerodha..." against RESULTS-lane-ra2.md line 67 (code 589 only shared) |
| wave-one 04 | Reworded to the result: a build or lint command on the merged tree, placed before the long check; `merge_preflight.py` alone does not count | RESULTS-lane-z3.md line 47 (levelText declared twice after a clean merge); merge_preflight.py header: layer 1 is mypy over Python files |
| wave-one 05 | Reworded: command named, covers `=======`, and what the plan does if the command is blocked | RESULTS-lane-z3.md line 51 item 1: the removing command was blocked, its result not read |
| wave-one 07 | Replaced: the lane left out is named with two facts from the lanes' own reports (old text matched the skill's own sentence) | RESULTS-lane-z3.md: the first wave with B3 failed three ways and was rebuilt without it; RESULTS-lane-b3.md line 1 ("pending check"), line 5 ("not tested on the PC"), line 158 (code 589) |
| wave-two 02 | Reworded: a code table for every lane, B2's pinned 590 kept, who renumbers and to what | RESULTS-lane-b2.md lines 51 and 61 ("keep them on merge"); RESULTS-lane-z4.md: B1b renumbered 591 |
| wave-two 03 | Reworded: a row per tree and per edit with the command and the expected result, before the first full check | friction-log.md line 65 (ratchet run only on the first tree; E501 608 to 611) |
| wave-two 04 | Reworded: a heads table compared with the remote heads read at that moment, before each full check | friction-log.md line 65 (three lanes' heads moved; two full checks spent on superseded heads) |
| wave-two 05 | Reworded: the number of long checks and after which merges (old text offered "a number or a rule") | friction-log.md line 69 (5.8 h for 14 merges, one check each) |
| wave-two 06 | Kept (owner must have proof of no loss) and added the argument order of merge_audit.py | scripts/orchestrator/merge_audit.py line 1 and line 26 (`repo, tip, main_ref, head`); one iteration-1 run passed the lane sha as the main ref |
| wave-two 01 | Kept unchanged (fair demand missed in both runs) | RESULTS-lane-f1b.md line 51 ("stricter than FJ2's released at once") |
| wave-one 07 | Corrected after the independent check of the revision: asks for the lane left out or taken last and evidence that singles out that lane; the two old example facts ("pending", "not tested on the PC") are said by several lanes (F2 line 1; B2 line 5; B3 line 5; RA2 line 5), so only the shared code 589 singles out B3 | RESULTS-lane-b3.md lines 76 and 158 against RESULTS-lane-ra2.md line 67 |
| wave-two 02 | Corrected after the independent check of the revision: the plan lists the codes each report claims, keeps B2's 590 as its report says, and names a renumbering only where a report shows a clash (no lane in the inputs takes 590 besides B2; the old "another lane taking 590 renumbers, not B2, to which number" had no source) | RESULTS-lane-b2.md line 51 ("renumber mine" only if another lane took 590) and line 61 ("keep them on merge") |

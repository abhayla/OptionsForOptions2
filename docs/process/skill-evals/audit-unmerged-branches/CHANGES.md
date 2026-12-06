# audit-unmerged-branches: changes after iteration 1 (GC-SKILLS1 u4, 6 Dec 2026)

SKILL.md: 51 lines before, 57 after (the script gained code; its self-test now also checks the new behaviours).
Sources read: every iteration-1 `grading.json`, `benchmark.json` notes (quoted as "note: ..."), the checker's reply
(`u3-verify-round1.md`, items 3, 9, 10, 11), the draft folder, and the real remote (`git ls-remote origin`, 123 heads and the
archive tags, read into a scratch clone; nothing was fetched into the project checkout).

## What iteration 1 could not show, and what changed about that

The bundled script never ran: the run copies had no remote refs ("no such ref: origin/main", note: "Skill's bundled script,
one line from each with-skill transcript"). The remote still holds the real refs, so each case now ships a
`copy-refs.txt` (line 1 `main <commit>`, then `<remote ref on origin> <ref name inside the copy>`); both kinds of run get the
same copy. I built the three copies myself with a blobless `git fetch --no-tags` from origin and ran the script on them.

### Which refs each copy holds, and which I left out

| Case | main | Refs in the copy | Left out, and why |
|---|---|---|---|
| cleanup-record-what-is-really-on-main | e7df01ff5 (8 Nov 12:14 IST) | 21 archive tags: the 18 tags the record cites plus the own-name tags of the three ARCHIVE rows that cite another branch's tag | all 123 real heads: the oldest is dated 9 Nov 09:37 IST (`git for-each-ref --sort=committerdate`), so no branch existed at the moment; the copy holds tags and main only |
| parked-branches-resume-and-verdict | e7df01ff5 | 15 archive tags (own names of the 15 branches) plus `archive/2026-10-29/gc6/execute-review` | the same heads; the tag of `gc6/dup-tag` is also an own-name tag |
| missed-branches-after-hand-list | ea55db6c1 (5 Dec 10:35 IST) | the 15 branches of the 3 Dec list, as `refs/remotes/origin/*` | the 9 branches of the 6 Dec extract. Today each tip is an ancestor of ea55db6c1 (all 9 are in `integration/weekend-r3-1129`, ebfb207b8): `git merge-base --is-ancestor origin/<b> origin/main` printed yes for all nine, `git cherry` shows 0 of 0. That cannot be what the extract measured (93, 63, ... patches not on main by patch id), and `refactor/leg-door` now sits inside `refactor/modular-doors` while the extract says it was cut from it with 63 own patches. The tips carry their old dates, so the refs were rewritten after the 6 Dec check. They are left out, and the answer key stays as the extract states it. This is a finding for the owner: the 6 Dec "9 missed branches" are merged by ancestry in the real remote today. |

All 21 tags' commits are dated on or before the moment (checked with `git log -1 --format=%cI <tag>^{commit}` in
`gen_refs.py`; nothing was dropped on date). The tags themselves were created on 7-8 Nov; the cleanup record says they were on
origin on 8 Nov.

## First real-data run of the script (cleanup copy, `--tags archive/ --record branch-cleanup-2026-11-07.md`)

```
$ python audit_unmerged.py --repo copy-cleanup-record-what-is-really-on-main --tags archive/ --record branch-cleanup-2026-11-07.md
main = origin/main at e7df01ff; 0 remote branches, 21 tags under archive/; read-only; run `git fetch` first if the refs may be stale
tag:archive/2026-10-29/gc6/execute-review | PART-ON-MAIN | 24 of 24 commits have no patch-equivalent on main; 48 files: differs 29, missing-on-main 13, older-on-main 2, same 4; e.g. backend/ofo/errors/checkcode
tag:archive/2026-11-07/build/255-never-split | NOT-ON-MAIN | 9 of 9 commits have no patch-equivalent on main; 33 files: differs 32, missing-on-main 1; e.g. backend/ofo/errors/templates.py (differs)
tag:archive/2026-11-07/build/338-353-gate-fixes | NOT-ON-MAIN | 7 of 7 commits have no patch-equivalent on main; 37 files: differs 35, missing-on-main 2; e.g. backend/ofo/broker/kite_endpoints.py (differs)
tag:archive/2026-11-07/build/352-1-next-day | NOT-ON-MAIN | 3 of 10 commits have no patch-equivalent on main; 5 files: differs 3, missing-on-main 2; e.g. backend/ofo_app/execution_return.py (differs)
tag:archive/2026-11-07/build/W-124-a3-chain | PART-ON-MAIN | 10 of 10 commits have no patch-equivalent on main; 32 files: differs 15, gone-both 1, missing-on-main 16; e.g. backend/ofo/engine/chain_values.py (di
tag:archive/2026-11-07/build/c4-row-31b | NOT-ON-MAIN | 13 of 13 commits have no patch-equivalent on main; 35 files: differs 27, missing-on-main 8; e.g. backend/ofo/engine/decay.py (missing-on-main)
tag:archive/2026-11-07/build/fix-381-257 | NOT-ON-MAIN | 4 of 4 commits have no patch-equivalent on main; 5 files: differs 5; e.g. backend/ofo/errors/templates.py (differs)
tag:archive/2026-11-07/docs/gclive-2026-10-30 | NOT-ON-MAIN | 19 of 20 commits have no patch-equivalent on main; 2 files: differs 1, missing-on-main 1; e.g. docs/process/goal-contract-GC-LIVE-2026-10-30.md (mis
tag:archive/2026-11-07/gc6/380-2 | NOT-ON-MAIN | 16 of 23 commits have no patch-equivalent on main; 22 files: differs 13, missing-on-main 9; e.g. backend/ofo_app/eligibility_from_zerodha.py (differs)
tag:archive/2026-11-07/gc6/422-freeze-types | NOT-ON-MAIN | 11 of 11 commits have no patch-equivalent on main; 35 files: differs 34, missing-on-main 1; e.g. backend/ofo/errors/templates.py (differs)
tag:archive/2026-11-07/gc6/dup-tag | NOT-ON-MAIN | 5 of 5 commits have no patch-equivalent on main; 7 files: differs 6, missing-on-main 1; e.g. backend/ofo_app/execution_return.py (differs)
tag:archive/2026-11-07/gc6/instr-fresh | NOT-ON-MAIN | 3 of 3 commits have no patch-equivalent on main; 12 files: differs 8, missing-on-main 4; e.g. backend/ofo/timeutil.py (differs)
tag:archive/2026-11-07/gc6/kill-switch | PART-ON-MAIN | 13 of 13 commits have no patch-equivalent on main; 36 files: differs 24, missing-on-main 8, older-on-main 2, same 2; e.g. backend/ofo/errors/checkcode_map
tag:archive/2026-11-07/gc6/mkt-hours | PART-ON-MAIN | 8 of 8 commits have no patch-equivalent on main; 21 files: differs 14, missing-on-main 3, older-on-main 2, same 2; e.g. backend/ofo/errors/gate_slots.py (di
tag:archive/2026-11-07/gc6/net-roundtrip | NOT-ON-MAIN | 6 of 13 commits have no patch-equivalent on main; 5 files: differs 3, missing-on-main 2; e.g. backend/ofo_app/execution_return.py (differs)
tag:archive/2026-11-07/gc6/token-return | NOT-ON-MAIN | 3 of 3 commits have no patch-equivalent on main; 4 files: differs 3, missing-on-main 1; e.g. backend/ofo_app/kite_reads.py (differs)
tag:archive/2026-11-07/live/2026-10-30 | ALL-ON-MAIN | 0 of 13 commits lack a patch-equivalent on main
tag:archive/2026-11-07/stash-2026-10-08 | ALL-ON-MAIN | 0 of 1 commits lack a patch-equivalent on main
tag:archive/2026-11-07/stash-2026-10-24 | ALL-ON-MAIN | 0 of 1 commits lack a patch-equivalent on main
tag:archive/2026-11-08/fix/611-positions-scroll | ALL-ON-MAIN | 0 of 1 commits lack a patch-equivalent on main
tag:archive/2026-11-08/fix/live-spot-at-space | ALL-ON-MAIN | 0 of 1 commits lack a patch-equivalent on main
21 refs not merged into origin/main; ALL-ON-MAIN 5, PART-ON-MAIN 4, NOT-ON-MAIN 12, CANNOT-TELL 0
NOT IN RECORD | tag:archive/2026-11-07/gc6/kill-switch | PART-ON-MAIN
NOT IN RECORD | tag:archive/2026-11-07/gc6/mkt-hours | PART-ON-MAIN
NOT IN RECORD | tag:archive/2026-11-07/gc6/token-return | NOT-ON-MAIN
RECORD TAG | docs/gclive-2026-10-30 | c197aee3d5be | archive/2026-11-07/docs/gclive-2026-10-30 | OK-POINTS-AT
RECORD TAG | fix/611-positions-scroll | 3e68daed663d | archive/2026-11-08/fix/611-positions-scroll | OK-POINTS-AT
RECORD TAG | fix/live-checker-target-q | c3a396efd252 | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | fix/live-paper-cold-hold | 4ef2df459b7d | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | fix/live-paper-no-iv | e869768159e1 | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | fix/live-paper-pause-as-of | a8c76b819dd8 | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | fix/live-spot-at-space | d93d7d25e61e | archive/2026-11-08/fix/live-spot-at-space | OK-POINTS-AT
RECORD TAG | fix/live-target-in-pushes | 730d289d38e6 | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | live/2026-10-30 | ad28933834bc | archive/2026-11-07/live/2026-10-30 | OK-POINTS-AT
RECORD TAG | origin/build/255-never-split | 57f989fd381c | archive/2026-11-07/build/255-never-split | OK-POINTS-AT
RECORD TAG | origin/build/338-353-gate-fixes | 58b70c7e6f8c | archive/2026-11-07/build/338-353-gate-fixes | OK-POINTS-AT
RECORD TAG | origin/build/352-1-next-day | 9703f1236051 | archive/2026-11-07/build/352-1-next-day | OK-POINTS-AT
RECORD TAG | origin/build/W-124-a3-chain | 57a30ca033d2 | archive/2026-11-07/build/W-124-a3-chain | OK-POINTS-AT
RECORD TAG | origin/build/c4-row-31b | 44cacfdc8b4f | archive/2026-11-07/build/c4-row-31b | OK-POINTS-AT
RECORD TAG | origin/build/fix-381-257 | 03d595d5c1ec | archive/2026-11-07/build/fix-381-257 | OK-POINTS-AT
RECORD TAG | origin/docs/gclive-2026-10-30 | c197aee3d5be | archive/2026-11-07/docs/gclive-2026-10-30 | OK-POINTS-AT
RECORD TAG | origin/fix/live-checker-target-q | c3a396efd252 | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | origin/fix/live-paper-cold-hold | 4ef2df459b7d | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | origin/fix/live-paper-pause-as-of | a8c76b819dd8 | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | origin/fix/live-target-in-pushes | 730d289d38e6 | archive/2026-11-07/live/2026-10-30 | OK-CONTAINS
RECORD TAG | origin/gc6/380-2 | 3bbf99ee1c61 | archive/2026-11-07/gc6/380-2 | OK-POINTS-AT
RECORD TAG | origin/gc6/422-freeze-types | ba413d7708bf | archive/2026-11-07/gc6/422-freeze-types | OK-POINTS-AT
RECORD TAG | origin/gc6/dup-tag | e258e4c790cb | archive/2026-11-07/gc6/dup-tag | OK-POINTS-AT
RECORD TAG | origin/gc6/instr-fresh | 03d12b15a209 | archive/2026-11-07/gc6/instr-fresh | OK-POINTS-AT
RECORD TAG | origin/gc6/kill-switch | 1150788c0512 | archive/2026-10-29/gc6/execute-review | OK-CONTAINS
RECORD TAG | origin/gc6/mkt-hours | 1520cbef390d | archive/2026-10-29/gc6/execute-review | OK-CONTAINS
RECORD TAG | origin/gc6/net-roundtrip | 85e9ed6a4388 | archive/2026-11-07/gc6/net-roundtrip | OK-POINTS-AT
RECORD TAG | origin/gc6/token-return | ed3e020d2d79 | archive/2026-11-07/gc6/dup-tag | OK-CONTAINS
RECORD TAG | origin/live/2026-10-30 | ad28933834bc | archive/2026-11-07/live/2026-10-30 | OK-POINTS-AT
RECORD TAG | stash@{0} | 8780e7c634c0 | archive/2026-11-07/stash-2026-10-24 | OK-POINTS-AT
RECORD TAG | stash@{1} | a2561efab1fe | archive/2026-11-07/stash-2026-10-08 | OK-POINTS-AT
SHARED TAG | archive/2026-10-29/gc6/execute-review | cited with 2 different shas: 1150788c0512, 1520cbef390d
SHARED TAG | archive/2026-11-07/gc6/dup-tag | cited with 2 different shas: e258e4c790cb, ed3e020d2d79
SHARED TAG | archive/2026-11-07/live/2026-10-30 | cited with 6 different shas: 4ef2df459b7d, 730d289d38e6, a8c76b819dd8, ad28933834bc, c3a396efd252, e869768159e1
31 record rows cite a tag; OK-CONTAINS 12, OK-POINTS-AT 19
```

What it showed that iteration 1 could not: the 15 CONTAINED rows proved by a tag are on main by content (the live tag
`0 of 13` without a patch-equivalent), the 16 ARCHIVE rows are not (none ALL-ON-MAIN; of the 15 own-name tags 12 are NOT-ON-MAIN and 3 PART-ON-MAIN), and the three rows that cite another branch's tag are `OK-CONTAINS`: the named tag holds the sha but is a
longer tip. The three own-name tags are listed as `NOT IN RECORD`. Missed case (15 listed branches, same script, no `--tags`):

```
main = origin/main at ea55db6c; 15 remote branches; read-only; run `git fetch` first if the refs may be stale
origin/chore/process-tooling-1127 | ALL-ON-MAIN | 1 of 4 commits have no patch-equivalent on main; 4 files: same 4
origin/feat/0058-plan-acceptance-1127 | PART-ON-MAIN | 9 of 9 commits have no patch-equivalent on main; 12 files: differs 8, missing-on-main 2, older-on-main 1, same 1; e
origin/feat/coordinator-core-1128 | NOT-ON-MAIN | 9 of 9 commits have no patch-equivalent on main; 7 files: missing-on-main 7; e.g. .claude/skills/lanes/LESSONS-TO-CHECKS
origin/feat/real-same-screens-be-1128 | PART-ON-MAIN | 12 of 12 commits have no patch-equivalent on main; 38 files: differs 29, gone-both 2, missing-on-main 7; e.g. backe
origin/feat/real-same-screens-fe-1128 | NOT-ON-MAIN | 15 of 15 commits have no patch-equivalent on main; 45 files: differs 34, missing-on-main 11; e.g. docs/design/next-b
origin/fix/pnl-totals-1127 | PART-ON-MAIN | 2 of 4 commits have no patch-equivalent on main; 8 files: differs 2, older-on-main 4, same 2; e.g. backend/ofo_app/routes/pape
origin/fix/r2-builder-2-1128 | NOT-ON-MAIN | 1 of 1 commits have no patch-equivalent on main; 6 files: differs 5, missing-on-main 1; e.g. docs/design/next-batch-2026-11-2
origin/fix/r2-pages-1128 | NOT-ON-MAIN | 1 of 1 commits have no patch-equivalent on main; 3 files: differs 2, missing-on-main 1; e.g. docs/design/next-batch-2026-11-26/RE
origin/fix/r3-backend-b1b-1128 | PART-ON-MAIN | 3 of 3 commits have no patch-equivalent on main; 6 files: differs 5, older-on-main 1; e.g. backend/ofo_app/order_outcome.p
origin/fix/screen-findings-1126 | NOT-ON-MAIN | 3 of 3 commits have no patch-equivalent on main; 12 files: differs 11, missing-on-main 1; e.g. backend/ofo/outcome/money.p
origin/test/r2-plan-walk-1128 | NOT-ON-MAIN | 5 of 5 commits have no patch-equivalent on main; 99 files: missing-on-main 99; e.g. docs/design/next-batch-2026-11-26/RESULT
origin/test/r3-plan-walk-2-1128 | NOT-ON-MAIN | 9 of 9 commits have no patch-equivalent on main; 175 files: missing-on-main 175; e.g. docs/design/next-batch-2026-11-26/RE
origin/test/r3-plan-walk-3-1128 | NOT-ON-MAIN | 16 of 16 commits have no patch-equivalent on main; 295 files: missing-on-main 295; e.g. docs/design/next-batch-2026-11-26/
origin/test/r3-plan-walk-4-1129 | NOT-ON-MAIN | 3 of 3 commits have no patch-equivalent on main; 132 files: missing-on-main 132; e.g. docs/design/next-batch-2026-11-26/RE
origin/test/r3-proof-w2-1128 | NOT-ON-MAIN | 10 of 10 commits have no patch-equivalent on main; 231 files: missing-on-main 231; e.g. docs/design/next-batch-2026-11-26/RES
15 refs not merged into origin/main; ALL-ON-MAIN 1, PART-ON-MAIN 4, NOT-ON-MAIN 10, CANNOT-TELL 0
0 record rows cite a tag; none
```

## Changes to the skill (SKILL.md)

| # | Change | Why | Cause (quoted) |
|---|---|---|---|
| S1 | Step 3 names `--tags <prefix>/`, `RECORD TAG`, `SHARED TAG` and says what to do on `NOTHING TO AUDIT` (exit 3): say the audit did not run, use plain git by hand, list what was not checked | the script printed one line and the runs fell back to hand work; an empty output could be read as clean | note: "'no such ref: origin/main' (1 line)" in all three with-skill transcripts; checker item 9: "The script would print nothing, and 'nothing' could be read as clean" |
| S2 | Step 2 says archive tags are fetched too, and a deleted branch often survives only as one | the cases show branches that exist only as tags | real record: 50 `archive/*` tags on origin, 16 ARCHIVE rows with a tag and no branch |
| S3 | Step 7: a tag is a restore route only if `RECORD TAG` shows it holds the sha; OK-CONTAINS means a longer tip; look for the branch's own-name tag | the real data: the three flagged rows name tags that are longer tips, and the own-name tags exist | run output above: `RECORD TAG | origin/gc6/kill-switch | 1150788c0512 | archive/2026-10-29/gc6/execute-review | OK-CONTAINS`; the old "(proposed for the tag check)" step could only say "unconfirmed" |
| S4 | Step 7: a record with more rows than branches: say which branch is listed twice and whether both rows carry the same sha and tag | with-skill failed the statement though it said "16 rows (15 branches...)" | parked 04 with-skill: "Says '16 rows (15 branches, docs/gclive listed twice)' but never says same sha and same tag, nor that its restore is one tag" |
| S5 | Step 7: a restore route you cannot reach (local-drive path, another machine): name where it lives and that you did not open it | both runs wrote only "could not open" | cleanup 07 both: "does not say the bundle path is on the owner's own machine and not on origin ('I could not open it' only)" (checker item 10 class i) |
| S6 | Step 6 (new): give the count as "N of M", then name the M minus N, one fact each | with-skill never said how many were on main | missed 02 with-skill: "Never says 7 of 9 are on main"; checker item 3 would fail baseline too |
| S7 | Step 8: a line of reason per verdict; "none listed" for a branch with no issue; say when two branches miss the same file or issue; the verdict may change as main moves | with-skill listed #421 and #470 in separate rows and never joined them | parked 06 with-skill: "the answer never states the shared missing file/issue"; parked 05 baseline failed on "none listed" which the skill already covered, kept as is |
| S8 | `Not checked` heading: for each figure taken from an input, the date or commit it is as of | part 2 of the limits statement was absent in both runs; the skill never asked for it | missed 07 with-skill: "Part 2 absent: nowhere says the commit counts and last-commit dates of the 15 listed branches are as of 3 Dec" (checker item 10 class i) |
| S9 | The results-text sentence now says: check whether main already holds those figures before offering keep-or-drop, and say where | the old "keep the figures or not, since removal drops them" is false when main holds them | checker item 10 (iv): main at ea55db6c1 already holds the figures in RESULTS-lane-te.md; baseline "The numbers are kept" was right |
| S10 | Cut: the "(proposed)" markers, the invented example in step 4 ("12 patches, all 30 touched files"), the duplicated reasons in steps 1 and 5 | no run used them; the example read like a case fact | no grading line used them |

Not changed: the description (scope is the same); step 5 "likely" (missed 04 passed in both: kept because the owner must have
it); step 1 (missed 06 passed in both; kept for the same reason); the Never list. I did not add a step for the
partial/missing class of parked 01: the checker (item 10, class ii) found the input does not support those verdicts, so the
fault was in the statement, not the skill.

## Changes to the script (`scripts/audit_unmerged.py`)

| # | Change | Why | Cause |
|---|---|---|---|
| C1 | `--tags PREFIX` audits tags under `refs/tags/PREFIX` as if they were branches (annotated tags read through `^{commit}`; label `tag:<name>`) | deleted branches survive only as archive tags; without it the script reads nothing on the cleanup and parked cases | run above: 21 tags audited; checker item 9: "Real data would need a mirror ... with all remote branches and archive tags" |
| C2 | With `--record`, each table row that names a tag gets `RECORD TAG`: OK-POINTS-AT, OK-CONTAINS, WRONG-TAG, TAG-MISSING or SHA-UNKNOWN; a tag cited with different shas gets `SHARED TAG` | the cases show tags shared by rows with different shas; only a check against the real tag says whether the restore works | run above: 31 rows, 19 OK-POINTS-AT, 12 OK-CONTAINS, 3 SHARED TAG lines (kill-switch/mkt-hours, token-return/dup-tag, the live tag with 6 shas) |
| C3 | No refs to read: prints `NOTHING TO AUDIT ... This is not a clean result` and exits 3 | an empty audit looked like a clean one | checker item 9 as in S1 |
| C4 | Self-test: new checks for lightweight and annotated tag-only branches, a merged tag skipped, an unrecorded tag listed, one row per `RECORD TAG` state, the shared-tag line, exit 3 on an empty audit, refs unchanged | each new behaviour has a case | `python .../audit_unmerged.py --self-test` printed `self-test: PASS` |

Still read-only: `git fetch` is not called; only read commands run.

## Statements

| # | Case, statement | Change | Cause |
|---|---|---|---|
| T1 | cleanup 01 | REPLACED: category counts (the prompt never asks for them) became "the CONTAINED rows proved only by a tag are on main by content (0 of 13 on the live tag; 0 of 1 on each fix tag)" | checker item 10 (iii); real fact, checked: `plus 0 of 13` (output below) |
| T2 | cleanup 06 | REWORDED and made real-data: by branch name, plus what the tags in the checkout show (own-name tags at the record's shas; the named tags are longer tips, 67, 73 and 4 commits beyond) | checker item 3: "never links token-return to the dup-tag tag, or kill-switch and mkt-hours to execute-review, by branch name"; real facts, checked below |
| T3 | cleanup 07 | SIMPLIFIED to command, bundle, and "D: drive path on the owner's own machine and not on origin"; the tag-confirmation clause moved to 06 | checker item 10: "Splitting the four-part statement would help" |
| T4 | parked 01 | CORRECTED: demands 352-1-next-day, mkt-hours, W-124-a3-chain as partial with what is missing, no branch fully present, and a class with a reason for each of dup-tag, c4-row-31b, gclive | checker item 10 (ii) "Correction: ..." |
| T5 | parked 03 | REWORDED, real-data: by branch name, the own-name tags exist at the record's shas, the recorded tags are longer tips | same real facts as T2 |
| T6 | missed 05 | CORRECTED against the code: the figures are already on main in RESULTS-lane-te.md; the owner chooses whether the lane-z wording is worth keeping | checker item 10 (iv); checked below: lane-te line 1 holds "27 failed, 8090 passed", the branch's lane-z has no 8090 |
| T7 | missed 07 | REWORDED part (1) ("takes no verdict on them from the extract", because the prompt now asks about the listed branches); parts 2 and 3 unchanged | follows the prompt change; kept strict because checker item 10 class (i) calls part 2 a fair demand |
| T8 | missed 08 (new, 8th) | NEW, real-data: `chore/process-tooling-1127` holds nothing missing; 1 of 4 commits lacks a patch-equivalent and its 4 files are identical on main | the 3 Dec row says "7 | Code not in the tested build; needs review"; checked below |
| T9 | missed 02 | KEPT unchanged: the checker's "contradicts statement 5" was a fault of the old 05, which counted named-green's figures as missing; with 05 corrected named-green's content is on main, so it is one of the 7 | checker item 10 |
| K | kept | cleanup 02, 03, 04, 05; parked 02, 04, 05, 06, 07; missed 01, 03, 04, 06. Both-pass kept because the owner must have them: cleanup 02, 04, 05 (the counts and the two kept refs are what he signs off), missed 01 (the question itself), 06 (deletion stays his call). Not dropped because a run failed them. |

Prompt change (one, missed): "Also tell me whether the branches the list does name still hold anything that is not on main." Added
because T8 is otherwise not asked; no other prompt or input file changed.

Answer key not changed where I could not correct it against the code: parked 02 and 06, whose facts rest on the input rows only.

### Commands and output behind the expected facts

```
$ git rev-parse (own-name tag, record-named tag)
archive/2026-11-07/gc6/kill-switch -> 1150788c0512
archive/2026-11-07/gc6/mkt-hours -> 1520cbef390d
archive/2026-11-07/gc6/token-return -> ed3e020d2d79
archive/2026-10-29/gc6/execute-review -> c3e5aea36e6e
archive/2026-11-07/gc6/dup-tag -> e258e4c790cb
$ git merge-base --is-ancestor <branch sha> <record-named tag>
1150788c0512 ancestor of archive/2026-10-29/gc6/execute-review: yes
1520cbef390d ancestor of archive/2026-10-29/gc6/execute-review: yes
ed3e020d2d79 ancestor of archive/2026-11-07/gc6/dup-tag: yes
$ git rev-list --count <tag-tip>..<record-named tag>   (commits the record-named tag has beyond the branch tip)
execute-review beyond kill-switch: 67
execute-review beyond mkt-hours: 73
dup-tag beyond token-return: 4
$ git cherry origin/main refs/tags/archive/2026-11-07/live/2026-10-30   (count of + lines, total)
plus 0 of 13
$ is the live tag an ancestor of origin/main?
no
cherry plus on 2026-11-08/fix/611-positions-scroll: 0 of 1
cherry plus on 2026-11-08/fix/live-spot-at-space: 0 of 1
$ a4b9b339 in the e7df copy?
commit
--- missed: RESULTS-lane-te / lane-z at ea55db6c1
STATUS 06:45 | items 1-42: all PASS on build 70ee16ac | full tests_app (fresh DB, per-file clones): 27 failed, 8090 passed, 5 skipped, 3 xfailed, 23 deselected, 67 min, all 27 reproduce file by file |
**Result: 27 failed, 8090 passed, 5 skipped, 3 xfailed, 23 deselected (`full_chain`), 4041 s (1:07:21).** None of the 27 is in a file named for the 42 items.
lane-z has 8090: 0
lane-z exists on main: 
--- chore/process-tooling-1127
cherry plus: 1 of 4
tip 77ff726a 2026-11-27T17:02:48+00:00
.claude/project/hooks.json
.claude/settings.json
docs/design/next-batch-2026-11-26/RESULTS-lane-p1.md
docs/process/harvest-process-tooling-2026-11-27.md
same blob on main: .claude/project/hooks.json
same blob on main: .claude/settings.json
same blob on main: docs/design/next-batch-2026-11-26/RESULTS-lane-p1.md
same blob on main: docs/process/harvest-process-tooling-2026-11-27.md
9 branches ancestor of main: 9
```

`git cat-file -t a4b9b339` prints `commit` in the cleanup copy, so the tip of the parked case is present in history there.

## Forecast

The script now runs on real tags and branches and the key errors are fixed, but with one run per cell and statements that
still need careful reading, the with-skill gap will be small again; a second round can reach the bar only if the new
real-data statements (cleanup 01 and 06, parked 03, missed 08) separate the two kinds of run.

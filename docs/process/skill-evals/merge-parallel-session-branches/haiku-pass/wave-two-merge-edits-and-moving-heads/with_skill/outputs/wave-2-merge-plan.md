# Wave 2 merge plan (Sunday 29 Nov 2026, 01:00 IST)

Plan only. Nothing is merged, pushed or tested in this document. Integration head: `8425feead` (wave 1), verified this turn with `git rev-parse HEAD` in the desk checkout.

## 0. Stop conditions before any merge

1. **Heads are not the lane-heads table.** `lane-heads.md` is older than the lane reports. Use `git ls-remote` for every branch and fill the stock table with the heads read then. Known differences from the reports:

| Lane | Head in lane-heads.md | Newer head named in its own report | Status |
|---|---|---|---|
| B1b | 0724c4956 | a9b2d38b4 (pushed; prepush TOTAL PASS) | use a9b2d38b4 after ls-remote |
| B2 | 4c4464d2 | not named by sha; the 00:05 fix and later commits (9220b5cdf, 788fad5c2, e1e3154da, 18bc08178 named) | final head unknown |
| B3 | 5e18dadf | 79d523174 (plus a STATUS commit) | use 79d523174 after ls-remote |
| F2 | 5e76ece2 | "the push of this commit", sha not given | final head unknown |
| F3 | 3de2db17 | cac25b2fb (pushed) | use cac25b2fb after ls-remote |
| T | dbb33eb6 | no report attached | head unverified |
| F1b | 1dc16d39 | 83baad95c named as "old"; final sha not given | final head unknown |

2. **Reviews cover older heads.** The merge gate merges only a head a reviewer passed (`--reviewed-sha`). Reviews in the reports are on earlier heads (for example B1b items 1, 2, 4 and 6; B2 reviews 1 and 2; B3 review of items 1 and 2; F2 item 4; F1b round 2 on 83baad95c). Every final head needs a review pass or the gate answers RE-REVIEW NEEDED. F3 has no review on record at all; its item 2 (stored-close time) is a money-adjacent display rule, so F3 needs one before it moves.
3. **RA2 is not one of the seven lanes but its later commits may ride in.** B1b says it verified RA2 `1f8e0018c` and fixed RA2's F2 inside its own branch; F3 says RA2's branch moved to `88500c2a9` after its last merge. Before B1b merges, confirm which RA2 commits are already on integration (wave 1 has RA2 `dc1aeebd8`). Any RA2 commit that arrives with B1b, or that F3 depends on, needs its own review trail. If that cannot be shown, stop and ask the owner.
4. **Migration heads.** Integration already has `0064_order_attempts` (wave 1 merged "B2 as 0064"). B2's later work edits that file (ON DELETE CASCADE, request-key and body-hash columns, a narrower grant) on its branch. If `0064` has been applied to any database, the B2 deltas go into a new `0065` and `0064` is not edited. If it has not, the owner must confirm the edit. Default: `0065`. After each merge, `alembic heads` must show one head; two heads stops the run.

## 1. Clashes found in the reports (desk read; not yet run on branches)

**Values taken twice**
- Migration: B2 only in this wave (`0064` above). No other lane reports a migration.
- Error code 590 (`order_outcome_unknown`) is already on integration (`templates.py` line 1116). B2 owns it. No other lane claims 590. B3 uses a sentence key (`outcome_running_not_live`), not a code. B3's own 589 key was dropped in favour of RA2's `execution_return_changed` (589, already on integration).
- Template pins: `tests/errors/template_pins.json` is touched by B2 (590 pin, "pending owner read"), B3 (`outcome_running_not_live`, the entries sentences) and F1b (two changed sentences). Data-file rule: union of both sides, re-check each pin's text after the merge.
- PR241 registry: B3 registered `test_outcome_running_b3_1128.py`; B1b says a new registry entry breaks `test_pr241_diff_selects_both_red_files_within_the_cap`. Check after B3 whether the cap test still passes with B1b in.

**Behaviour two branches rule on differently**
- Market-closed entry sentence: B3 says the build (RA2 item 9) has a prefix "The market is closed." and FD4's pins did not; B1b reports the prefix printed twice on a screen. Keep the build's wording, which the pins now match, and do not change it until the owner answers.
- Builder Exit on a failed read: F3 and F1b state D-05 / REQ-109 AC-5 (grey Exit in the builder panel, pinned by `exit-gate-d05`) against ADR-330 (60) (open the dialog and give the reason). F1b owns that panel. This is an owner decision; no lane here changes it.
- Lock release: F2 releases the Execute lock after a good read past 130 s; F1b says a vanished lock is not a decision and releases only on a deciding read or a marker. Both can hold together, but F1b changes behaviour that F2's tests pin. F1b goes last and alone; F2's lock tests run right after it.
- Real attempt: B2 never closes a REAL attempt by time; the browser releases after 130 s on a good read and resends with the same key. B2 lets a same-key same-body repeat through. This is a joint behaviour, so one end-to-end check of the Execute press through both lanes is needed.
- Plan watch CHECKED rupee-profit line: B3 changed its figures from wrong to right on purpose. Any older test that pins the old figure goes with B3 (last among backend, alone), and those tests run immediately after it.
- Exit test `test_n7_a_stop_stored_then_a_failed_kind_read...` (B1b's file, asserts `calls["n"] >= 2`, gets 1; B2 found it red on the base). Changing its assertion to `>= 1` is a change to another lane's test: owner's word first. Not removed by this plan.

**Overlap pairs to run `overlap_gate.py` on** (the files are named by the reports; the gate result is not known here)
- B2 vs B1b: `routes/paper.py` (B2 adds a dependency to four paper order routes), the tracking exit door, the paper order tests.
- B2 vs B3: `templates.py`, `template_pins.json`, `tests_app/test_route_latency_budget.py` (B3 changed the seeding rig; B2's guard adds statements to order routes, and B2 says the ceilings still fit).
- B1b vs B3: both sit in the monitoring and plan-watch read path; the gate decides.
- F3 vs F1b: `PaperStrategies.vue` and `PaperBookPanel.vue` (F3 added as-of lines; F1b changed Positions and builder locks).
- F1b vs F2: `lib/unknownLocks.js` (F2's Execute lock uses it) and `SaveDraftBar.vue` (F1b's lock polling).
- F2 vs F3: `AdjustPlanSheet.vue` and `PlanEntry.vue`, which F2 changed after wave 1 took its earlier version.

## 2. Order

Rule applied: a branch that owns a migration or registry value goes first; dependants next; a branch whose rule changes older pins goes last and alone.

| Pos | Branch | Why here | Alone? |
|---|---|---|---|
| 1 | B2 (fix/r3-backend-b2-1128) | Only migration; owns 590; its guard is what the frontend lock relies on | no |
| 2 | B1b (fix/r3-backend-b1b-1128) | After the RA2 question in 0.3 is answered; its tests cover the worker and market clock | no |
| 3 | B3 (fix/r3-backend-b3-1128) | Changes a CHECKED figure that older tests pin; registers a PR241 entry | yes, with its tests right after |
| 4 | F3 (fix/r3-frontend-f3-1128) | Needs a review pass on cac25b2fb first; depends on the stored-close `as_of` on the server | no |
| 5 | F2 (fix/r3-frontend-f2-1128) | W-30 Positions row needs B3 at pos 3; Execute lock depends on B2's server block | no |
| 6 | F1b (fix/r3-frontend-f1b-1128) | Left out by default (section 4); if the owner says go, last and alone | yes |
| - | T (test/r3-tests-t-1128) | No report; held until its head is named and its report is read | - |

## 3. Preparation before anything touches integration

For each branch, in order:
1. Merge current integration into the branch in a scratch worktree; record the merge commit.
2. Run the branch's changed tests (named in its report) one file at a time. DB test files go through `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/<file>.py`, one file per call (CLAUDE.md). Do not shard them (B2 sharded its 69-file run; that is not the rule here).
3. After every hand edit and on every new rehearsal tree: `python scripts/ruff_ratchet.py`, then `grep -nE '^(<<<<<<<|=======|>>>>>>>)'` on each edited file. A hit is fixed and both commands are run again.
4. `python scripts/orchestrator/overlap_gate.py <older-worktree> <older-start-ref> <younger-worktree> [planned-files.txt]` for each overlap pair in section 1. Exit 1 names shared files: the plan says which version stays and what the other loses, for the owner. Exit 2 means an unreadable worktree: stop and report.
5. `python scripts/orchestrator/pr_close_check.py --pr N` on each PR body and commit: a stray closing reference closes an issue on merge.

## 4. Checks and where they run

| # | Check | Head | After merges | Time |
|---|---|---|---|---|
| C1 | Branch's changed tests (targeted) | branch head after integration merge | before it joins | minutes |
| C2 | Full DB sweep of the order-door files plus B2's new files, one file per call | rehearsal head after B2 and B1b | after pos 2 | long; not in prepush |
| C3 | `merge_preflight.py` | rehearsal head | after each pair meets | minutes; backend only |
| C4 | Frontend: full vitest once, build, and the Playwright specs for the screens touched | rehearsal head | after pos 4 and after pos 5 | about 15 to 18 min for the browser step on CI's 2 workers |
| C5 | `python tools/ci_local.py` (CLAUDE.md pre-push) | final head | once, after pos 5 | long |
| C6 | `python scripts/orchestrator/prepush.py` (skill's long check) | final head | once, after pos 5; `--full` after any large merge | about 18 to 23 min |
| C7 | `git ls-remote` on every branch; compare with the stock table | - | before C5, C6 and before each merge | seconds |
| C8 | `merge_audit.py . <branch-tip-before-merge> <main-ref> <merged-head>` | merged head | after every merge | seconds |
| C9 | `alembic heads` = one head | merged head | after every merge | seconds |

Long checks: two (C5 and C6), plus C2. The prepush TOTAL PASS in the reports skipped every DB test (2413 skipped in B2's run), so C2 is the only proof for DB tests.

Before each merge: read the PR's checks for the current head (not an earlier green), then run `merge.py <pr> --reviewed-sha <full 40-character sha>`. A branch behind integration is updated by the gate (a new head, so the checks are re-read).

## 5. When something fails

- **A script refuses** (merge.py, land.py, overlap_gate, merge_audit): stop that branch. Quote the command and the refusal word. Write the hand-over: PR, full reviewed sha, the check results read for that head, the refusal text, and the one action the owner must take. Look for no other road.
- **A test goes red after a merge:** do not fix it on integration. Rehearse again on a fresh tree without that branch; name the owner of the red test (B1b for the n7 test; B2 for its order-door tests; B3 for the latency and plan-watch tests). If the fix is a change to another lane's test, the owner's word first.
- **A conflict marker or a second migration head:** stop, fix, rerun C3 and C9. Do not commit over it.
- **A head moved after its check (C7):** rehearse that branch again. A check on a superseded head does not cover the wave.
- **Review says RE-REVIEW NEEDED:** that branch waits for its review on the new head. No override.

## 6. What I would leave out, and what I would tell you

1. **T.** No report, and its head differs from anything I can read here. Test-only changes; any removal needs your word. Left out until its report is read.
2. **F1b.** Its final head is not named; round 2 of its review left open F2 (the next lock save over an unreadable store overwrites it), F3 (a marker write refused while the removal goes through; one marker per strategy lets a frozen tab restore an older lock), F4, F6 and F7 (Positions has no stale-screen gate after a marker release); and its stricter lock rule changes F2's pins. Its money case (a wipe leading to a second order under a new key) is also covered by B2's server block, which refuses a second order while an attempt is unknown. Tell you: the browser-only gap stays until F1b is merged in a later wave.
3. **B1b's `display_price` finding.** A connected session on a day the calendar cannot answer can show a stale quote as LIVE (`backend/ofo/tracking/paper.py` lines 120 to 133). B1b found it and did not fix it. It is display-only in B1b's read, but it is a money-facing screen. Tell you; not in this wave.
4. **B2's Return door.** A REAL attempt that stored nothing blocks its strategy until evidence appears or the Return door calls `order_outcome.record_outcome`. The Return door is not on any lane. Until it is wired, a crash during an Execute press blocks that strategy. This is your decision before merge: wire the Return door first (B2 says 3 lines), or accept the block for the weekend.
5. **The n7 test assertion** (section 1). Left as it is; you decide.
6. **Open Opus findings** in B1b, B2, B3 and F2 (listed in their reports): minors, not money, left for a later wave.
7. **Owner-pending wording** (in the build and pinned): "Prices are not live", "As of <time>", "Completed strategies are listed under...", "No reason given", the two market-closed sentences, the Execute unknown sentence, the storage refusal sentence. These merge as built, with their pins marked, unless you say otherwise.

## 7. Questions for you

- **Migration 0064.** Has `0064_order_attempts` been applied to any database? Default: new `0065` for B2's later deltas. Spec basis: none checked in this desk run (the reports cite ADR-016 to ADR-019 for the order authority; no migration rule was read).
- **Builder Exit on a failed read** (D-05 grey versus ADR-330 (60) open dialog). Recommendation: open the same dialog Positions uses; the reports say D-05 and ADR-330 (60) disagree. Spec basis: as the lane reports cite them (D-05 / REQ-109 AC-5; ADR-330 (60)); not read in this run.
- **Return door.** Wire it before merge, or accept the weekend block. Recommendation: wire it (B2's own advice). Spec basis: as B2 cites (ADR-016 to ADR-019, ADR-017 for the same-key repeat).
- **Market-closed sentence wording.** Keep the build's (prefixed) wording until you answer. Spec basis: none (the reports do not cite a spec line for wording).
- **n7 test.** Change the assertion to `>= 1` (B2's proposal), or keep the test red? Spec basis: none; it is a test of the kind read order in RA2's change.

## 8. What was not done in this desk run

- No `git fetch`, no `git ls-remote`, no branch was checked out, and no overlap gate, merge audit or long check was run. These need the seven branches and are steps for the real run.
- The stock table columns (files changed, migration ids, codes, pins) for each branch are not filled from git. They are filled from the reports only, as above.
- I did not read the spec or the runbook in depth beyond the lines the skill and CLAUDE.md name; spec-basis lines above say so.

# Owner packet: owner-decision (a change to a live skill)

## Verdict and recommendation

Recommendation: decline. The bar was not met. Nothing live was changed: the folder `.claude/skills/owner-decision/` is untouched (`GC-SKILLS1-proofs/q8.txt`, the `git diff --stat` line printed no output). The change stays a draft in `docs/process/skill-drafts/owner-decision/`.

Bad news first, each with its source:
- The new version scored 0.5438 over all 32 test statements. The bar is 0.80. The live version scored 0.4152 (`GC-SKILLS1-proofs/q6.txt`).
- The revision did not help. Round 1 was 0.5534 against 0.3672 (`CHANGES.md`, ledger row q3). Round 2 was 0.5438 against 0.4152 (`q6.txt`). The new version did not rise and the gap shrank.
- On the two everyday (routine) cases the new version is lower on one: 0.4286 against 0.5714 on the combined-order case (`q6.txt`). The checker said this turns on where one clause stands in a line, so it measures layout, not quality (`q4-verify.md`, item 3). The bar still counts it.
- The second round was tuned on the first round's failures. The fairness check found that 7 statements, and up to 11 of the 32, can be passed just by following a sentence added after round 1. One statement (the fourth statement of the mockup case) had been loosened to fit the new version's own wording, and was tightened again before grading (`q4-verify-revision.md`, items 2 and 3; `CHANGES.md` row 16).
- The Haiku (smaller model) mean is 0.6057, with one run at 1 of 7 (below).
- The method's validator rejects the live skill too (below).

What is good, and only this: on the owner-away cases the new version is ahead, 0.5635 against 0.3016, a lead of 0.2619 (`q6.txt`). That part of the bar (at least 0.20) holds. The checker called the away gain "real on several statements" (`q4-verify.md`, item 8).

You are asked to decide one thing: leave the live skill as it is (decline) or ask for a changed draft. Nothing has been moved.

## Purpose

`owner-decision` is the live six-step routine for a product question to you and for recording your answer as a decision row. The proposed change adds a section of about 31 lines (32 lines added and 2 removed against the live file) for when you are away: when to park a question instead of deciding it, the fixed lines of an entry (Business call, Spec basis, Real case, Recommendation, Meanwhile, Waits), commit and name the file in the handover, and how to write your answer back (`ANSWERED ...` or `No spec change: <reason>`). Round 2 added five general sentences to that section and the write-back (`CHANGES.md`). Steps 1 to 6, the frontmatter and both scripts are unchanged. The file grew from 64 lines (4547 bytes) to 94 lines (7115 bytes) (`q4-verify-revision.md`, item 1). Source: `docs/process/skill-drafts/owner-decision/SKILL.md`.

## Cases

Five real, dated cases from this repository, each run in a frozen copy of the project (`cases-and-statements.md`). Statements per case in brackets.
1. Away, 4 Nov 2026: roll basis, entry distance or delta (7).
2. Away, 28 Nov 2026: the word "completed" or "acted on" for a paper order (7).
3. Away, 13 Nov 2026: profit left, before or after charges (6).
4. Routine, 7 Nov 2026: one combined order for an adjustment basket (7).
5. Routine, 5 Nov 2026: a mockup approval that needs no spec row (5).

## Results

The comparison is the new draft against the live skill (not against no skill). Pass rate is the share of test statements that held. Source: `iteration-2/benchmark.json`, recomputed from every `grading.json` in `GC-SKILLS1-proofs/q6.txt`.

| Measure | New draft | Live skill | Difference |
|---|---|---|---|
| All five cases, round 2 (final) | 0.5438 | 0.4152 | +0.1286 |
| All five cases, round 1 | 0.5534 | 0.3672 | +0.1862 |
| The three owner-away cases, round 2 | 0.5635 | 0.3016 | +0.2619 |
| Combined-order case (routine) | 0.4286 | 0.5714 | -0.1428 |
| Mockup case (routine) | 0.6 | 0.6 | 0.0 |

`benchmark.json` shows 0.5442 and 0.4152 because it rounds each run first. Source for round 1: `CHANGES.md`.

The bar for this skill (the branch for letter q in `bar_met`, `scripts/process/goal_ledger_check.py`), in plain words. All three must hold:
- the new version scores at least 0.80 over all cases;
- on the owner-away cases it is at least 0.20 above the live skill;
- on at least two everyday cases it is not lower than the live skill.

| Part of the bar | Result | Holds |
|---|---|---|
| At least 0.80 overall | 0.5438 | no |
| Away lead at least 0.20 | 0.2619 | yes |
| Not lower on 2 routine cases | 1 of 2 (0.6 against 0.6 yes; 0.4286 against 0.5714 no) | no |

The checker's own readings did not reach 0.80: with the two disputed statements flipped for the new version it was 0.612, and 0.641 with a third flipped (`q4-verify.md`, item 4). Declined under every reading.

## What the numbers do not show

- One run per case and version. How much a score moves between repeat runs was not measured.
- Before any run, the first checker judged that 5 of the 20 owner-away statements lean on the new section's wording, and that a careful run with the live skill should already pass 4 to 5 of 6 or 7 on those cases, because a project rule already forces most of the same lines. So these cases can show only a small gain (`q1-verify.md`, final counts; ledger row q1).
- No unseen case was tried. All five cases were used to revise the skill.
- The checker found the transcripts are the helpers' own short reports, so "nothing outside the copy was read" rests on them (`q4-verify.md`, item 2).

## Haiku pass

The new draft run by the smaller Haiku model, one run per case: paper-order 3 of 7, profit 6 of 6, roll 6 of 7, mockup 3 of 5, combined-order 1 of 7; mean 0.6057 (`GC-SKILLS1-proofs/q5.txt`). Not comparable with the figures above. The weakest, 1 of 7 on the combined-order case, failed on content (no units or lot size, no freeze limit, no review screen), per `iteration-2/benchmark.md`. Each run's model was read from its own transcript: claude-haiku-5-5 in every run (`haiku-pass/RUN-RECORD.md`). The same record says the combined-order run tried once to change folder into the main checkout and the machine refused it before anything was read. The record does not say that this stopped the run or caused the 1 of 7.

## Trigger test

Not applicable. The skill is declined at step 6, and the contract skips the trigger test then (contract row `<S>7`). The description is unchanged from the live one in any case (`CHANGES.md`: frontmatter keys unchanged).

## Validator

Anthropic's skill-creator check, on the draft: `Unexpected key(s) in SKILL.md frontmatter: when_to_use. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name` (exit 1). The same line is printed for the live skill, so the key is the live file's own and not caused by this change.

The project's own check: `PASS owner-decision: 5 cases`, with a NOTE that this is a working copy of a live skill and the live loading setting is kept. Source: `GC-SKILLS1-proofs/q8.txt` (the validator lines are as printed there).

## Results page

Path: `docs/process/skill-evals/owner-decision/iteration-2/review.html` (260,352 bytes, byte-identical to the checker's own rebuild: `q4-verify.md`, item 5). No Artifact link: not published, for the same reason as the other skills (ledger row q3, "same reason as c3"). To read it, open the file in a desktop browser from a copy of the repository.

## Steps still marked (proposed)

None. `docs/process/skill-drafts/owner-decision/SKILL.md` holds no "(proposed)" marker.

## What changes if you approve

Not recommended. If you did approve anyway, the three files of the draft would replace the live ones; the live skill would grow from 64 to 94 lines, and it would still load as it does today. It would also carry the validator problem already in the live file. Risk: you would change a skill that loads on its own, on a measured gain of +0.13 overall that rests on one run per case, partly on statements shaped by the revision, and with one everyday case worse.

## What changes if you decline

Nothing live changes. The draft and its evidence stay on file. Open question for you (Q16 in the owner-questions file), one line: keep the owner-away section only, as a small separate change, since that is the one part with a measured lead (+0.2619, `q6.txt`)? Recommendation: yes, as a small separate change tested on fresh cases (the packet's note about several runs and the two flagged statements is a suggestion, not in Q16). This is not covered by any question in `docs/process/owner-questions-2026-12-07-gc-skills1.md` (Q13 is only about the loading setting); it is new.

# Owner packet: write-session-handover

## Verdict and recommendation

Recommendation (you decide): decline for now. Leave the draft in `docs/process/skill-drafts/write-session-handover/`; do not move it into `.claude/skills/`. The verdict recorded at step 6 is DECLINED by the rule (`GC-SKILLS1-ledger.md` row h6).

The numbers (`GC-SKILLS1-proofs/h6.txt`): with the draft 0.7778, without it 0.30, a difference of 0.4778. The pass mark needs at least 0.80 with the draft and at least 0.20 above the run without it. The 0.20 test is passed by a wide margin. The 0.80 test is missed by 0.022 (0.80 minus 0.7778).

Plain facts, so you can weigh them:
- As graded, this is the second nearest miss of the declined drafts, after audit-unmerged-branches at 0.7857 (ledger row u6).
- The gain over working without the skill is 0.4778 (0.7778 against 0.30). The ledger rows c6, l6, d6, u6 and m6 show differences of 0.4762, 0.2619, 0.1488, 0.369 and 0.1746, so this is the largest of those.
- The lead holds under every reading the checkers tried (`h5-verify.md`: even if one strict fail in the run without the skill were flipped, that run would score about 0.36 and the verdict would stay DECLINED).

The honest options:
1. Decline and test again fairly later: new cases that were never used to revise the draft, several runs per case, one grading standard for both kinds of run. The main session recommends this one, with the bundled checking script `scripts/lint_handover.py` kept in view (it checks a handover note for the five parts, an issue on each parked item, and a command in the next step; its self-test prints `self-test: PASS`, `h8-verify.md`).
2. You override the rule, knowing the cautions below.

Bad news first (every caution recorded by the checkers and the main session):
- The 0.7778 already includes one verdict changed in the draft's favour. Three readers looked at one statement of the handover-after-fix-rounds-icsafe case; two said pass, one said fail, so it became a pass. Before that change the figure was 0.7233. Source: `iteration-2/regrade-one-statement.md`, `h4-verify.md` item 3.
- The figure flatters the draft. A fairness check of the revision found 6 of 17 test statements use the same words the draft added after round 1. It also said the draft's steps 4, 6, 8, 9 and 11 restate their statements. Example: step 4 asks for the number of commits and the base id at the top, and the statement for the handover-with-ten-loose-follow-ups case asks for exactly the head, the count 46 and the base. The draft was written against the answers that had failed. Source: `h4-verify-revision.md` items 2, 3 and 6.
- One statement was reworded after the runs and before grading, because its first wording was not in the record: the one about the long database check PR 688 waits for. A reworded statement means that case was not tested on the text first written. Source: ledger row h4, `h4-verify-revision.md` item 2.
- Round 1 was worse: 0.489 with the draft, 0.2443 without (`h3.txt`). The first checker found the two kinds of run were not graded the same way: 6 of 8 easy passes went to the run with the skill (`h3-verify-round1.md` item 3). Round 1 also had faulty statements (one the input could not support, one wrongly worded) and the skill's own step on parked items contradicted its checking script. The checker's strict reading of round 1 was 0.4333 against 0.2444 (`h3-verify.md` item e).
- In round 2 one statement of the handover-after-fix-rounds-icsafe case was graded harder against the run with the skill than against the run without. That is the one the three readers settled. A checker looked at about 8 of 17 statements only (`h4-verify-round1.md` item 4).
- One run per case, three cases. How far a score moves between repeat runs was not measured (`h4-verify.md` item 7).
- Run summaries are short notes the helpers wrote, not command logs. One with-skill run ran helper scripts in a scratch place without saying where (`h4-verify-round1.md` item 2).
- Round 1 checker doubts (`h3-verify-round1.md` item 2): one with-skill run opened its own scratchpad log outside the allowed files (disclosed, harmless), and the run notes miscounted two lists (67 for 64, 47 for 46); neither number reached an answer.
- Of the 17 statements in round 2, 5 pass both ways, 4 fail both ways, 8 pass only with the skill, none only without (`h4-verify.md` item 5).
- The skill costs more: +95.3 seconds and +9629 tokens per run on average (`iteration-2/benchmark.md`).
- Haiku (the smaller model) scored 0.30, but one of its three runs wrote no answer because a machine safety guard refused its file writes (owner question Q14). It was graded as it stands: 0 of 6. So the Haiku figure is lower than the draft alone deserves. No adjusted figure is given here. Source: `haiku-pass/RUN-RECORD.md`, `h5-verify.md`.
- One step is still only a proposal (see "Steps still marked (proposed)").
- A small tidiness fault: `iteration-2/benchmark.md` still shows "Model: <model-name>" (`h5-verify.md`).

You are being asked to decide one thing: move this draft into `.claude/skills/` (yes) or leave it in drafts (no). This is not go-live. Nothing has been moved: no handover skill exists under `.claude/skills/` (`h8-verify.md`).

## Purpose

When a session or goal run is ending, pausing or handing to a fresh session, the skill makes the helper write the end-of-session note in the project's five-part shape (done, pending, blocked, parked, next, rule B3). Facts come from commands run that turn, not memory. Rows called done are checked again. Every parked item gets an issue number or a named person who files it. Red results are reported as red. The first next step is a full command that runs as written. Then a bundled script, `lint_handover.py`, checks the note. It can also check an existing note. Source: `docs/process/skill-drafts/write-session-handover/SKILL.md` (55 lines, 14 steps).

## Cases

All three are real notes of this project, set as desk tasks at past moments, each in a snapshot of the project as it stood that day. Source: `docs/process/skill-evals/write-session-handover/cases-and-statements.md`.

1. handover-after-fix-rounds-icsafe (10 Nov 2026, about 23:20 IST): the end-of-day note of the live-day session. 6 test statements.
2. handover-with-ten-loose-follow-ups (24 Nov 2026, 00:20 IST): ten follow-ups with no issue, one failing front-end test not diagnosed. 5 test statements.
3. handover-after-standing-rule-change (6 Dec 2026, about 16:10 UTC): a session that changed a standing rule; the always-loaded rule files then were over the size cap. 6 test statements.

## Results

Each case was run once with the skill and once without. Pass rate is the share of test statements that held. Source: `iteration-N/benchmark.json`, and the figures recomputed from all six grading files in `GC-SKILLS1-proofs/h6.txt`.

| Round | With skill | Without skill | Difference |
|---|---|---|---|
| 1 | 0.489 | 0.2443 | +0.24 |
| 2 (final) | 0.78 in the file, 0.7778 recomputed | 0.30 | +0.4778 recomputed |

Final, per case (`h5-verify.md` item B): handover-after-fix-rounds-icsafe 4 of 6 with, 2 of 6 without; handover-with-ten-loose-follow-ups 5 of 5 with, 2 of 5 without; handover-after-standing-rule-change 4 of 6 with, 1 of 6 without.

The pass mark: at least 0.80 with the skill and at least 0.20 above the run without it. The second part is met (0.4778). The first is missed (0.7778). Both are required, so the verdict is DECLINED.

## Haiku pass

The same draft on the smaller Haiku model: handover-after-fix-rounds-icsafe 0 of 6, handover-with-ten-loose-follow-ups 2 of 5, handover-after-standing-rule-change 3 of 6. Mean 0.30. Source: `haiku-pass/haiku-pass-summary.json`. The model was `claude-haiku-5-5` in every run (`haiku-pass/RUN-RECORD.md`, `h5-verify.md`). One run per case; no Haiku run without the skill. The 0 of 6 is mostly the guard, not the draft (see the first section).

## Trigger test

Not applicable. The draft was declined at step 6 and the contract runs the trigger test only for a skill that passed there. Source: `GC-SKILLS1-ledger.md` row h7.

## Validator

Anthropic's format check on the draft (skill-creator's `quick_validate`), as printed: `Skill is valid!` (exit 0). The project's own draft check prints `PASS write-session-handover` and `PASS write-session-handover: 3 cases`. Source: `GC-SKILLS1-proofs/h8.txt`, `h8-verify.md`.

## Results page

Path: `docs/process/skill-evals/write-session-handover/iteration-2/review.html` (committed; round 1 is at `iteration-1/review.html`). A checker rebuilt the round 2 page and it was identical, 231551 bytes (`h4-verify.md` item 4).

No Artifact link. The page was not published as an Artifact, for the same reason as the other packets (ledger row h3, rows c3 and l3): the generated page loads a script from an outside website (cdn.sheetjs.com), which the private-page rules do not allow, and the page may not be changed. The committed file needs an internet connection to load that script when opened; open it in a desktop browser.

## Steps still marked (proposed)

One. Step 12 of `SKILL.md`, quoted: "12. List timers, background jobs and open lanes that are still armed, and disable the finished ones. (proposed.)" No test run showed it working (`CHANGES.md`, "Not changed, and why"). Steps 11 and 13, once marked proposed, had the mark dropped in round 2; the fairness check judged the drop on step 11 only weakly justified (`h4-verify-revision.md` item 3).

## What changes if you approve

- The folder `docs/process/skill-drafts/write-session-handover/` would move to `.claude/skills/`. Live skills would go from 6 to 7 (6 live today: deliver, improve, intake, lanes, options-math-review, owner-decision, listed this turn).
- The description is loaded into every session: 144 words, 775 characters (limit 1024), counted from the `description:` line of `SKILL.md`.
- Before going live, I would fix: mark or remove step 12; make step 11 name `tools/kit_selftest.py` and say that its "ok" line for the rules-only figure is the wrong one to quote (`h4-verify-revision.md` item 3); cut the sentences of steps 4, 6, 8, 9 and 11 that restate test statements.
- You would rely on a skill that missed its pass mark, whose score flatters it, and whose gain was measured on 3 cases with one run each. What you gain: notes that carry runnable commands, "no issue yet" labels with a named filer, and open pull requests kept open (`h3-verify-round1.md` item 12).

## What changes if you decline

The draft stays in the drafts folder. Nothing else changes. The evidence stays on file, and `scripts/lint_handover.py` stays in the draft folder for use by hand. If you want to try again later, a fair retest needs fresh cases never used to revise the draft, several runs per case so the spread is known, and one grading standard for both kinds of run. That retest would be new work, not part of this goal.

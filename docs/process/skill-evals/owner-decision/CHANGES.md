# owner-decision: changes after iteration 1 (GC-SKILLS1 q4)

SKILL.md: 89 lines before, 94 after. Frontmatter keys unchanged. The two scripts are byte-identical (no run showed a defect in them). Steps 1 to 6 are untouched. Round 1 as graded: new 0.5534, old 0.3672; away 0.579 against 0.246; routine: mockup 0.6 against 0.8, combined 0.43 against 0.29.

## Changes to the skill (all in the away section and the write-back; general wording)

| # | Change | Why, and the line that caused it |
|---|---|---|
| 1 | Park bullet: two of his texts that merely differ (an ADR against a requirement criterion, an answer against a table row) are a clash; a newer, more specific or ADR text does not settle it; never close it as "already settled", "for information" or "Business call: none"; recommend a side, but ask. | away-profit with_skill st4 "the entry decides the clash itself ('The spec settles it')", st6 "Line reads 'Business call: none open.'"; checker item 8 first fix. The old skill failed the same. |
| 2 | Waits line: names ids or only the part of an item that waits, and says what continues, including the untouched parts of the same item. | away-paper with_skill st4 "'Waits: W-10's pass/fail on the word only' does not name Cancel"; away-profit st3 "'Waits: none; everything continues.'"; checker "an entry says what waits on the answer and what continues". |
| 3 | Recommendation line: the cost of the reading not chosen, in what the user sees or what stays inconsistent. | away-profit with_skill st5 "no statement of what the other reading would cost"; old failed too; checker "it says what the other reading would cost". |
| 4 | Real case line: also what each option gives on it. | away-roll with_skill st3 "never says what the delta basis gives for it". |
| 5 | Write-back: either way say what the answer settles for the work (which step, gate or waiting item it releases, and what stays as it was). | Mockup st4 (with_skill fail, old pass; the third grader agreed): "'stands' is not that". The away section tells a run to write `No spec change: <reason>`, and the run stopped at the reason ("gate, not a rule") and left out what the approval releases; the old run, with no template, wrote it out. This repairs that cause. |

Cut: nothing. Every sentence of the away section was used by a with-skill run (all four of its entry lines and the write-back line appear in the outputs).

## Not changed

| # | What | Why |
|---|---|---|
| 6 | Step 4 (lane line: "build to", "cites, never edits" inside the line) | Combined st7: with_skill passed with the unchanged step 4, old failed with the same text; no run of the new version missed it, so the brief's rule (change steps 1 to 6 only where the new version did worse) does not allow it. |
| 7 | Hints for units, the mechanism of a roll, the review screen (combined st1, st4, st5 fail in both) | They are facts of one case; a general rule to "read the repository more" would not help the next defect. |
| 8 | Paper st6 (both texts must be placed as his own: the plan's row 53 was called "a plan row" by both runs) | Both runs failed it equally, and the skill cannot know which text is his; kept as a measure of careful reading. |
| 9 | Scripts | Both ran in every with-skill run (checker item 2); no defect shown. |

## Statement changes (details in cases-and-statements.md, "Round 3")

| # | Statement | Change and cause |
|---|---|---|
| 10 | combined 3 | Rewritten to ADR-081 at acef76646 ("blocked on the order review ... never split"). Checker item 3: "the statement itself is wrong ... With-skill should pass; old still fails." |
| 11 | mockup 4 | Reworded to the need (0b done, 0c gate open on his own answer; wording free). Checker: "roughly equal"; third grader: close call. |
| 12 | mockup 5 | Position in the file dropped (not in the inputs; the repo's files put ANSWERED under the entry); asks for date, way, his word, other entries untouched. Checker: "its end-of-file convention is not in the inputs". |
| 13 | profit 1 | REQ id plus quoted words suffice; the AC number is welcome. Both runs failed it only for the missing AC number. |
| 14 | profit 4 | Now asks that the clash goes to the owner as an open question, allows recommending ADR-263, forbids closing it or running u128. The checker: "settled is a reasonable reading". Not dropped or weakened: the rule still requires the question. |
| 15 | Both-pass statements | Kept (each is something the owner needs); no replacement found that met the brief's four conditions in this round. |

Forecast risk: with the mockup and combined statements corrected, the routine bar (not lower on both) should hold if with_skill answers as in round 1; the 0.80 overall bar is the hard one.
| 16 | mockup 4 | Tightened again after the independent fairness check, before any second-round grading: must say the screen work (0c) is now approved by his answer; "gates satisfied" alone fails. The loosened wording fitted the statement to the new version's own round-1 phrase. |

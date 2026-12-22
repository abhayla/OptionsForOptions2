# owner-decision: changes applied (GC-SKILLS2 n7), intersection of both reviews

Sheet = owner-decision.md section E. Fable = owner-decision-FABLE.md section C. File changed: docs/process/skill-drafts/owner-decision/SKILL.md only.

| # | Change | Sheet quote | Fable quote | Result |
|---|---|---|---|---|
| 1 | description + when_to_use in asker's words, owner away, two texts differ | E1 "Description and when_to_use (draft lines 3-4) in the asker's words, covering both modes ... or two of his texts differ ... whether he is here (ask him) or away" | C4 "Description: '... when two of his texts disagree, when something needs his word and he is away or asleep (the dated owner-questions file) ...'" | APPLIED (sheet's both-modes sentence, Fable's away-or-asleep and two-texts triggers; product-only kept). Fable's "verifier or tester finding" clause left out: Fable only. |
| 2 | "On his answer" line in entry template | E2 "add one line `On his answer: <recorded the same day as ADR row in <ADR>, or "No spec change: reason">; what it releases`" | C5 "add one line to the entry: 'On answer: recorded the same turn as a decision row in <the ADR, or the requirement it amends>; the ANSWERED line goes under this entry and the items under Waits start.'" | APPLIED (Fable's wording plus the sheet's No spec change alternative, which the existing write-back text also allows). |
| 3 | Real case search line | E3 "'find it: search Real case lines ...; a case already in the input or in the finding does not count; ... if none ...'" | C6 "'not the example printed in the clashing texts or in the finding; look for a row with an id in evidence/, the briefs, the test records and the earlier owner-questions files. For each option say what it gives on that row, or "cannot be computed: <what is not stored>".'" | APPLIED (Fable's wording; "no real case in N days" kept). |
| 4 | Meanwhile line per affected party | E5 "one clause per party who is affected (builder, tester, verifier) ..." | C11 "add 'and what anyone whose work touches it (a tester, another lane) does until he answers ...; the parts of their check the question does not touch are judged as usual.'" | APPLIED (Fable's wording). Sheet's extra "spec and code unchanged until he answers" not added (sheet only; "not applied" already in line). Fable's "or the brief says he is away" for line 10 not added (Fable only). |
| 5 | Lane line as one literal block | E7a "put the whole lane line in one literal block ... Cite the point; never edit the ADR." | C9 "put the last sentence inside the quoted line: `ADR-nnn (N): <title>. Build to the row on <branch>@<sha>. Files: <its files>. Cite the point; do not edit the ADR.`" | APPLIED (Fable's wording). |
| 6 | Write-back adds one ANSWERED line, edits nothing else | E8 "add exactly one ANSWERED line under the entry; do not edit the entry's heading or any of its own lines" | C10 "as a new line under the entry; the entry's heading and text, and the other entries, stay as they are." | APPLIED (merged). |

## Not applied
| Item | Reason |
|---|---|
| E4 spec-basis verbatim and whose text | Sheet only. Fable C23 calls the "two of his own texts, nobody's mistake" rule case-fit and wrong when the second text is not his. |
| E6 Waits: task that edits a clashing text waits, no ranges | Fable C21 marks "a requirement-wording task never runs while a question is open" case-fit and against the approved plan (c1). |
| E7b quantity in the repo's unit, every other screen | Fable C17 and C19 case-fit (and C19 writes product behaviour he did not answer). |
| E9 / Fable C3 which of the three homes | Owner decides first. |
| Fable C1, C2 (clash test, which rule governs) | Owner decides; skill wording depends on his answer to C1. |
| Fable C7, C8 (search before row, new ADR file) | Fable only. |
| E10, T1-T5, Fable C12-C16 | Case-fit or test-side, owner's. |
| Any use of strategy 82/86, plan row 53, gcic1, ADR-330 as new example | Case-fit; none added. |

## Leak grep
Tokens (86, 82, 53, u124, u128, REQ-109, REQ-112, REQ-046, ADR-263, ADR-330, ADR-274, ADR-081, 23150, 260, lot size 65, Cancel), whole-token match. Before: 7 matching lines. After: 7. Added lines containing a token: 2, both the pre-existing ADR-330 (in when_to_use "add a point to ADR-330", and the lane line example, which was already ADR-330). No new case token.

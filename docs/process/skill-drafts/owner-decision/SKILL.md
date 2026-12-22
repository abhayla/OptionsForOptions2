---
name: owner-decision
description: Use when an owner-only product question comes up or two of his texts differ (an ADR against a requirement, an answer against a table row), whether he is here (ask him) or away or asleep (write the entry for the dated owner-questions file), when an owner answer arrives, or when asked to record a decision (ADR point). Use before writing any owner-questions entry. Holds the search command, the entry and question shape, the row shape and a script that writes the row; product questions only, technical ones go in the handover.
when_to_use: A product question for the owner (what the product shows or does); write an owner question entry; two texts do not agree, or a decision and a requirement differ; he is away with a product point open; an owner answer in chat or the question tool; "record this decision"; "add a point to ADR-330".
---

# Owner decision: ask once, record the same turn

Only what the product shows or does is the owner's to decide. Technical calls, process and scope are yours; they go in
the handover, not in a decision row (spec-first R4). If the owner is away (22:00 to 08:00 IST, hook
`question_night_guard`, or an unattended run), do not ask: follow "When the owner is away" below.

## When the owner is away: park or decide, never ask
Never call the question tool while he is away; it blocks the lane for nothing. Pick one of two, per item, and go on
with other items (run-discipline B2):
- **Decide and record** only when the spec already settles it, or the call is technical (what the product shows or does
  does not change). Take the spec-conformant choice, put it in the handover. If a user would see a difference, also add
  an entry "for information" (what changed, why, what he will see, how to change it back).
- **Park** when it is a product call the spec is silent on, or two of his own texts differ (an ADR against a requirement
  criterion, an answer against a table row): rule `conflicting-business-requirements`. A text that is newer, more
  specific or an ADR does not settle it, only his word does; so never "the newer one wins", never close it as "already
  settled", "for information" or "Business call: none". Recommend a side, but ask. Stop that item only.

The file is `docs/process/owner-questions-<date>.md` (the night's date; append if it exists; first line
`# Owner questions, <date> (<lane or goal>; owner away: not decided)`). One entry per question, `## Qn. <question, one
sentence, his words>`, then these lines, each present:
```
Business call: <what the user sees or what money moves; why only he can choose>
Spec basis: <ids with the verbatim texts; for a clash both texts>   or: none: the spec says nothing about <subject> (searched: <words>)
Real case: <date, row, strategy or number from a file or the database, and what each option gives on it>  or: no real case in N days   (never invent one)
  Not the example printed in the clashing texts or in the finding: look for a row with an id in `evidence/`, the
  briefs, the test records and the earlier owner-questions files. For each option say what it gives on that row, or
  "cannot be computed: <what is not stored>".
Recommendation: <option first, with the reason>  (each other option, including the reading you did not choose: what
  the user would see or what stays inconsistent)
Meanwhile: <what was built or left as is, to the existing text; "not applied">, and what anyone whose work touches it (a
  tester, another lane) does until he answers, so they can act without asking; the parts of their check the question
  does not touch are judged as usual
Waits: <work item ids, or only the part of an item, that do not start>; everything else continues, including the parts
  of the same item the question does not touch.
On his answer: <recorded the same turn as a decision row in <the ADR, or the requirement it amends>, or "No spec change:
  <reason>">; the ANSWERED line goes under this entry and the items under Waits start
```
Commit the file with the work and name it in the handover under PENDING, so the answer finds the waiting items.

Write-back when he answers (chat or tool), the same turn: run steps 3 to 6 for a product rule, then add exactly one new line under the
entry, `ANSWERED <date> (<question tool | chat>): <his words> -> ADR-nnn`; the entry's heading and text, and the other
entries, stay as they are; if the answer is no product rule write
`No spec change: <reason>` and no row (a mockup approval is a gate, not a rule). Either way say what the answer settles
for the work: which step, gate or waiting item it releases, and what it leaves as it was. Start the items under Waits.

## 1. Search before asking (one command)
`python .claude/skills/owner-decision/spec_search.py "<the subject's own words>"` prints the best lines in `spec/` and
in the decisions index (`docs/process/owner-decisions-by-subject-*.md`) with file and line. Try two or three word sets
(the screen's label, the field name, the state). If a line answers the question, cite it and do not ask (finding
`owner-question-asked-without-the-requirement-that-answered-it`). For a NEW spec sentence also run
`python tools/spec_similar.py . "<text>"` and extend a match. Zero hits proves only that the words failed.

## 2. Ask ONE question (question tool, alone in the message)
Fill in:
```
<The question, one sentence, in the owner's words.>
Spec basis: <ADR-nnn (point), REQ-nnn, section>   [SPEC CHANGE: quote the text it departs from]
   or: none: the spec says nothing about <subject> (searched: <the words you used>)
Real case: <date, time, row, screen, number>   (or: no real case in N days)
Why he does this: <reason 1> | <reason 2>        (each reason, and which option serves it)
Options (recommended first): A <recommended: what he sees, in the exact sentence> / B <...> / C <...>
```
The hook `spec_basis_gate` refuses a question with no `Spec basis:` or an id that does not exist.

## 3. Write the decision row the same turn
Never leave an answer without a row (hook `answer_writeback_guard`; an answer with no row is lost at restart). The row
goes into the ADR the coordinator names (ADR-330 for the 25 to 27 Nov screen test), as the next number after the last
point; the coordinator hands out numbers, a lane never picks one. Shape (read points (59) to (63) of ADR-330 as the model):
```
(N) <Title: the subject in plain words> (owner <date and time of day>, <question tool | chat>; <SPEC CHANGE beside ...
| amends point (x) | settles its clash with ...>): <the decision in plain words, with the exact on-screen
sentences in quotes, as in "...">. Real case <date time>: <what happened, with numbers>. Reasons <he does this>:
<reason> (served: <how>) or <reason> (served: <how>). Not chosen: <option>; <option>.
```
Run (prints the row; add `--write` to insert it after the last point; it refuses a number that exists and wraps at the
file's own width):
```
python .claude/skills/owner-decision/add_decision_row.py spec/decisions/ADR-330.md --number 64 \
  --title "..." --asked "owner 27 Nov night, question tool" --decision "..." \
  --real-case "27 Nov 16:02: ..." --reasons "he opens it after the close: to ... (served: ...)" \
  --not-chosen "...; ..." --write
```
(or `--json fields.json`; `--after N` inserts after point N instead of the last.) Read the printed row once for the
exact sentences. Plain English, no em dashes. New on-screen sentences are "pending owner read" in the lane's RESULTS.

## 4. Tell the lane that owns the code
One `send_message` line to the lane (or, where refused, a line in the handover), exactly this block:
`ADR-330 (N): <title>. Build to the row on <branch>@<sha>. Files: <its files>. Cite the point; do not edit the ADR.`

## 5. Commit
`git add spec/decisions/<ADR>.md`, then `git commit` (separate calls): `ADR-330 (N): <the decision in 12 words>`. If
the row changes what a screen says, regenerate the spec digest with its tool, never by hand.

## 6. Queue the push
Add the commit to the next gated push (one push per batch of decisions; the gate runs once). Record in the handover
under PENDING: `ADR-330 (N) committed <sha>, push queued`. Tell the owner only the answer was recorded and where.

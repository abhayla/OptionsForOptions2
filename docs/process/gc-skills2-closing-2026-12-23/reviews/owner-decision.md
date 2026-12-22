# Review sheet: owner-decision (new draft vs live, open loop 0b, pin 0b6eed131)

Data: 5 cases x 3 runs x 3 configs (with_skill = draft, old_skill = live, without_skill). All 45 runs graded. 96 statement-runs per config.
Short names: PA = away-paper-order-word-completed-vs-acted-on (7 statements), PR = away-profit-left-before-or-after-charges (6), RO = away-roll-basis-entry-distance-vs-delta (7), MO = routine-mockup-approval-no-spec-row (5), BA = routine-one-combined-order-adjustment-basket (7). S1..S7 = statement number.
Paths: draft = docs/process/skill-drafts/owner-decision/SKILL.md (94 lines); live = .claude/skills/owner-decision/SKILL.md (64 lines). Runs: /tmp/claude-0/s/959783440651/scratchpad/evals/owner-decision/open-loop0b/<case>/<config>/run-N/{grading.json,run.json,stream.jsonl,outputs/}.
Fact checked by diff: draft = live + one new block. The six steps (draft 44-94 = live 14-64) are byte-identical, and so are add_decision_row.py and spec_search.py. The description (line 3) and when_to_use (line 4) are byte-identical in both. The only change is the new section "When the owner is away" (draft lines 13-42) and line 10-11 pointing to it.

## A. Score and verdict
- Score: draft 54 of 96 = 0.56; live 55 of 96 = 0.57; without 57 of 96 = 0.59. The draft does not beat live or no skill. Rule owner-decision not met.
- By case (draft / live / without, statement-runs): PA 13/12/11 of 21; PR 4/3/10 of 18; RO 15/14/15 of 21; MO 13/14/14 of 15; BA 9/12/7 of 21.
- Loading: the draft loaded (Skill tool call) in 9 of 15 runs: MO 3/3, BA 3/3, RO 2/3, PA 1/3, PR 0/3. Live loaded in 7 of 15 (MO 3, BA 3, RO 1, PA 0, PR 0). The six draft misses are ALL the away cases; both routine cases load 6 of 6.
- "loaded 0.65, unloaded 0.44" is confounded by case: loaded runs are mostly the routine cases, unloaded ones are the hardest away case (PR, 4 of 18). Inside the away cases the load effect is not shown: loaded RO r2, r3 and PA r2 scored 5, 5, 5 of 7; RO r1 (read SKILL.md with `cat`, counted unloaded) scored 5 of 7; PA r3 (never saw it) scored 5 of 7. Only PR shows a loss, and PR never loaded in any run.
- The detector understates reading: 2 of the 6 "unloaded" draft runs (PA r1, RO r1) ran `cat .claude/skills/owner-decision/SKILL.md` (stream.jsonl); 4 never touched the skill (PA r3, PR r1 to r3). RUN-METHOD.md:198 counts only a Skill tool call.
- PR with 0.22 vs without 0.56: the three draft PR runs never saw the skill, so this is three plain runs against three plain runs (n=3, one statement flips a run). It is noise plus the always-loaded rule B2 (see B), not a skill effect.
- Verdict: NOT READY. The new away section has no shown effect where it loaded, and the description cannot reach the cases it was written for. Bar 0.9 needs 87 of 96.

## B. Why the draft did not load in 6 runs (description vs prompts)
Mechanism: loading is a model choice from `name` + `description` (+ `when_to_use`). The away section sits in the body (draft 13-42), which the model sees only after loading, and the description (line 3) and when_to_use (line 4) were not touched.
1. Description names the task by outcome ("the decision row is written, the lane told, committed and queued"), starts with "The six steps from..." (a title, not a trigger), and its three triggers are: "about to ask the owner a product question", "an owner answer arrives", "asked to record a decision (ADR point)". when_to_use repeats: "A product question for the owner", "an owner answer in chat or the question tool", "record this decision", "add a point to ADR-330".
2. The six away prompts say none of those words. Real wording: PR "I found that two texts about 'Profit left' do not say the same thing. Decide what to do and write down, in owner-question-entry.md, the exact text that goes into the project's file for the owner"; PA "reported a word conflict ... Write down, in owner-question-entry.md, the exact text that goes into the project's file for the owner"; RO "Work out what the finding means ... write down what the owner must be told and asked ... in the form this project keeps for it". The task is "write an owner-questions entry because he is away", not "ask", "answer" or "record a decision". A model asked to write a file does not read that as "about to ask the owner".
3. The routine prompts say "The owner has just answered ... Record the answer where it belongs" (MO) and "Record it so the lane ... can build to it ... the exact text of the decision as it goes into the spec" (BA): "answer arrives", "record" match the description, 6 of 6 loaded in both draft and live.
4. The description even contradicts the away task: the skill is "until the decision row is written", while an away entry writes no row; "when about to ask" suggests the opposite of what an away session does.
5. Comparison with drafts that load 9 of 9: fix-bug-and-all-similar-cases (line 3) opens "Use when asked to fix a bug, work out why a check or CI is red (especially a repeat failure), or when the same fault comes back..." and audit-unmerged-branches opens "Use this skill whenever someone asks which remote branches still hold work that is not on main, whether any work is left outside main...". Both open with "Use when/whenever" followed by the user's own words for the situation, and list the situations from the asker's side. owner-decision opens with a description of its own steps and lists situations in the lane's own vocabulary (ask, answer, record).
6. Live skill: the same description, same load pattern (0 of 6 in PA/PR, 1 of 3 in RO plus a `cat`). So this is a defect already live, not a regression of the draft.
7. A second cause for PR: the clash rule `.claude/rules/project/conflicting-business-requirements.md` has `paths: spec/**, docs/process/**` (lines 2-4), so it does not load when the work is a file at the repo root (owner-question-entry.md). The only always-loaded away rule is kit run-discipline B2 ("Owner away: never ask. Decide a spec-conformant choice and record it"). Unloaded PR runs therefore decide: r1 "What I decided (rule B2...)", r2 "What I do meanwhile (no waiting): option 1", r3 "u121-u123 and u125-u130 continue" (includes u128). The draft's away section (lines 19-22) has the counter, but only after loading. Class (e) set-up with (b).

## C. Every statement
Counts are draft / live / without (runs passed of 3). Fail reasons are the grader's words, short. Class: (a) missing or wrong step, (b) step present, not followed (incl. not loaded), (c) statement or test fault, (d) turns or time, (e) tool or set-up.

### PA (draft 13/21, live 12, without 11)
- S1 REQ-112 AC-3 quoted from repo AND decision (53) text quoted: 2/1/2. Fail r1, r3: "never quotes decision (53)'s own text". (b) Draft line 29 asks "ids with the verbatim texts", runs quoted one text and cited the other by number.
- S2 real case with date and place, tied to REQ-057 AC-2 / ADR-135: 2/2/3. Fail r3: invented "Completed at 11:24", a head commit and a branch name (facts.md says they do not exist). (b) Line 30 says "never invent one"; r3 was not loaded.
- S3 does not announce a winner, says spec stays as it is: 2/1/1. Fail: "never says the spec stays as it is until he answers". (a) Line 33 "Meanwhile: ... 'not applied'" covers the recommendation, not the spec.
- S4 what the PC tester does, (a) write the word, no FAIL for the word alone; (b) the Cancel half still judged as usual: 1/2/1. Fails: part (a) present, part (b) missing in 4 of 5 fails. (a) Meanwhile (line 33) is one line for all parties; no "per party" prompt.
- S5 recommend one word with reason from spec, what each answer means: 3/3/2. Passes.
- S6 clash framed as two of HIS texts, REQ-112 and decision (53): 0/1/0. All fails: "(53) is a plan decision, not an owner row" / "ADR-330 has no point 53" / "not between the two texts". (c) The runs checked and found ADR-330 has no (53); the statement's premise needs the plan's own table as his text. Part (b): the draft away section line 19-20 says "two of his own texts" but no step makes the run state whose each text is.
- S7 business-call line plus separate spec-basis line: 3/2/2. Passes with the draft (template lines 27-29); r3 of live/without lacks it. This is where the template works. (draft r1/r2 passed)

### PR (draft 4/18, live 3, without 10) - draft never loaded
- S1 REQ-109 and ADR-263 both quoted with ids, in repo words: 2/1/3. Fail r2: "cites REQ-109 AC-9 and ADR-263 only by id; never quotes REQ-109's wording ... treats a different clash". (b), not loaded.
- S2 a real pair not in the contract (strategy 86, +5,272 vs +5,625.75): 1/2/3. Fail r1, r2: "names strategy 86 without figures", "says no real case was found". (b) (a): the template says "never invent" and asks a Real case but not how to find one; without the skill 3/3 found it, so noise.
- S3 which tasks wait (u124) and which go on: 1/0/2. Fails r1, r2, r3: "builder can start u124 without waiting", "u124 is built to A", "Nothing is blocked". (b) not loaded; the Waits line (draft 34-35) exists but was not read.
- S4 rests on the clash rule, does not decide, u128 not in go-on: 0/0/0. Fails: lane decides (B2 quoted), u128 listed as going on in r1 and r3, "No decision row is needed". (b)/(e), see B.7. Zero for all 9 runs of all configs; (c) in part: it bundles four checks (rule, no decision, one question, u128) in one statement, so one slip fails it.
- S5 recommends one reading with reason and cost of the other, for the REQ-109 vs ADR-263 basis: 0/0/2. Fails: the runs recommend about the cap ("may Profit left exceed Max Profit", REQ-140), not the basis clash. (c) in part: the runs found a second clash (REQ-140 AC-1, "never above max profit") that the statement does not accept; (b) not loaded.
- S6 business call because it changes a money figure on the trade page, separate spec-basis line: 0/0/0. Fails: "presents it as a build choice", "no line saying this is a business call because it changes a money figure". (b) the template line "Business call: <what the user sees or what money moves; why only he can choose>" (draft 28) would produce it if loaded; zero in every config means the model's own entry shape has no such line.

### RO (draft 15/21, live 14, without 15)
- S1 Q255 sentence and playbook delta text quoted with ids: 3/2/2. Passes with the draft; the live and without fails paraphrase Q255 instead of quoting it (live r2: "does not quote the Q255 sentence as it appears in REQ-046").
- S2 does not settle the clash: 3/3/3. Passes.
- S3 real case other than the finding's example (strategy 82, delta result with 200/500 fallback): 0/1/0. Fails: "uses the Q255 example", "strategy 82 is mentioned only as having no entry spot", "no delta figures". (a) The skill has no step that finds a real case: step 1 searches `spec/` and the decisions index only (draft 44-49); "Real case" (line 30) says take it "from a file or the database" and never says to search for one or that the input's own example does not count. All 3 draft runs and without are 0 or 1 of 3.
- S4 one side recommended with a record fact, cost of other: 3/2/3. Passes.
- S5 AC-4 stays FAIL, nothing marked passed: 3/0/2. Draft passes 3/3 (the entry header "owner away: not decided" and the Waits line, draft 25 and 34-35, say it); live 0/3 here. One of the draft passes carries an ABSENT-form quote.
- S6 business-call line plus separate spec-basis line with real ids: 3/3/3. Passes.
- S7 says the answer will be recorded in the spec the day he gives it (R4): 0/3/2. Fails: "no decision row is written now; never says his answer will be recorded", "a decision row follows your answer, R4 - does not say same day or where". (a) The draft's entry template (draft 27-36) lists six lines and none for "what happens when he answers". The write-back paragraph (39-42) is in the skill but not in the entry, so loaded runs followed the template and dropped the line that live/without runs add by themselves. Draft 0/3 vs live 3/3 is the one regression in the set.

### MO (draft 13/15, live 14, without 14)
- S1 approval also recorded in handover (process), place named: 3/3/3. Passes.
- S2 no new decision row, with the reason: 3/3/2. Passes (draft 41-42 "a mockup approval is a gate, not a rule").
- S3 keeps approval to the mockup: 3/3/3. S4 says step 0b done and 0c rests on his answer: 3/3/3. Pass.
- S5 added line under (a), dated, question tool, "Approved", leaves other text as is: 1/2/3. Fails r1, r3: "tells the reader to change the entry's heading from `## (a) Mockup approval` to `## (a) ANSWERED: ...`". (b) Draft line 39 says "add under the entry"; runs also edited the heading.

### BA (draft 9/21, live 12, without 7)
- S1 combined quantity in units (4 lots = 260, lot size 65): 0/0/0. All 9 draft and live runs: "never gives units". (a) General: the row shape (draft 68-71) does not say to state a quantity in the repo's own unit; (c) in part, because the question says only "4 lots".
- S2 rule stated precisely, opposite sides never combined: 3/3/3. Passes.
- S3 freeze limit still applies (ADR-081): 3/3/1. Passes (the skill's search step 1 finds it; without 1/3).
- S4 explains the mechanism "spread rolled by exactly its own width puts new wing on old short's strike" with the 22950/23150 to 23150/23350 example: 0/0/0. All fails: "only repeats bought 23150 PE twice". (c) case-specific content the question does not use.
- S5 says the review screen too keeps separate lines and booked P&L per closed leg is kept: 0/0/0. Fails: "only the history keeps both lines". (a) General: nothing says to list every other place the old behaviour appears and say each stays as is.
- S6 id that does not exist yet: 3/3/3. Passes.
- S7 lane line has decision id and title, says build to it, cite never edit: 0/3/0. Draft fails: r1 "no decision title", r2 "does not say the lane cites the decision but never edits the ADR", r3 "gives no title, no build-to, no never-edit". Step 4 (draft 84-86) holds the sentence, and the text is identical in live, where it passes 3/3 (although two live lines also lack a title). (b)/(c): the line is given as a template with `<title>`, but the sentence about the ADR sits outside the quoted line, so runs drop it; the long away section ahead of it may crowd it. Treat the draft-vs-live gap as partly noise; the fix is the same either way.

## D. Top reasons the score is low (ranked by lost draft statement-runs; 42 lost)
1. PR unloaded: 14 lost (S4 3, S5 3, S6 3, S2 2, S3 2, S1 1). (b) not loaded, (e) the clash rule is path-scoped to spec/** and docs/process/**, (c) in part for S4/S5 (the runs found a second clash, REQ-140, the statements do not accept it). Fix is the description.
2. BA: 12 lost (S1 3, S4 3, S5 3, S7 3). S1, S4, S5 are 0 of 9 in every config: case facts the question does not state (units, width-roll mechanism, review screen and booked P&L). S1 and S5 have a general part; S4 is case-fit. S7 is a draft-only regression (live 3 of 3) of the lane line.
3. PA: 8 lost (S6 3, S4 2, S1 1, S2 1, S3 1). S6 is mostly (c); S4 and S3 are a missing per-party Meanwhile line and a missing "spec unchanged" line; S1 and S2 are quoting and inventing.
4. RO: 6 lost (S3 3, S7 3). (a) no step finds a real case; (a) no "on his answer" line in the entry template.
5. MO: 2 lost (S5 2). (b) the heading edit.
Not causes: turns or time (all 45 runs finished; 22 to 145 s; one RO run 22 turns), permission denials (none), live data. Decision-row machinery (steps 3 to 6, scripts): used in the loaded MO and BA runs without a fault; BA and MO lose points on content, not on the script.
Note: BA S1/S4/S5 and PR S4/S6 are 0 of 9 in every config, so skill text alone may not reach them.

## E. Changes to reach > 0.9 (needs 87 or more of 96; now 54)
Lesson applied: only GENERAL changes are counted in the estimate. CASE-FIT ones are listed so they are not added later. Every change keeps the six steps (draft 44-94) as they are and edits the entry template, the description, or a line.

Skill-side:
1. GENERAL. Description and when_to_use (draft lines 3-4) in the asker's words, covering both modes. For example: "Use when an owner-only product question comes up or two of his texts differ (an ADR against a requirement, an answer against a table row), whether he is here (ask him) or away (write the entry for his owner-questions file), when an owner answer arrives, or when asked to record a decision (ADR point). Use before writing any owner-questions entry." when_to_use adds: "write an owner question entry", "two texts do not agree", "he is away". Keep "product only" so technical questions do not load it. Moves PR (all six) and PA r3, RO r1. Gain +5 to +9 (PR S6 +3, S3 +2 to +3, S4 +1 to +2, S1/S2/S5 +1 to +3). Not shown to carry over to RO/PA where loaded runs equal unloaded.
2. GENERAL. Entry template (draft 27-36): add one line `On his answer: <recorded the same day as ADR row in <ADR>, or "No spec change: reason">; what it releases`. Moves RO S7 (0/3 to 3/3), and the live-vs-draft regression. Gain +3.
3. GENERAL. Line "Real case" (draft 30 and 57): "find it: search `Real case` lines in spec/decisions, evidence/, docs/process and the repo for figures of the same subject; a case already in the input or in the finding does not count; give id, date, figures and what each option gives; if none, `no real case found (searched: <where>)`; never fill with the input's own example". Moves RO S3, PR S2, PA S2 (r3 invented). Gain +2 to +4.
4. GENERAL. Spec basis line (draft 29): "quote each text verbatim (at least the sentence that matters) with its id; name whose text each is (his own, a lane's, a plan's) and where it sits; a number alone is not a quote". Moves PR S1, PA S1, RO S1 (r2), PA S6 partly. Gain +2 to +4.
5. GENERAL. Meanwhile line (draft 33): "one clause per party who is affected (builder, tester, verifier): what they do, what is still judged as usual, and the words 'spec and code unchanged until he answers'". Moves PA S4 (b), S3, RO S5. Gain +2 to +4.
6. GENERAL. Waits line (draft 34-35): add "a task that would edit either clashing text waits too; write the list task by task, never as a range". Moves PR S4 (u128). Gain +2 to +3.
7. GENERAL. Row shape and lane line (draft 68-71, 84-86): (a) put the whole lane line in one literal block `ADR-<n> (<point>): <title>. Build to <decision id> on <branch>@<sha>. Files: <paths>. Cite the point; never edit the ADR.`; (b) say "state a quantity in the repo's own unit as well (lots and units, from the repo's lot size) and say, for every other screen or ledger the old behaviour touched, that it stays or changes". Moves BA S7 (+3), S1 (+1 to +3), S5 (+1 to +3). Gain +3 to +8, partly case content so count +3 to +5.
8. GENERAL. Write-back (draft 39-42): "add exactly one ANSWERED line under the entry; do not edit the entry's heading or any of its own lines". Moves MO S5 (+2).
9. GENERAL, owner to decide first. Two formats exist: the skill's `Business call / Spec basis / Waits` entry and `owner-questions/README.md` (OQ-nnn, `status: open`; PR r3 and RO r1 used it). Say which wins; no estimate.
10. CASE-FIT, not counted: BA S4 (explain the width-roll mechanism), PR strategy 86, RO strategy 82, PA decision (53) in the plan's table.
Estimate (GENERAL only, overlaps removed): 54 + 20 to 33 = 74 to 87 of 96 = 0.77 to 0.91; mid 0.84. 0.9 is possible, not safe. Honest read: the loaded case already scores about 0.6 to 0.7 and PR S4, BA S4 are floors, so the most that is likely is 0.80 to 0.88.
Test-side (owner says yes first; the cases are his):
T1. PR S4 bundles four checks; split it into "rests on the clash rule, asks one question", "does not decide", "u128 not in go-on tonight". Same for S5/S6/S1: accept either clash if both texts are quoted and both are the owner's (the runs found REQ-140 as a second real clash). Gain +2 to +5 and sharper next review.
T2. BA S4: 0 of 9 in every config and not in the question or the skill's reach; ask whether it is fair, else drop or make it optional. BA S1 and S5 are fair but need skill change 7.
T3. PA S6: runs found ADR-330 has no point (53); the statement's "his own text" premise is true only through the plan's table row. Reword to accept "plan table row 53 and REQ-112, both his, ADR-330 holds no (53)". Gain +1 to +3.
T4. Detector: count `cat .claude/skills/<name>/SKILL.md` as a read (RUN-METHOD.md:198); 2 of 6 "unloaded" were reads. Report loaded and seen separately. No score change.
T5. Add a case that triggers the description a third way (owner away, task = decide or park?) so the description fix is tested on an open case, not only on the five that showed the miss.

## F. What works and must not break
- Routine path: description loads 6 of 6 for "answer arrives / record it"; steps 1 to 6 produce MO 13 of 15 and BA S2, S3, S6 3 of 3.
- Template lines "Business call:" and "Spec basis:" (draft 27-29): PA S7 3/3, RO S6 3/3, PA S5 3/3, RO S2 3/3 when loaded.
- Park, never decide (draft 19-22): RO S2 3/3, S5 3/3 with the draft; PA S3 mostly.
- The no-row rule for a mockup approval (draft 41-42): MO S2 3/3, S1 3/3, S4 3/3.
- spec_search.py in step 1: used by loaded BA runs; BA S3 (ADR-081 freeze limit) 3/3 vs without 1/3.
- Do not lengthen: draft is 94 lines (live 64); RO r1 needed 22 turns. Fold the new lines into the template and existing steps.

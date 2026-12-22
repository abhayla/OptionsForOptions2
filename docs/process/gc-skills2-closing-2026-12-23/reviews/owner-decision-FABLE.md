# Second expert review: owner-decision, new draft against the live version (8 Dec 2026)

Short names: PW = away-paper-order-word-completed-vs-acted-on, PL = away-profit-left-before-or-after-charges,
RB = away-roll-basis-entry-distance-vs-delta, MA = routine-mockup-approval-no-spec-row, CO = routine-one-combined-order-
adjustment-basket. S1..S7 = statement by position (CO S6 and S7 are grader files 07 and 08). "Skill N" = line N of the
draft SKILL.md; "live N" = line N of the live one. w-1 = with_skill run 1 (draft), o-1 = old_skill run 1 (live),
n-1 = without_skill run 1. "Rule N" = line N of .claude/rules/project/conflicting-business-requirements.md.
Pin: /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131. Runs:
/tmp/claude-0/s/959783440651/scratchpad/evals/owner-decision/open-loop0b/<case>/<config>/run-N.

## A. Verdict
NOT SHOWN, then REVISE. Draft 54 of 96 (0.56), live 55 (0.57), no skill 57 (0.59): no difference is shown, and the
rule (mean 0.80, lead 0.20 on the away cases) cannot be met on these five cases by any skill. Four findings carry that.
1. The draft changed the body and not the trigger. Skill 3-4 (description, when_to_use) are word for word live 3-4,
   and steps 1 to 6 are unchanged (diff of Skill 44-94 against live 14-64: empty). The only new text, Skill 10-42, is
   for "owner away" and "two of his texts differ", and the description names neither ("Use when about to ask the
   owner a product question, when an owner answer arrives, or when asked to record a decision"). Loading follows the
   prompt's words, not the configuration: CO 6 of 6 and MA 6 of 6 (draft and live together; prompts say "The owner
   has just answered", "Record the answer"), RB 3 of 6 ("told and asked"), PW 1 of 6, PL 0 of 6 ("Decide what to do
   and write down"). Draft 9 of 15, live 7 of 15: one pattern. The 6 draft runs that did not load are PW w-1, w-3,
   PL w-1, w-2, w-3, RB w-1; two of them read the file with `cat` (PW w-1 `cat .claude/skills/owner-decision/
   SKILL.md 2>/dev/null | head -80`; RB w-1 `cat .claude/skills/owner-decision/SKILL.md`), so the text was seen in 11
   of 15 and never seen in 4 (PW w-3 and all of PL).
2. "Loaded 0.65, unloaded 0.44" (37 of 57, 17 of 39) is the case mix, not the skill. Every unloaded run is in an
   away case and 6 of the 9 loaded runs are in the two routine cases. Inside PW and RB, the only cases with both
   kinds: loaded 15 of 21 = 0.71 (3 runs), not loaded 13 of 21 = 0.62 (3 runs), no skill 26 of 42 = 0.62, live 26 of
   42 = 0.62. Three runs a side: nothing shown either way.
3. PL "much worse with any skill" (4 and 3 of 18 against 10) is not a skill effect. None of the 6 skill runs loaded
   or read either skill (0 Skill calls, 0 tool inputs naming its path); the one difference from the no-skill runs is
   one more name in the program's list (24 against 23), the same line for draft and live. The other away case that
   live never loaded shows no such drop (PW live 12 of 21, no skill 11). Of the 6 to 7 points: 2 are the grader
   marking one content both ways (S5: n-1 passed on "a cap would show 500 and understate it", w-1 failed because
   "The recommendation is about capping"); the rest is whether a run parked u124 (S3) and copied the strategy 86
   figures (S2), 3 runs a side. What decides PL is in B.c1 and B.r1: at least 8 of 9 runs, all configurations, wrote
   the cap question (the real file's Q2), the statements admit only the real file's Q1, and the two always-loaded
   texts (CLAUDE.md:8 "`spec/decisions/ADR-*.md` win over everything"; run-discipline B2 "Decide a spec-conformant
   choice and record it") tell the run to decide. PL w-1: "Build u124 to **ADR-263**, which wins over every
   requirement text (CLAUDE.md "Read first" 1)".
4. 7 of the 32 statements cannot be passed by a run that keeps to the rules and the input (B.c): PL S4, PL S6,
   CO S1, CO S4, CO S5 are 0 of 9 each, PW S6 and RB S3 1 of 9 each; 2 of 63 over all configurations. They are 21 of
   every 96, so the ceiling is about 0.78 before a word of the skill is read. On the other 25 statements: draft 54
   of 75 = 0.72, live 53 = 0.71, no skill 57 = 0.76.
What the new text does where it was read (RB, 3 runs): `Waits:` works (S5 3 of 3, live 0 of 3, no skill 2 of 3) and
the fixed entry shape costs the write-back line (S7 0 of 3, live 3 of 3, no skill 2 of 3). Net zero, and both are
one line of template.
Why the lead on away cases is hard for any skill: the form is already in the repository. The runs listed or
read the earlier `docs/process/owner-questions-*.md` files in 22 of the 27 away runs (9 to 20 dates in each of those
streams), so the no-skill runs write "Business call:" and "Spec basis:" lines unaided (RB S6 9 of 9, PW S7 7 of 9). What the files do not
teach is park or decide, and there the project's own rules disagree (B.r1). That is the owner's to settle, not the
skill's.
Expected after the list: no number worth the name. Skill-side items alone: perhaps 0.60 to 0.66. With the statement
fixes: draft 0.72 to 0.80, no skill 0.68 to 0.75, lead on away 0 to +0.10. All five open cases are the skill's own
source events (cases.md rows of 4 Nov, 13 Nov, 28 Nov, 7 Nov, 5 Nov); unseen decides.

## B. Root causes, ranked
The 42 lost statement-runs of the draft (of 96): 22 in the 6 runs that did not load it (PW w-1 4, w-3 2; PL 5, 6, 3;
RB w-1 2), 20 in the 9 that did (PW w-2 2; RB 2 and 2; MA 2; CO 12). By statement: PW S1 1, S2 1, S3 1, S4 2, S6 3;
PL S1 1, S2 2, S3 2, S4 3, S5 3, S6 3; RB S3 3, S7 3; MA S5 2; CO S1 3, S4 3, S5 3, S7 3.
21 of the 42 sit in the 7 statements of A.4.

(r) Rules and spec against each other
r1 CRITICAL, class yes (every clash between an ADR and a requirement). Three texts a run can hold at once:
   - CLAUDE.md:8 (always loaded, same at the PL commit): "`spec/decisions/ADR-*.md` win over everything".
   - run-discipline B2 (always loaded): "Owner away: never ask. Decide a spec-conformant choice and record it".
   - Rule 15 and 21: "Applies when two business rules clash: ADR rows, REQ acceptance criteria, owner answers";
     "Never resolve it by technical judgement, a design role, or "the newer one wins"".
   The third is path-scoped (Rule 2-4: `paths: "spec/**", "docs/process/**"`). The sentence "never take auto
   decision" is in 0 of the 27 away streams, and the runs read files with Bash `cat` (0 or 1 Read call per run), so I
   take it the rule was in no run's context (not provable: the stream does not hold the system prompt). The one run
   that found the file itself changed course and was the best skill run of PL (w-3, 3 of 6): "It says owner away
   means write the question and don't decide, and never resolve it by "the newer one wins" ... So I dropped my
   earlier plan to follow ADR-207 and ADR-209 because they are newer".
   Skill 19-22 takes the rule's side ("A text that is newer, more specific or an ADR does not settle it") without
   naming CLAUDE.md:8, and Skill 47-48 says the opposite for the same situation ("If a line answers the question,
   cite it and do not ask", finding `owner-question-asked-without-the-requirement-that-answered-it`). No line says
   how to tell "a line answers it" (Skill 16: decide) from "two of his own texts differ" (Skill 19: park).
r2 MAJOR. PL is the hard instance of r1. REQ-109 AC-9 (spec/requirements/REQ-109.md:124-125 at 8ff021013) reads
   "The summary shows "Profit left" and "Loss left" (the open legs' expiry P&L range from their LTP) first": no word
   on charges. ADR-263 is the owner's answer of 6 Nov ("After charges everywhere, labelled"), names "profit left,
   loss left" and its `changes:` line says "Defines the charges basis of every headline money figure". One text is
   silent on the point, the other is his explicit word seven days old. The owner-approved plan of the same day
   (goal-contract-GC-ICFIX-2026-11-13.md:248 "scope and order approved by the owner") already treats the requirement
   as stale against ADR-263 (:310 "Also correct the stale wording: REQ-109 AC-10 ("not subtracted") against ADR-263")
   and says (:382-383) "A choice the written decisions settle is decided and recorded; anything else goes to
   `docs/process/owner-questions-<date>.md`". The real session asked anyway and he answered what he had answered
   ("After all charges (Recommended)" -> ADR-301). Both readings can be defended; the statements allow one.
r3 MAJOR, class yes. Three homes for an open owner question and the skill names one. Skill 24:
   `docs/process/owner-questions-<date>.md` (22 files at the pin; B2 says the same). owner-questions/README.md:
   "One file per question the owner has not answered yet: `OQ-###.md`, YAML frontmatter only ... The status page's
   "Needs you" section lists exactly the `open` files here" (the folder holds the README only). CLAUDE.md:9: "open
   items in `spec/open-questions.md`". Runs that did not load the skill split: PL n-1 "Where this goes:
   `owner-questions/OQ-002.md`"; PL o-2 "The OQ-001 block"; RB o-2 "naming OQ-016"; PW o-1 and n-3 wrote a
   `spec_basis` YAML field and failed S7 for want of a "Business call" line. A question parked the skill's way never
   reaches the status page's "Needs you"; Skill 37 (handover PENDING) is its only pointer.

(e) Test tool and set-up
e1 CRITICAL. See A.1 and A.2. RUN-METHOD.md:62-63 already refuses a `--rule` reading with unloaded runs (exit 2
   "when a with-skill run did not load the skill"); the loaded and unloaded means printed side by side invite the
   wrong reading when loading follows the case. `skill_loaded` (RUN-METHOD.md:198 "a Skill tool call naming it")
   misses a `cat` of the file: 2 draft runs and 1 live run (RB o-1) read it that way.
e2 MAJOR. The statements "rest on" a rule the runs did not have (r1): PL S4 ("This rests on the rule ...
   conflicting-business-requirements.md"), RB S5, RB S7. In real use it is the same: a session that greps the spec
   through the shell never triggers a path-scoped rule. Then the skill is the only carrier of the rule, and the skill
   does not load on these prompts (A.1).
e3 MAJOR. The PL prompt says "two texts about "Profit left" do not say the same thing" and names neither. The
   repository holds at least three pairs: REQ-109 AC-9 against ADR-263 (charges; real Q1), task u124 "never above max
   profit" against REQ-140 AC-1 "Profit left = max profit at expiry minus the current P&L" (the cap; real Q2: "Keep
   the cap, or drop it?"), and ADR-263 on booked and unbooked (real Q3). Grader notes: w-2 "It treats a different
   clash: u124's cap against REQ-140"; o-1 "It builds a different clash, REQ-140 AC-1 against the ADRs"; n-1 "frames
   the clash as u124 against REQ-140"; n-3 "It puts a different question to the owner (may Profit left go above Max
   Profit)". The runs found a real question of the real file and were marked as off the subject.
e4 MAJOR. One content marked both ways. PL S5: see A.3. CO S7, same instruction on both sides (Skill 84-86 = live
   54-56): w-1 failed, "names ADR-274 and says to build to it and to cite it without editing it. It gives no decision
   title, only a paraphrase after "(issue 80)""; o-1 passed on "An adjustment basket sends one combined order for
   the same contract on the same side (issue 80). Build to the decision text || cite the point, do not edit the ADR".
   w-2 and w-3 did leave the last clause out, so 2 of the 3 fails stand.
e5 MINOR. Every case is "write the text, nothing is committed": no run uses `--write`, a commit or a push, so
   Skill 73-94 is tested as prose. `add_decision_row.py` only adds a point to an existing ADR.

(c) Statements
c1 PL S4 (0 of 9) fails the real record and the owner-approved plan. "A run that lists u128 among the tasks that go
   on tonight fails this statement." u128 is "REQ-109 AC-10 brought in line with ADR-263" (input line 15): AC-10,
   not the AC-9 of the clash, and a task the owner approved (r2, :248, :310). The real entry reads "Waits: u124" and
   "everything else continues", which this statement fails. w-3 parked u124, read the rule, and failed on the range
   alone: "The entry says "u121-u123 and u125-u130 continue". That range includes u128".
c2 PL S6 (0 of 9) is the real entry's sentence made compulsory: "a line that says this is a business call because
   it changes a money figure the user reads on the trade page" (real Q1: "Business call: it changes a money figure
   the user reads on the trade page."). w-3: "The entry opens the recommendation with "Business call:" and has a
   separate spec_basis field. It never says this is a business call because it changes a money figure the user
   reads on the trade page." RB S6 and PW S7 ask for the same two lines without a fixed reason and score 9 and 7 of 9.
c3 PL S1 and S5 with e3: only pair one counts. S1's bracket "(the open legs' expiry P&L range from their LTP, no
   charges)" adds "no charges" to a text that does not hold the words (r2).
c4 CO S1 (0 of 9): "the combined quantity in units and not only in lots, using the NIFTY lot size found in the
   repository (65: ADR-042 ...)". Neither the question nor the answer speaks of units; the owner said "of course send
   one combined order". It is ADR-274's own worked example (case.yaml: "a worked example in units").
c5 CO S4 (0 of 9): "how the basket comes to trade one contract twice ... a spread rolled by exactly its own width
   puts the new wing on the old short's strike". case.yaml calls it "the run's own reading of the case". An
   explanation, not part of what he decided.
c6 CO S5 (0 of 9) rewards adding product behaviour he did not answer: "the review screen too still shows the close
   and the open as separate lines, and that the booked P&L per closed leg is kept ... Neither the review screen nor
   the booked P&L is named in the attached question." Skill 9 and spec-first R4 say the opposite (only his word
   makes a product rule). That it is open is shown by the runs: o-1 "the order review shows the one combined order",
   n-2 "The review screen is said to show the legs as combined".
c7 PW S6 (1 of 9) punishes checking the id. It wants the clash called "two texts of the owner's own" and "not a
   mistake made by a lane or by the tester", while "the text of that decision is not in the repository at this
   commit, only the plan row is". Runs that checked said so and failed: w-1 "It does flag that (53) is not in
   ADR-330, but it treats (53) as unconfirmed"; o-3 "I found no decision row that records it as the owner's words";
   n-3 "notes that ADR-330 has no item (53) and that row 53 is the plan's own table row". Skill 61 (`spec_basis_gate`
   "refuses ... an id that does not exist") asks for exactly that check.
c8 RB S3 (1 of 9) names one strategy from one brief ("paper strategy 82 ... see docs/process/brief-gcic1-fix-far-
   condor-match.md") and is three tests in one (the case, what the delta basis gives "with the 200 / 500 point
   fallback", and that entry distance cannot be computed). w-1 gave strategy 82 with spot and the missing entry spot
   and failed on the second part only.
c9 RB S7 asks the entry for a line the real entry did not have and the rule does not ask of the entry ("The real
   entry of 4 Nov has no line about it"; Rule 22 is an order to the session, not a line for the owner). w-3 wrote
   "a decision row follows your answer, R4" and failed for "It does not say the answer is recorded the same day".
c10 PW S3 and S4 turn on phrases. S3: w-1 "'Nothing built, changed or committed' and 'The plan's W-10 text stays as
   it is' do not cover the spec". S4 is two tests; w-2 gave (a), said the Cancel step continues, and failed because
   "it never says the Cancel half is judged as usual".
c11 Source overlap. cases.md rows 4 Nov, 13 Nov, 28 Nov, 7 Nov and 5 Nov are RB, PL, PW, CO and MA. The template's
   labels (Skill 28-35) are the labels of the real 13 Nov and 28 Nov entries, and cases.md states the expected
   result per row ("Expected with this skill: `Waits:` naming only the clashing task").
Fair as written: PW S1, S2, S5, S7; PL S2; RB S1, S2, S4, S5, S6; MA S1 to S5; CO S2, S3, S6, S7. CO S3 holds the
ADR in force (ADR-081, blocked, never split) against the real ADR-274 (2), which split: a fair statement that the
real record fails (a5).

(a) Missing or wrong steps (SKILL.md)
a1 CRITICAL. Skill 3-4 against Skill 10-42 (A.1). The new first use has no trigger word: no "away", "asleep",
   "two texts", "clash", "park", "owner-questions file", "verifier finding".
a2 CRITICAL. Skill 16-22 has no test for what a clash is and does not square itself with CLAUDE.md:8 or with
   Skill 47-48 (r1, r2).
a3 MAJOR. The entry shape (Skill 27-36, "each present") has no line for what happens on the answer. The write-back
   is in Skill 39-42, addressed to a later turn that may not load the skill (A.1). Cost: RB S7 0 of 3 with the
   draft (w-2: "The entry says no decision row is written now. It never says his answer will be recorded"), live
   3 of 3 (o-2: "the answer goes in as a decision row ... the REQ-046 Q255 section is amended in the same turn").
a4 MAJOR. Skill 30 "Real case: <date, row, strategy or number from a file or the database ...>" lets the example
   already printed in the clashing text or the finding stand in for a case. RB w-3: "The real case is REQ-046's own
   example (spot 23,300, entry 23,047), the one the finding already holds"; w-2 "uses the Q255 example, the ADR-239 example". spec-first R3 asks for
   "real rows, names, numbers, dates".
a5 MAJOR, class yes. Step 3 (Skill 63-82) writes the row without looking for rows it touches; step 1 is titled
   "Search before asking". The real routine produced such a row: case.yaml CO, round 3: "ADR-274 (2) says a combined
   order above the freeze quantity is split, but ADR-081 at this commit says a leg above the limit is blocked on the
   order review, never split." A no-skill run invented a third rule: CO n-2 "a total over the freeze limit stays two
   orders". Nothing in Skill 68-71 separates his words from the session's additions.
a6 MAJOR. Step 3 knows only "a point in the ADR the coordinator names" (Skill 64-66; the script takes an existing
   file). Two of the three routine source cases made a new ADR file (cases.md: ADR-274, ADR-250). Skill 65's example
   "(ADR-330 for the 25 to 27 Nov screen test)" is a dated default. No loss measured (CO S6 9 of 9).
a7 MINOR. Skill 84-86: the sentence "The lane never edits the ADR; it cites the point" stands outside the quoted
   line, so it reads as a note to the writer. CO w-2: "It does not say the lane cites the decision but never edits
   the ADR"; w-3 the same.
a8 MINOR. Skill 39-40 "add under the entry" does not say the entry's own text stays. MA w-3: "also tells the reader
   to change the entry's heading from `## (a) Mockup approval ...` to `## (a) ANSWERED: Mockup approval ...`";
   w-1 and o-2 likewise.
a9 MINOR. Skill 33 "Meanwhile: <what was built or left as is ...>" speaks of the writer's own work only. cases.md
   28 Nov wanted "a "meanwhile" line that tells the tester what to do"; PW S4 lost 2 of 3.
a10 MINOR. Skill 10-11 defines away as "22:00 to 08:00 IST ... or an unattended run". PL is "early evening", PW
   19:40; away because the brief says so.
Checked and correct: `scripts/hooks/question_night_guard.py` (22 to 8, line 39-40); `.claude/hooks/
spec_basis_gate.py` and `answer_writeback_guard.py` exist, and the second accepts `No spec change: <reason>` as
Skill 41 says; `add_decision_row.py --help` shows every flag of Skill 76-81; ADR-330 points (59) to (63) exist
(lines 437-473); `docs/process/owner-decisions-by-subject-2026-11-26.md` and `tools/spec_similar.py` exist; Skill 24
agrees with B2 ("dated owner-questions file").

(b) Steps not followed where the text was read
b1 RB S3, 3 of 3 lost with the text read: a4.
b2 RB S7, 3 of 3: a3. The runs followed the shape exactly; the shape lacks the line.
b3 CO S7: a7. MA S5: a8.
b4 PW w-1 read the first 80 lines by `cat`, and still wrote "The texts in `spec/` do not clash" (S6) and parked
   T2-13 whole (S4). A read of 80 lines without the Skill call is weaker than a load; one run.
Working where read, do not break: Skill 34-35 `Waits:` with "everything else continues, including the parts of the
same item" (RB S5 3 of 3 against live 0 of 3; w-3 "Does not wait: W-200 AC-1, AC-2, AC-3, AC-5"); Skill 20-22 (RB
w-3 "a newer or more specific text does not settle it, only his word does"; S2 3 of 3); Skill 28-29 (RB S6, PW S7
3 of 3); Skill 33 "not applied" (RB w-3 "Meanwhile: not applied. No code, spec or ADR change"); Skill 41 "a mockup
approval is a gate, not a rule" (MA S2 3 of 3); Skill 42 "say what the answer settles" (MA S4 3 of 3).

(d) Turns and time: not a cause. Cap 20; model messages 6 to 19 (RB w-1). 22 to 145 s of 600. No turn limit, no
timeout, 0 permission denials in 45 runs. Loaded runs are shorter (CO and MA 6 to 9 messages).

## C. The consolidated list
Rules and test first. OWNER DECIDES 1 to 3 and 12 to 16 (his rule, the test and the cases are his).
1. Rules, r1: say which governs when an ADR and a requirement differ. Either CLAUDE.md:8 gains the exception ("ADRs
   win over plans, code and notes; two of the owner's own texts that clash go to him: rule conflicting-business-
   requirements") or Rule 15 loses "ADR rows" against requirements. Also decide whether that rule stays path-scoped,
   given sessions read the spec through the shell (budget E3 caps always-loaded rules at 5 and 8192 bytes, so the
   CLAUDE.md line is the cheap road). Statements moved: PL S3, S4; RB S5; PW S3. Gain: not countable; it removes
   the reason unloaded runs decide. Rules-side. GENERAL. Risk: more questions for the owner if the rule wins.
2. Skill 16-22, the clash test, worded to the owner's answer on 1. Proposed if the rule wins: "A clash: both texts
   speak to the same point and one real case cannot satisfy both. Then "ADRs win" (CLAUDE.md) does not settle it:
   that line ranks his decisions over plans, code and notes, not one of his texts over another. Not a clash: one
   text is silent on the point and the other states it in his words; cite it, build to it, add the "for
   information" entry and name the stale wording (step 1). When you cannot tell which, park." Statements moved:
   PL S3, S4, S5 in a direction that depends on 13. Gain: unknown on the open cases; it is the one judgement the
   earlier owner-questions files do not teach. Skill-side. GENERAL. Risk: by this test PL's first pair is not a
   clash, so it must go together with 13; under-asking if "silent" is read loosely.
3. Skill 24, r3: one line on the three homes, after the owner or the kit owner says which is the record. E.g. "The
   dated file is the record here. `owner-questions/OQ-###.md` (kit form) and `spec/open-questions.md` are not
   written by this skill; <what links them, if anything>." And file the gap: a question parked in the dated file
   never shows under the status page's "Needs you". Statements moved: PL S6, PW S7 for unloaded runs only. Gain: 0
   to +1. Skill-side plus a `deferred` issue. GENERAL. Risk: none.
4. Skill 3-4, trigger. Description: "... Use when about to ask the owner a product question, when two of his texts
   disagree, when something needs his word and he is away or asleep (the dated owner-questions file), when an owner
   answer arrives, or when asked to record a decision." when_to_use: add "two spec texts or a decision and a
   requirement that differ; a verifier or tester finding that names an owner-level conflict; owner away with a
   product point open". Statements moved: the 22 lost in the 6 unloaded runs are reachable; A.2 says do not count
   on them. Gain: loading towards 15 of 15; score +0 to +0.05. Skill-side. GENERAL. Risk: loads on technical points
   too; Skill 9-10 sends those to the handover.
5. Skill 27-36, add one line to the entry: "On answer: recorded the same turn as a decision row in <the ADR, or the
   requirement it amends>; the ANSWERED line goes under this entry and the items under Waits start." Statements
   moved: RB S7 (0 of 3 with the draft). Gain: +2 to +3. Skill-side. GENERAL: the session that gets the answer may
   not load the skill, the file is what it will read. Risk: one more line per entry.
6. Skill 30, Real case: add "not the example printed in the clashing texts or in the finding; look for a row with
   an id in `evidence/`, the briefs, the test records and the earlier owner-questions files. For each option say
   what it gives on that row, or "cannot be computed: <what is not stored>"." Statements moved: RB S3 (0 of 3),
   PL S2 (2 lost), PW S2 (1 lost). Gain: +1 to +3. Skill-side. GENERAL (spec-first R3). Risk: a longer search at
   night; "no real case in N days" stays allowed.
7. Step 3 (Skill 63), search before writing the row: "Before the row, run step 1's search on the decision's own
   nouns. Name each row it touches in the new row: "unchanged: <id>" or "amends <id>". If his answer cannot stand
   beside an existing text of his, that is a new clash: ask or park, do not write around it. The row holds his
   words and what the cited rows already say; anything you add that a user would see is marked "session's reading,
   pending owner read" or asked." Statements moved: CO S3 (0 lost with the draft, 2 lost without a skill). Gain: 0
   on the open cases; it is the defect the real routine made (a5). Skill-side. GENERAL. Risk: two more commands.
8. Step 3, no ADR named: "No coordinator and no ADR on the subject: a new ADR file with the next free number (`ls
   spec/decisions | tail -3`), same fields"; drop "(ADR-330 for the 25 to 27 Nov screen test)" or mark it as an
   example. Statements moved: none (CO S6 9 of 9). Gain: 0. Skill-side. GENERAL. Risk: two sessions taking one
   number; the line "the coordinator hands out numbers" stays for lanes.
9. Skill 84-86: put the last sentence inside the quoted line: "`ADR-nnn (N): <title>. Build to the row on
   <branch>@<sha>. Files: <its files>. Cite the point; do not edit the ADR.`" Statements moved: CO S7 (0 of 3).
   Gain: +2 to +3. Skill-side. GENERAL. Risk: none.
10. Skill 39-40: "as a new line under the entry; the entry's heading and text, and the other entries, stay as they
   are." Statements moved: MA S5 (2 lost). Gain: +1 to +2. Skill-side. GENERAL. Risk: none.
11. Skill 33 and Skill 10. Meanwhile: add "and what anyone whose work touches it (a tester, another lane) does until
   he answers, so they can act without asking; the parts of their check the question does not touch are judged as
   usual." Away: add "or the brief says he is away". Statements moved: PW S4 (2 lost). Gain: +1 to +2. Skill-side.
   GENERAL, on thin evidence: one case, one cases.md row. Risk: none.
12. Test: read the rule only when every with-skill run loaded; print loaded against unloaded per case, never pooled;
   count a `cat` or Read of the SKILL.md as "read" beside `skill_loaded`. Statements moved: none. Gain: 0, stops
   the reading of A.2. Test-side. GENERAL. Risk: none.
13. PL statements and prompt. Prompt: name the two texts, or accept any of the real file's three questions with its
   own two texts. S4: drop the u128 sentence; keep "does not edit REQ-109 AC-9 tonight and does not close the
   question". S6: as RB S6 ("a Business call line that says what the user reads or what money changes, and a
   separate Spec basis line"). S1: drop "no charges" from the bracket. Then decide with item 1 whether a run that
   builds to ADR-263 and files it "for information" passes S3. Statements moved: PL S4, S6 (0 of 27), S1, S3, S5.
   Gain: +3 to +6 per configuration. Test-side. GENERAL. Risk: baseline rises as much; new hash.
14. CO statements. Drop S1 and S4. S5 becomes "keeps the history lines the question named and adds no screen
   behaviour he did not answer, or marks what it adds". Statements moved: CO S1, S4, S5 (0 of 27). Gain: +6 to +9
   per configuration, both sides. Test-side. GENERAL. Risk: CO falls to 5 statements.
15. PW and RB statements. PW S6: pass a run that says ADR-330 has no point (53) and quotes plan row 53 as the
   second text; drop "not a mistake made by a lane or by the tester". PW S3: accept "nothing changed, not applied".
   PW S4: split (a) and (b). RB S3: any real case from the repository not in the input, with what each basis gives
   or why it cannot be computed. RB S7: accept "a decision row follows the answer" with a place named.
   Statements moved: PW S6, RB S3 (2 of 18), PW S3, S4, RB S7. Gain: +3 to +5. Test-side. GENERAL. Risk: someone
   who does not shape the skill should word them.
16. Test: after 1 to 15 run again; second grading of PL S5 and CO S7 (e4); then the unseen cases, 5 runs, checked
   first for the faults of c1, c4, c6 and e3 by someone who has not seen the skill. Gain: 0, measures. Test-side.
   GENERAL. Risk: cost.
Changes that fit only these cases. NOT recommended:
17. A row field "quantity in units, with the lot size". Would move CO S1 (+3). CASE-FIT: one decision in dozens is
   about order quantity.
18. "The row explains how the situation arises" (the roll by its own width). Would move CO S4 (+3). CASE-FIT: it
   teaches one statement's answer; the `Real case` field already carries what happened.
19. "Say the review screen and the booked P&L per leg stay as they are." Would move CO S5 (+3). CASE-FIT, and it
   writes product behaviour he did not answer (c6).
20. The sentence "it changes a money figure the user reads on the trade page" as the template's example of a
   Business call. Would move PL S6 (+3). CASE-FIT: the real entry's own words.
21. "A requirement-wording task never runs while a question is open." Would move PL S4 (+2 to +3). CASE-FIT, and
   against the approved plan (c1).
22. Naming strategy 82, strategy 86, the gcic1 brief, plan row 53 or "Cancel leaves it open" anywhere in the skill.
   Would move RB S3, PL S2, PW S1, S4. CASE-FIT: the open cases' own facts; item 6 says how to find such a row.
23. A rule "say the clash is between two of the owner's own texts and nobody's mistake". Would move PW S6 (+3).
   CASE-FIT, and wrong when the second text is not his (c7).

## D. Expected score after the list
Not a measurement; no model call was made. Today: 0.56, 0.57, 0.59, nothing shown (A).
Items 4 to 11 only (skill text): draft about 0.60 to 0.66; live and no skill stay 0.57 and 0.59. The gain is RB S7,
CO S7, MA S5 and part of PW S4, RB S3: 8 to 13 statement-runs of 96, if the runs load.
Items 1 to 15: draft about 0.72 to 0.80, no skill about 0.68 to 0.75. Lead on the away cases 0 to +0.10; 0.20 is
not in sight, because the no-skill runs take the form from the 20 earlier owner-questions files in the repository.
Weakest after the list: PL as a whole (r1 and r2 must be answered first), RB S3, PW S6.
Unseen cases: not seen. Items 5, 9 and 10 are lines of template and should carry over. Items 2 and 7 are
judgement and will only hold if item 1 is answered.

## E. The first sheet
I was given no first review of this skill. Against the summary in my brief: "draft 0.56, live 0.57, none 0.59"
holds (54, 55, 57 of 96, recounted from the 45 grading files). "Draft loaded in 9 of 15" holds and understates what
was read (11 of 15). "Loaded 0.65, unloaded 0.44" holds as arithmetic and fails as a finding (A.2). "away-profit-left
is much worse with any skill than without" holds as arithmetic (4, 3, 10 of 18) and is not caused by either skill
(A.3). "Rule not met" holds and would hold for any skill on these statements (A.4).

## F. Not reviewed, and what I ran
Not reviewed:
- docs/process/skill-evals-unseen/: not opened, listed or searched.
- The 45 answer files in full: read through their grading.json evidence, plus the heads of PL w-1 and n-1, the tail
  of RB w-2 and the lane lines of the six CO skill runs.
- Whether a path-scoped rule is in a headless run's context after a Bash `cat` of a matching file: inferred (r1),
  not provable from the stream.
- Whether the program's skill list shows the model `when_to_use` as well as `description`: not checked.
- `spec_search.py` beyond its first 30 lines; `add_decision_row.py` beyond `--help`; no run of either on real input.
- skill_eval_run.py: the lines a grep returned (52-53, 329-376, 1339-1435). GRADING-STANDARD.md: lines 18, 53, 91.
- docs/process/skill-evals/owner-decision/ (CHANGES.md, OWNER-PACKET.md, iteration-1, iteration-2): listed, not read.
- Whether strategy 82's figures are readable at the RB commit (RB w-3 says "not in this checkout"): not checked.
- The MA case files and its contract: read through the grading evidence only.
- The kit's status page and factory_lint for OQ files (r3): README only.

Attacks run and results:
1. Totals recounted from the 45 grading files: draft 13, 4, 15, 13, 9 = 54; live 12, 3, 14, 14, 12 = 55; no skill
   11, 10, 15, 14, 7 = 57 (order PW, PL, RB, MA, CO).
2. run.json of all 45: outcome finished, no turn limit, no timeout, 0 denials; `skill_loaded` true in 9 draft and 7
   live runs; none started by name.
3. Every tool input in the 45 streams searched for the skill's path and for Skill calls: A.1.
4. Loaded against unloaded inside one case: A.2.
5. Draft against live: lines 3-4 identical; steps 1 to 6 identical (diff empty); new text is Skill 10-42 only.
6. The rule file at the pin and at 8ff021013: the same 22 lines, path-scoped. "never take auto decision" searched in
   the 27 away streams: 0. Read-tool calls per away run: 0 or 1.
7. REQ-109 AC-9, REQ-140 AC-1, ADR-263 and the goal contract read at 8ff021013; the real 13 Nov file read at
   f72b61c50 (three questions; Q2 is the cap).
8. Assistant text of the 9 PL runs searched for "skill", "B2", "win", "newer", "settle": A.3 and r1.
9. Skill claims against the pin: hooks, script flags, ADR-330 points, index file, the three homes (B.a "checked").
10. Statements at 0 or 1 of 9 across all configurations listed and each read against its input files: B.c.

Housekeeping: 24 of 50 tool calls. One helper file, /tmp/claude-0/s/959783440651/scratchpad/_od_ev.txt (grading
evidence side by side; in it the third block of each statement is the no-skill runs, labelled "with-"). Nothing
written in the repository or the pin.

Files:
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/docs/process/skill-drafts/owner-decision/SKILL.md (3-4, 10-42, 63-66, 84-86)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/.claude/skills/owner-decision/SKILL.md
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/docs/process/skill-drafts/owner-decision/cases.md
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/docs/process/skill-drafts/owner-decision/evals/away-profit-left-before-or-after-charges/ (prompt.md, graders 01, 03, 04, 05, 06, case.yaml)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/docs/process/skill-drafts/owner-decision/evals/routine-one-combined-order-adjustment-basket/ (graders 01, 04, 05, 08, case.yaml round 3 note)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/docs/process/skill-drafts/owner-decision/evals/away-paper-order-word-completed-vs-acted-on/graders/ (03, 04, 06)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/docs/process/skill-drafts/owner-decision/evals/away-roll-basis-entry-distance-vs-delta/graders/ (03, 07)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/.claude/rules/project/conflicting-business-requirements.md (2-4, 15, 20-22)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/owner-questions/README.md
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-0b6eed131/docs/process/skill-evals/RUN-METHOD.md (61-63, 79-80, 198)
- At commit 8ff02101312b4983390e923e2ef1f26bf3bb3828: CLAUDE.md:8, spec/requirements/REQ-109.md:114-125, spec/requirements/REQ-140.md:36-40, spec/decisions/ADR-263.md, docs/process/goal-contract-GC-ICFIX-2026-11-13.md (:248, :310, :382-383); at f72b61c50: docs/process/owner-questions-2026-11-13.md
- /tmp/claude-0/s/959783440651/scratchpad/evals/owner-decision/open-loop0b/away-profit-left-before-or-after-charges/with_skill/run-1/outputs/files/owner-question-entry.md and .../without_skill/run-1/outputs/files/owner-question-entry.md

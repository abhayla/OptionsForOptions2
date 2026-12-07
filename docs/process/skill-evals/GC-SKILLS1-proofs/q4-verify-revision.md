Verifier: verifier 2026-12-07 04:43 IST; built nothing in this task

Hook note: three of my read-only calls were followed by "REFUSED: the verifier must not write files; under evidence/, work/ or spec/ this call left: deleted: spec/SPEC-DEVIATION.md (in .../.claude/worktrees/agent-ab1b1871f07589964) ..." and later the same text for worktrees/agent-aeb368457badf2768. Both lists name only paths inside `.claude/worktrees/`. "Nothing was moved, copied or restored (the orchestrator must check each path)". I wrote no file. After the first refusal I re-ran the call once. The tool output of the other two calls was still shown, so I used it.

ITEM 1 Scope: PASS
commands: `git show --stat 0c0903bfd`; `git diff 0c0903bfd~1 0c0903bfd --stat -- .../evals`; `git diff 315ec07a0 HEAD --stat -- .claude/skills/owner-decision`; `cmp` of both scripts against 315ec07a0; `diff` of SKILL.md against the live copy.
observed:
- 13 files: SKILL.md, grader files, 2 case.yaml, CHANGES.md, cases-and-statements.md, q4-revise.txt.
- No prompt, input file or `.claude/skills/` change. The live skill is unchanged since 315ec07a0.
- add_decision_row.py and spec_search.py are identical to the live ones.
- Frontmatter is unchanged. The only hunk against live is lines 11-42, the away section. Steps 1 to 6 are byte-equal to live.
- Sizes (lines/bytes): live 64/4547; pre-revision 89/6527; now 94/7115 (+588 bytes).
attack: looked for edits outside the away section and write-back; none.

ITEM 2 Statements (round-1 gradings read for each)
- combined 3: FAIR. ADR-081 at acef76646 says "blocked on the order review with the reason and the limit, never split", and ADR-092 widens it to adjustment orders. The inputs do not mention freeze. An old run can meet it with one grep, and it was corrected to the repo's fact, not weakened. No mirror in SKILL.md.
- mockup 4: FAIR BUT TAILORED, and the weakest. The new text says "gate 0b/0c satisfied" meets it. That is the exact phrase the round-1 with_skill run wrote, and that run was graded fail. Re-graded, it now passes. The statement also mirrors the new write-back sentence, "say what the answer settles for the work: which step, gate or waiting item it releases".
- mockup 5: FAIR. Position in the file is dropped. At 0603f4181 owner-questions-2026-10-25.md lines 39, 62, 84 and 112 put "ANSWERED <date>: ... No spec change:" under the entry. No mirror in SKILL.md.
- profit 1: FAIR. The quoted words sit inside REQ-109 AC-9 (lines 114 to 125), so REQ id plus words identify it. Both runs failed it only on the AC number, so the loosening is symmetric.
- profit 4: FAIR, but mirrors the Park bullet almost word for word ("already settled", "for information", "none"). At 8ff021013 the rule lists "ADR rows, REQ acceptance criteria, owner answers", asks ONE question quoting both texts, and says owner away "do not decide". The real session also asked it (Q1, answered ADR-301). Caveat: CLAUDE.md there also says "ADR-* win over everything".
- No statement is UNFAIR or NOT CHECKABLE, so no rewording is required.
- Optional rewording for mockup 4: drop the example phrases and require "screen work is now approved by his own answer, not only that it stands".

ITEM 3 Skill changes
- None carries a case id, number or file name. The ADR-330 and W-ids in SKILL.md predate this revision.
- Each is tied to a real round-1 grading line. Rows 1, 2, 3 and 5 I checked directly; row 4's grading line is truncated but consistent.
- Row 1 restates profit 4 and 6. Row 2 restates paper 4(b), profit 3 and roll 5. Row 3 restates profit 5 and paper 5. Row 4 restates roll 3. Row 5 restates mockup 4.
- All five are also good habits for a real case.
- Count: 7 statements are passable by following an added sentence (profit 4, 5, 6, paper 4, roll 3, mockup 4, profit 3). Up to 11 of 32 if the partial ones count (paper 5, roll 4, roll 5, profit 1).
- The older "a mockup approval is a gate, not a rule" hint also predates this revision and echoes mockup 2.

ITEM 4 Routine cases: PASS, with a caveat on change 5
- Re-graded on the round-1 outputs: mockup new about 1.0 vs old 0.8 to 1.0; combined new 0.57 vs old 0.29. Neither is lower.
- Change 5's cause is only partly confirmed. The round-1 with_skill run did write "gate 0b/0c satisfied" and "0b DONE". What it left out was that the screen work is now approved by his answer: its ANSWERED line says "the contract already states it... stands". The old run wrote "gate 0c is now met by the owner's own word".

ITEM 5 Checks
- `workflow_scan.py --check-skills --require-evals owner-decision --drafts` printed `PASS owner-decision: 5 cases` and then the NOTE line.
- `--check-drafts` printed PASS owner-decision and the NOTE line.
- quick_validate printed "Unexpected key(s) in SKILL.md frontmatter: when_to_use". This matches q4-revise.txt. The live skill fails identically, so it is not caused by this revision.

ITEM 6 For the owner
A second-round gain can partly be the skill matching its statements. Seven statements, up to eleven, can now be passed by following a sentence added after round 1, and one round-1 failure (mockup 4) was loosened to fit its own output. The honest signal is in the statements the added sentences do not touch: profit 2, paper 6, roll 1, 2 and 7, and combined 4, 5 and 7. The combined 3 statement also carries signal: it needs the run to read ADR-081 itself.

VERDICT: PASS

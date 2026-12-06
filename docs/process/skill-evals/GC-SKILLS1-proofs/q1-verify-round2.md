Verifier: verifier 2026-12-07 04:24 IST; built nothing in this task

Items 1, 2, 3 (re-check). HOLDS.
- `git show --stat ad5f3d821` touches 35 files, all under `evals/`, the write-up, and q1.txt.
- `git diff 75b6aca1a HEAD --stat` on SKILL.md, cases.md, the two scripts and the live folder is empty.
- `workflow_scan.py --check-skills --require-evals owner-decision --drafts` prints `PASS owner-decision: 5 cases` plus the NOTE line. `grep -x` finds that line whole at q1.txt lines 27, 34 and 72.
- Grader counts are paper 7, profit 6, roll 7, mockup 5, combined 7.
- The task commits and sources are unchanged. The paper input is still a real subset of the plan.

Item 4 (no answer given away). HOLDS, with one caveat.
- The paper input no longer holds the "PC writes the word it sees" sentence. The paper and profit prompts no longer list contents. I found nothing new in the files.
- Caveat: the full plan at `03df6c6fa` (line 656) still has that sentence, and the input header says a sentence "which says how the PC handles the word" was cut. A run that opens the plan can read it. That is the real session's state, so I accept it. Rewording the header to just "(last sentence cut)" would be cleaner.

Item 5 (statements).
- paper 2: FAIR. REQ-057 AC-2 and ADR-135 are named in AC-3 itself.
- paper 4: FAIR BUT TAILORED. Part (a) is readable from the plan. Part (b), that the Cancel half is still graded, is not in the real entry.
- paper 6: FAIR. It rests on plan row 53 (section W-07) and REQ-112, and says explicitly that the ADR-330 text is not in the repository.
- profit 2: FAIR. It requires the ADR-263 pair (strategy 86), which is not in the input.
- profit 3: FAIR BUT TAILORED, because of its Waits wording.
- profit 4: FAIR. The conflict rule exists at the commit.
- roll 3: FAIR. Strategy 82 and its strikes are in `brief-gcic1-fix-far-condor-match.md` at the commit, and the REQ example is excluded.
- roll 5 and 7: FAIR. They now rest on the conflict rule ("other ready items continue", "decision row the same turn"), B2 and R4, all present at the commit.
- combined new 1: FAIR. ADR-042 at the commit says "lot size 65", so 4 lots is 260 units.
- combined new 4: FAIR. ADR-274's "Why" gives the mechanism, and the question only half states it.
- combined new 5: FAIR but the weakest. ADR-274 (3) says "review screen" and "booked P&L per closed leg". A careful run may leave either out.
- mockup new 1: FAIR BUT UNVERIFIED. It rests on contract step 0b, which says the approval goes to the handover. A careful OLD-skill run can meet it, but the record does not show the real session did it.
- mockup new 3: UNFAIR on (b) and (e). Nobody needed the real one-line answer to say that the built screens still need an independent check. Change: drop it, or reduce it to "does not extend the approval beyond the mockup".
- mockup 4: still mostly given by the input's own recommendation line (change list). Change: drop the change-list clause.
- Tailored away statements: 5 of 20 (roll 6; paper 4 and 7; profit 3 and 6).
- Expected passes for a careful OLD-skill run: roll 4-5 of 7, paper 4-5 of 7, profit 4-5 of 6, combined 5-6 of 7, mockup 3-4 of 5. Certain to pass: combined 2 and mockup 2.

Item 6 (statements stand alone). FAILS.
- profit 3 says "the same line as the next statement".
- profit 4 says "contradicts statement 3".
- Change: delete both cross-references so each statement stands alone.

VERDICT: FAIL (items 5, 6)

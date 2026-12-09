# First prompt for the Claude project "OptionsForOptions2"

Paste the text between the two lines of dashes as the first message in the new project, after the project
instructions have been saved. Written 9 Dec 2026, 16:45 IST. The line marked OWNER CHOICE is the owner's to keep or
delete before pasting.

------------------------------------------------------------------------------------------------------------------------

You are taking over ALL work on OptionsForOptions2 from the separate Claude sessions that ran it until 9 Dec 2026.
Those sessions will be archived. Nothing may be dropped. Do not start any thread yet; first give me the takeover
table described at the end.

READ FIRST, IN THIS ORDER
1. CLAUDE.md and docs/process/standing-direction.md on main.
2. The takeover inventory: docs/process/project-takeover-2026-12-09/INVENTORY.md. If it is not on main yet, read it
   from the branch claude/project-takeover-2026-12-09. Its section 11 lists 27 items in flight and section 12 lists
   what could not be determined. Re-check anything that may have moved since 9 Dec 16:30 IST.
3. On the branch claude/gc-skills2-improve: docs/process/session-handover-2026-12-09-gc-skills2-night.md and
   docs/process/owner-questions-2026-12-09.md (my answers of 9 Dec are recorded there).

WHAT CHANGED BY MOVING HERE
The repository's automatic guards (hooks) do not run in this project's threads. The project instructions restate the
rules they enforced. As your first small task, prove it: list which guards from .claude/project/hooks.json no longer
fire here, and tell me which rule each one protected. Also tell me whether skills and helper definitions under
.claude/ loaded in your first thread.

STATE ON 9 DEC 2026
- main is at the merge of pull request 901 (7 Dec). GC-SKILLS1 is finished: its ledger shows 69 done, 6 declined,
  7 not applicable. Two new skills are live: diagnose-failed-github-checks and run-live-market-test-day.
- Open work is on pull request 903 (draft, branch claude/gc-skills2-improve, 73 commits ahead of main). Its "api"
  check is red: 20 tests fail because they depend on today's date (issue 905). main is probably red for the same
  reason. Nothing can go green until that is fixed.
- On 9 Dec I retired skills 3, 4, 5, 6 and the draft of skill 8, kept the live owner-decision skill as it is, and
  said: stop tuning skills; from now on only the feedback loop on real failures.

OWNER CHOICE (delete this line if you do not agree): I approve fixing issue 905, and issue 902 with it if it is the
same class, now, on its own branch and pull request.

THE QUEUE, IN ORDER
A. Get the checks green: issue 905 (20 date-dependent tests), then issue 902 (scenario tests that fail in market
   hours). One class: tests reading the real clock.
B. Finish pull request 903: bring it up to date after A, correct its stale title, run the handover check and the
   size check of the always-loaded rules (cap 8,192 bytes; last measured 9,029), then tell me it is ready to merge.
C. Issue 686: the market calendar holds 2026 only, so from 1 Jan 2027 every day reads as closed. Load the 2027
   exchange holiday list and prove a 2027 date reads open. This has a hard date.
D. Standing-direction step 3, the first-user failures: issues 627, 680, 682, 686. Step 3 needs one live market day;
   tell me which day you need and what I must do on my PC.
E. Left over from the 2 Dec live day: (c) the memory growth behind issue 888, cause still unnamed; (d) the false
   "active" state TR-051, no fix on main. Each starts with a failing test.
F. Deferred bugs 883, 884, 885, 886 and 876, and deferred tooling issues 895 to 900 and 904.
G. Clean-ups the standing direction allows: one true status record (D-08; six old status pages are stale and
   docs/HANDOVER.md was last edited on 29 Oct), worktree and scratch clean-up (D-11), one triage pass over the 336
   open issues (D-07; closing needs my yes), the demo-ready checklist (its file says draft although I approved it on
   11 Nov; 8 or more rows are unmeasured).
H. Step 4, the tracking journey for one user (work items W-101, W-104 to W-107, untouched since 12 Nov): do not
   start; ask me what comes next after steps A to D.
I. Skills: the owner-decision draft stays a draft until it scores 0.80 on unseen cases; run the feedback loop
   (scripts/process/skill_feedback.py) only on real failures of live skills.
J. Dated: on or after 20 Dec 2026 prepare the request to the shared starter package (the scan-sort-draft-approve
   loop) and the list of kit faults for me to file, since this access cannot reach that repository.

WAITING ON ME (list these back to me, each as one question with your recommendation; do not decide them)
1. Five questions of 28 Nov with no recorded answer (docs/process/owner-questions-2026-11-28.md).
2. Branches: 105 merged branches offered for deletion, 15 unmerged ones needing a decision each, and the held-out
   code branches (docs/process/UNMERGED-BRANCHES.md and the 7 Dec branch audit).
3. Recommendations R1 to R7 of the 9 Dec improve pass; R2 changes a rule I set on 28 Nov.
4. The next live paper test day: none is planned since 2 Dec.
5. Results that exist only on my PC: the round 3 results and the 2 Dec tally. Tell me exactly what to push.
6. Rotating the Cloudflare token.
7. Owner-only matters that stay with me: real orders (ADR-281), the Zerodha ticket and questions Q258 to Q261,
   hosting and any spend.

WHAT I WANT IN YOUR FIRST REPLY
1. The takeover table: all 27 items of the inventory plus anything you found that it missed. For each: what you
   propose (a thread, a question to me, or parked with its issue), its order, and which model does it.
2. The guards check described above.
3. The three threads you propose to start first, and what each will prove. Wait for my go-ahead.
4. Scheduled tasks you recommend, for my approval: a check of main's checks each morning, the 20 Dec item, and a
   check in the last week of December that issue 686 is fixed.
5. Then save to the project memory: where the standing direction, the inventory and the open-questions record live;
   that the guards do not run here; that I approve every merge, every skill and every spend; that the task picks
   the model.

------------------------------------------------------------------------------------------------------------------------

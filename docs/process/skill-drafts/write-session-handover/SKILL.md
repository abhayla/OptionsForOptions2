---
name: write-session-handover
description: Use this skill whenever a session or goal run is ending, pausing or handing to a fresh session, and a handover note has to be written, refreshed or checked ("write the handover", "end of session note", "what does the next session need", "update the handover", a stop hook asking for one). The project has its own five-part shape (DONE, PENDING, BLOCKED, PARKED, NEXT) and rule B3, and past notes cost the next session time when a done claim was not true, a parked item had no issue, or the first step had no command. Do not write the note from memory or copy the previous one's headings; use this skill even when the request looks small. Also use it to lint an existing handover file. Not for the running log of a long session, a goal contract, or the final report of a goal.
---

# Write the session handover

The next session starts cold and trusts what you write. A false "done" costs it a re-check of that row, a parked
item with no issue is lost, and a first step with no command costs a search. Rule B3 in
`.claude/rules/kit/run-discipline.md` sets the shape: one session per goal, a DONE / PENDING / BLOCKED / PARKED /
NEXT handover, and an item with a parked remainder stays PARTIAL and names its issue.

## Steps
1. Read rule B3, the contract or brief of the goal, and the newest `docs/process/session-handover-*.md`. The old
   note is a base to check, not a source of facts: every figure you carry over is re-measured in step 2.
2. Gather the state with commands run this turn: the branch and its last commit (`git log --oneline -5`), the work
   tree (`git status --short`), the commits over main, open pull requests, and the rows of the ledger or status list.
   Write each command and its result line beside the claim it supports. Reason: a claim without a command is
   what the next session ends up re-checking.
3. For every row you would call done, ask whether any commit touched its code after its check ran. If so, the row
   goes to PENDING with the commit it must be run on, not to DONE.
4. Write the five parts of rule B3 as headings, each present even when empty ("Nothing."). Put the goal, branch and
   full commit id at the top.
5. DONE: only what step 2 shows, with the commit, test count or line that proves it. A result that is red, partly
   run or not diagnosed is reported as that, with its name (the failing test, the count), never as green.
6. PENDING: each item says what is left, who does it and what triggers it (a date, an answer, a green check).
7. BLOCKED: each item names who must act, the question file or `spec/open-questions.md` row that holds the question,
   and what stays open until the answer. List every open question, not only the newest.
8. PARKED: every item names an issue number. If none exists yet, file it now (rule B1); write "no issue yet" only
   when the tracker cannot be reached, and then say who files it and with what text. A row with a parked remainder
   is PARTIAL and names that issue (B3).
9. NEXT: the first step is a command in backticks that the next session can run cold, with the time or market
   condition beside it. A script or file you name must exist; if the start commands live outside the repository,
   say where. A decision the owner must take comes before the command, not instead of it.
10. Name things by address: file path, branch, full commit id, issue or pull request number, URL. "The earlier
    file" or "that branch" is not an address.
11. Say what you did not measure or diagnose, and any limit your edits may have crossed (a size cap, a budget).
    (proposed: no real case yet shows this step working.)
12. List timers, background jobs and open lanes that are still armed, and disable the finished ones. (proposed.)
13. (proposed: no real case yet shows this step working; the lint is measured on the corpus only.) Run `python scripts/lint_handover.py <handover file>` from this skill's folder (read-only; it checks the shape
    only, not whether the content is true) and fix every FAIL line until it exits 0. Quote its last line.
14. If the session goes on after the note is written, edit the same file again before the last commit and
    re-run step 13. A note written early and left alone describes a session that no longer exists.
15. (proposed.) Commit the note in the same turn as the work it describes.

## Output
One markdown file `docs/process/session-handover-<date>-<topic>.md`. End your report with the lint's last line and
the list of commands you ran for step 2.

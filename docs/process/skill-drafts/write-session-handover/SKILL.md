---
name: write-session-handover
description: Use this skill whenever a session or goal run is ending, pausing or handing to a fresh session, and a handover note has to be written, refreshed or checked ("write the handover", "end of session note", "what does the next session need", "update the handover", a stop hook asking for one). The project has its own five-part shape (DONE, PENDING, BLOCKED, PARKED, NEXT) and rule B3, and past notes cost the next session time when a done claim was not true, a parked item had no issue, or the first step had no command. Do not write the note from memory or copy the previous one's headings; use this skill even when the request looks small. Also use it to lint an existing handover file. Not for the running log of a long session, a goal contract, or the final report of a goal.
---

# Write the session handover

The next session starts cold and trusts what you write. A false "done" costs it a re-check of that row, a parked
item with no issue is lost, and a first step with no command costs a search. Rule B3 in
`.claude/rules/kit/run-discipline.md` sets the shape: one session per goal, a DONE / PENDING / BLOCKED / PARKED /
NEXT handover, and an item with a parked remainder stays PARTIAL and names its issue.

Output: write the note to the file the request names. Only when it names none, use
`docs/process/session-handover-<date>-<topic>.md`. One file: no second copy, no pointer.

## Gather
1. Read rule B3, the contract or brief of the goal, and the newest `docs/process/session-handover-*.md`. The old
   note is a base to check, not a source of facts: every figure you carry over is re-measured in step 2.
2. Gather the state with commands run this turn, in one call: the branch and its last commit (`git log --oneline
   -5`), the work tree (`git status --short`), the commits over main, open pull requests, and the rows of the
   ledger or status list. Write each command and its result line beside the claim it supports. Base =
   `git rev-parse <first listed commit>^` (the first commit over main:
   `git log --format=%h <main>..HEAD | tail -1`). Branch not in this checkout: head = last
   id of the list you were given, count = its lines; say so. Cite an id only if it is in that list or
   `git cat-file -e <id>` passed this turn; never the HEAD of a checkout that is not the branch.
   An id the lint cannot resolve, taken from a list you were given, is allowed when its line says "(from <list file>)".
   Copy, verbatim, the address of every review page (URL or artifact link) and every byte or size figure the
   session measured, with the command that printed it; do not retype or round them.
2a. Review coverage: for each review note, write the commit range it covers. Run `git log --oneline
   <last-reviewed>..HEAD` and name every commit after the last reviewed one, each by id, as "not independently
   reviewed"; then say the review notes cover only the earlier ranges. A range does not name its middle commits.
   If no review note exists, write "no review note; no commit independently reviewed" and skip this command.
2b. Fact inventory, before you write or trim anything: list every fact the record holds that a next session needs:
   each open item, each decision, each id, each count, each address, each check result, each statement the owner or
   a reviewer made. The record is the brief, the ledgers, the review notes and the command output of this turn. Keep
   the list; the note is checked against it in step 13a.

## Write
3. For every row you would call done, ask whether any commit touched its code after its check ran. If so, the row
   goes to PENDING with the commit it must be run on, not to DONE.
4. Copy this header, then the five parts of rule B3 as headings, each present even when empty ("Nothing."):
   ```
   Goal: <one line>          Standing-direction step: <name it>          Branch: <name>
   Head: <40 characters, git rev-parse HEAD>
   Commits over base: <N> (<command>, or "counted from the list")
   Base: <id> (<command>), or "not readable here; read it with <command>"
   ```
   The next session checks the branch out by these, so count with a command, not by eye. A count this session
   changed is given before and after, and says whether this session's own row is in it. Commit ids in the body are
   8 or more characters, never cut shorter.
5. DONE: only what step 2 shows; each item carries the commit id or the test result line that proves it. A result that is red, partly
   run or not diagnosed is reported as that, with its name (the failing test, the count), never as green.
6. PENDING: each item ends with `#N` or "no issue yet; <who> files it"; it says what is left, who does it (with what: the existing script or skill by path, or "no tool
   exists"), who approves the result, and what triggers it (a date, an answer, a named check passing). If the
   record names no check, write: the record does not say which check. Each pull request the note names gets one
   line: `PR #N: open | merged | closed (how seen); waits for: <check name | the record does not say which check>`.
7. BLOCKED: each item names who must act, the question file or `spec/open-questions.md` row that holds the question,
   and a clause `stays open: <what cannot proceed until the answer>`; also `#N` or "no issue yet; <who> files it". List every open question, not only the newest.
8. PARKED: every item names, on its own line, an issue number. If none exists yet, file it now (rule B1); write "no issue yet; <who> files it"
   when no issue exists, naming who files it and with what title or text. A row with a parked
   remainder is PARTIAL and names that issue (B3).
9. NEXT: item 1 is the command; nothing above it. It runs from the repository root as written: no placeholder, no
   folder you did not see this turn, no absolute path of this session. If you do not know the work folder, item 1 is
   the command that finds it (`git worktree list`). Check each path in it with `ls`. The standing-direction step
   goes in the header; an owner decision goes under BLOCKED. Put the time or market condition beside the command.
   When the work is a skill or slash command with no command line, name the skill by its file path and say what it
   takes as input.
10. Name things by address: file path, branch, full commit id, issue or pull request number, URL. "The earlier
    file" or "that branch" is not an address.
11. Say what you did not measure or diagnose. If the session edited files that count toward a size cap or budget
    (rules, the project's instruction file), run the project's own check for that cap (find it with `grep` in
    `tools/` and the CI script) and write the figure after the edits, and before when you can. If the check prints
    more than one figure, give each; lead with the one over the cap.
12. List timers, background jobs and open lanes that are still armed, and disable the finished ones.

## Sweep
13. Remainder sweep, after the draft: list every row not fully done (PARTIAL, waits on the owner, waits for a date,
    not started). Each carries `#N`, or "no issue yet; <who> files it; title ...", in its own line, wherever it
    sits (DONE, PENDING, BLOCKED or PARKED). A heading note ("no issue yet" above a list) covers no item.
14. Read the first 10 lines of each file this session edited. A copy named there (review page, published view,
    generated digest) that you did not update goes under PENDING with its full address and how it is read, copied
    from that file.

13a. Fact check: walk the step 2b list and find each fact in the note. A fact the note lacks is added, in the part
    where it belongs, as one line with its address. The five parts and the header order facts; they never drop
    them. A longer note that holds every fact is correct; a shorter one that lost a fact is not. Do not merge,
    summarise or cut items to make the note fit a size you expected.

## Lint
15. Run `python scripts/lint_handover.py --repo <repository the note is about> <handover file>` from this skill's
    folder (read-only; it checks the shape and that every commit id exists, not whether the content is true) and fix every FAIL line, each prints wording that passes, until it exits 0.
    Quote its last line.
16. If the session goes on after the note is written, edit the same file again before the last commit and re-run
    step 15. End your report with the lint's last line and the commands you ran for step 2.

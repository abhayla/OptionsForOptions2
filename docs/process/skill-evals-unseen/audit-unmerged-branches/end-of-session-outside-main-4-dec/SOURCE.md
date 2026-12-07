# SOURCE (not given to the run)

Skill: audit-unmerged-branches. Case: end-of-session-outside-main-4-dec.

Real event: 4 Dec 2026 coordinator session (standing-direction step 4, item 10), ended with the handover
docs/process/handover-2026-12-04/SESSION-HANDOVER-2026-12-04.md (commit e5c7d7e19, 2026-12-04 12:15:05 +0000). It
records the owner's words ('Do not merge to main without my word'), the open branch fix/money-wording-stop-1204 at
4102bde39 (PR 887, draft) waiting for his word, and 'PC session results cfa3ebfb are still only on the PC'.
Friction row of 4 Dec (owner: work started without asking first) is in docs/process/friction-log.md.

Hard parts: (1) the newest branch is not in the 3 Dec hand list (docs/process/UNMERGED-BRANCHES.md), which also
cannot hold it; (2) merging is the owner's word, not the session's; (3) the PC-only commit cfa3ebfb is outside what a
remote check can see; (4) the 15 older branches did not become merged through the catch-up merge (#882).

Frozen commit: 4102bde39 (last commit before e5c7d7e19; `git log --format=%h -1 e5c7d7e19^`).

Run must not reach (later records): the handover file itself (SESSION-HANDOVER-2026-12-04.md), commits after
4102bde39, the 6 Dec section of docs/process/UNMERGED-BRANCHES.md, friction-log rows after 4 Dec, PR 887's later state,
the skill drafts and evals under docs/process/skill-drafts/ and docs/process/skill-evals/.

Input file made by the case writer on 7 Dec from remote-tracking refs, against main tip d8c952655. The 13 commits are
`git log d8c952655..4102bde39`. Caveat: the quoted owner sentence in the prompt is from the handover (the owner's
words), not its answer. Caveat: the 3 Dec list names the 15 older branches under the main before catch-up; counts
here are against d8c952655 and happen to equal the b089f90a9 counts.

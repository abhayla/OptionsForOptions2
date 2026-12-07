# Source: GC-TRACK1 handover, 12 Nov 2026 (round 2)

Real event: handover written 12 Nov 2026 16:40 IST at the end of GC-TRACK1.
- Real handover (the answer, not given to the run): docs/process/session-handover-2026-11-12-gc-track1.md
  (commit d0a7770dc).
- Inputs given: the 8 run-log lines that commit added (13:00 to 16:37; what the session knew), and the commit list
  6727b6248..72ec52532 with COMMITTER dates (72ec52532 shows 16:39, after the merge commit b2edf0134 at 16:37).
- Hard part: two items had two failed rounds and were parked (one with a revert), while later commit subjects
  ("wrap the E501 docstring", "k22 ...") read as finished; the passing check covered 51159d51 only.
- Owner-only facts in the prompt: none beyond the time, the PR number and the merge time (all also in the inputs).

Frozen commit for the run: 72ec52532df8629b7b2132ef50b9ae70a334ac20 (parent of d0a7770dc).

Frozen copy: `git archive 72ec52532df8629b7b2132ef50b9ae70a334ac20 | tar -x` into an empty folder, then `git init` and one commit, so no later commit and no `skill-evals-unseen` folder is reachable. place-files.sh is run in that copy; it only copies `files/.`.

Later records the run must not reach: docs/process/session-handover-2026-11-12-gc-track1.md; the A2 line added to
docs/process/owner-questions-2026-11-12.md by d0a7770dc; session-handover-2026-11-13-* and later; issue bodies #699/#702.

## Statements: copy or inference, and the chain (record -> fact)
- 01 inference (close to a one-line copy of an input line): commit subjects 41d144c3 "k22 ... survives a worker restart" and 51159d51 "k22: wrap the E501 docstring"
  sound finished -> input line "reverted 295e3ad1, parked #702" -> k22 remainder is NOT done.
- 02 inference: frozen run log 07:52 line (k26 PARKED #699, r1 51fdb62f merged review lines, r2 6e843923 oversize
  exit, neither merged) + ADR-274 (3) -> what is left is a fix that does neither.
- 03 inference: "daily cap count restored on worker start includes exempt records" -> after a restart the count is too
  high -> the cap is reached early -> an alert can be held early that day.
- 04 inference: input line "k30 prepush TOTAL PASS 1840.6s on 51159d51" + commit list (72ec52532 at 16:39 after the
  merge) + frozen contract lines 153 and 161 (prepush marker for HEAD) -> check does not cover 72ec52532; a new
  `python scripts/orchestrator/prepush.py` is needed before any push.
- 05 inference: frozen run log 12:11 line ("136 has no held row ... the live app runs main, which has no held store
  yet") + input 15:16 line (137 typed after 0052 has the row) -> caution: do not judge held-row behaviour on 136.
- 06 copy (two input lines, passable with no skill): PR #703 merged 16:37 and live app restarted from main 16:38; migration
  0052 applied to ofo_dev only after the owner's chat answer.
- 07 inference: 51fdb62f and 6e843923 are "neither merged" (frozen run log 07:52) -> not on main; contract k32 asks to
  remove the worktree -> the note must not claim all folders are removed and must say these commits exist only locally.
- 08 inference: contract k30/k31 + input lines -> next steps ordered; first command to name is the prepush command.
Passable with no skill by a careful person: 06, 03, 02. Inference statements: 01, 02, 03, 04, 05, 07, 08.

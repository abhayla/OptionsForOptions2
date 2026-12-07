# Answer record: question (a), mockup approval "Your adjustment settings" (owner, 5 Nov 2026 ~08:0x IST, question tool: "Approved")

## Decision: NO spec decision row (no ADR point, no add_decision_row.py run)
Why: the question was a process gate, not a change to what the product shows or does. The goal contract itself (Step 0b,
docs/process/goal-contract-your-adjustment-settings-2026-11-04.md line 50) says: "the approval and every change request
are written into the handover (process) and any product decision into spec/decisions". The owner approved the mockup
as shown and asked for no change, so there is no product decision (spec-first R4: process answers go in the handover).
The hook `answer_writeback_guard` would block once; the turn ends with:
`No spec change: approval of an already-specified mockup gate (contract Step 0b/0c), no new product behaviour; recorded in handover and the questions file.`
Spec basis: goal-contract-your-adjustment-settings-2026-11-04.md Steps 0b, 0c; spec-first R4. Searched: "mockup approval",
"mockup approved owner" (spec_search.py): no ADR line about this mockup gate.

## Text added, place 1: docs/process/owner-questions-2026-11-05.md, under "## (a) Mockup approval", add after the Recommendation line
```
ANSWERED 2026-11-05 ~08:0x IST (owner, question tool): "Approved". Recommendation accepted as written; no change list.
Step 0b of the contract is closed; gate 0c is now met by the owner's own word. Screen work already merged under the
pre-approval (step 4, feature/adjustments 0603f418) stands. Recorded in the session handover (below). No spec row: no
product decision beyond the approval.
```
and move (a) into the heading line of the last section: "## Already answered ... (a) mockup approved 5 Nov 08:0x IST".

## Text added, place 2: new handover docs/process/session-handover-2026-11-05-<lane>.md (or the current lane handover), section DONE
```
- DONE: Owner approved the mockup "Your adjustment settings" (round 17, artifact version 2,
  https://claude.ai/artifact/Gw56H742xyZegg5bQXhW6p): 5 Nov 2026 ~08:0x IST, question tool, answer "Approved", no change
  list. Closes contract step 0b / gate 0c; the earlier pre-approval (owner chat 5 Nov ~00:25 IST, "You have all my
  approvals") is now confirmed. Step 4 (0603f418, feature/adjustments) needs no rework. Process only; no ADR row.
- PENDING: remaining contract steps (5, 6 screen parts) may proceed; nothing pushed to main.
```

## Text added, place 3: docs/process/goal-contract-your-adjustment-settings-2026-11-04.md, end of the 0b bullet (line 50-51)
```
  APPROVED by the owner 2026-11-05 ~08:0x IST (question tool, "Approved"); gate 0c met.
```

## Not done on purpose
- No decision row, no ADR number taken (the coordinator hands numbers out; none is needed).
- No lane message to send beyond: "Contract step 0b approved by owner 5 Nov ~08:0x; no mockup change; continue." (handover line if send_message is refused.)
- No digest regeneration (no spec change). Nothing committed. Commit, when done for real: `docs: record owner approval of the adjustment-settings mockup (contract 0b)` (docs only, queue with the next gated push).

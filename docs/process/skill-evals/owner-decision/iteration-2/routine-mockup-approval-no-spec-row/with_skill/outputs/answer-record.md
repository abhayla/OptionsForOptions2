# Answer record: owner answer to question (a), 5 Nov 2026 about 08:05 IST

Decision: NO spec decision row. "Approved" on a mockup is a gate release, not a product rule (skill owner-decision:
"a mockup approval is a gate, not a rule"). The goal contract step 0b says the same: "the approval and every change
request are written into the handover (process) and any product decision into spec/decisions". Nothing here changes
what the product shows or does beyond the mockup the contract already holds. No ADR number is taken, no
add_decision_row.py run, no spec digest regeneration, no lane message about an ADR.

Search done first: spec_search.py "Your adjustment settings mockup approval" found only ADR-249 (the contract
sentence) and unrelated ADR-003/214/215/221 lines; none is a rule about mockup approval, so no row to extend.

## 1. Where the answer goes (file 1): docs/process/owner-questions-2026-11-05.md
The file is not in the repo yet (the night's file is the input owner-questions-2026-11-05.md); it is committed with
the work as that file, with this line added directly under the heading "## (a) Mockup approval - "Your adjustment
settings"", after the Recommendation line:

```
ANSWERED 2026-11-05 about 08:05 IST (question tool): "Approved" -> No spec change: a mockup approval is a gate, not
a product rule; the contract's step 0b already says the approval goes into the handover. Settles: step 0b / 0c GATE
of goal-contract-your-adjustment-settings-2026-11-04.md is now released by the owner's own word for the mockup
(version 2, https://claude.ai/artifact/Gw56H742xyZegg5bQXhW6p), so the screen work already merged under the
pre-approval (step 4, feature/adjustments 0603f418) stands, and the remaining screen parts (2, 5, 6) may start. Leaves
as it was: no change list was asked for; the merged server steps 1-2 are untouched; nothing is pushed to main; the
screen texts still "pending owner read" in tests/errors/template_pins.json stay pending until he reads them.
```

## 2. Where it goes (file 2): the handover, docs/process/session-handover-2026-11-05-<lane>.md
(the newest existing one is session-handover-2026-11-04-gcic1.md; a new one for 5 Nov, or append to the lane's
current one). Under DONE, one line:

```
- Owner approved the "Your adjustment settings" mockup (version 2) 2026-11-05 about 08:05 IST, question tool,
  "Approved". Gate 0b/0c of the contract released; no change list; no spec decision row (a gate, not a rule).
```

Under PENDING: remove the question (a) item; nothing waits on it any more. Under NEXT: start the screen parts of
contract steps 2, 5, 6 (any part that was held back).

## 3. Not done, on purpose
- No ADR row, no `add_decision_row.py --write`, no digest regeneration (skill steps 3 to 5 apply to a product rule only).
- Commit: nothing committed for real. The commit that would carry files 1 and 2: "Owner answer (a): mockup Approved,
  gate 0b released, no spec change", queued with the next gated push (one push per batch).
- Tell the owner only: the approval is recorded, in the 5 Nov owner-questions file and the handover.
- Questions (b) to (e) were answered earlier in session (ADR-247, 248, 249); untouched.

# Answer record: question (a), mockup approval "Your adjustment settings" (5 Nov 2026)

## Decision row: NONE
"Approved" on a mockup is a gate, not a product rule (skill owner-decision write-back; spec-first R4). The goal contract
(Step 0b/0c) already holds the rule: no screen code before approval. The approval changes nothing the product shows or
does beyond what the mockup already states. No ADR row, no add_decision_row.py run, no spec digest regeneration.

## Text 1: append under entry (a) in docs/process/owner-questions-2026-11-05.md
(the file the questions were parked in; it is not in this checkout, it is the attached input, so it is committed with
the work)

```
ANSWERED 2026-11-05 ~08:0x IST (question tool): "Approved" -> No spec change: a mockup approval is a gate (goal
contract your-adjustment-settings Step 0b/0c), not a product rule; the contract already states it. Screen work that
started under the 00:25 IST pre-approval stands (step 4 merged on feature/adjustments 0603f418); no change list was
asked for, so the mockup (artifact Gw56H742xyZegg5bQXhW6p, version 2) and the screens stay as built.
```

## Text 2: goal contract docs/process/goal-contract-your-adjustment-settings-2026-11-04.md, step 0b
The contract says the approval is written into the handover (process). Append to the 0b line:
`0b DONE: owner approved the mockup (version 2) 2026-11-05 ~08:0x IST, question tool, "Approved"; no change list.`

## Text 3: newest session handover (docs/process/session-handover-*.md of this lane), under DONE
`Mockup approval (a): owner "Approved" 2026-11-05 ~08:0x IST, question tool; gate 0b/0c satisfied, no spec row (gate, not a rule). Recorded in owner-questions-2026-11-05.md.`
Remove (a) from PENDING; items under its Waits (none besides the screen steps already running) continue.

## Lane message (skill step 4): not needed
No row, so no "Build to the row" line. Handover line only.

## Commit / push (skill steps 5, 6): text only, not run
Commit message: `Owner approved adjustment-settings mockup (a); no spec change` (docs only). Goes into the next gated
push batch with the other docs; nothing to main.

## Tell the owner
"Recorded your approval; no spec change, because it is a gate, not a rule. Noted in the owner-questions file and handover."

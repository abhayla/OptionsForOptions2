# Answer file: owner-question-entry.md (Lane X2, Sat 28 Nov 2026 19:40 IST)

Where it goes: append to `docs/process/owner-questions-2026-11-28.md` (new file; same shape as
`docs/process/owner-questions-2026-11-24.md`). Not written, committed or asked for real. The owner is away, so no
question tool and no decision row (no ADR-330 number is picked by a lane; the coordinator hands numbers out).

--- TEXT FOR THE FILE STARTS ---

# Owner questions, 28 Nov 2026 (weekend test plan, owner away)

Written by Lane X2. Each question names the two texts, the real case and a recommendation. Nothing here was decided
by the run.

## Q1 (W-10, T2-13): after a paper order from "Compare approaches", does the opportunity row close as "Completed at <time>" or stay "Acted on - Paper - not sent to Zerodha"?

Business call: the screen and the plan say one word, the spec says another. The PC round tonight writes down
the word it sees; neither word is a fail until the owner picks.

- **Decision (53) of the weekend plan (ADR-330 as carried in `docs/process/test-plan-weekend-2026-11-28.md`):** "An
  opportunity is 'Acted on' only when a paper order from it is accepted; Cancel leaves it open". Expected after
  Confirm: "Acted on - Paper - not sent to Zerodha".
- **REQ-112 AC-2:** the outcomes are "Acted on" (the user built the Before/After and prepared a basket from it),
  "Completed" (Zerodha confirmed every order of that plan executed in full), "Partly completed", "Dismissed",
  "Lapsed".
- **REQ-112 AC-3:** "Completed" and "Partly completed" are set only from Zerodha's confirmed fills (REQ-057 AC-2),
  never from the user pressing Execute; a basket not placed on Kite leaves the suggestion at "Acted on" with "Not
  sent to Zerodha" (ADR-135). A paper order is never at Zerodha, so by the spec it can never be "Completed".
- **Real case (Round 3b, Lane TG2, cloud, branch `test/r3-plan-walk-2-1128`):** with the worker running, the
  opportunity row closed as "Completed at <time>", not "Acted on". On 27 Nov the same check (T2-13) FAILED the other
  way: the row stayed "Acted on" after Cancel with no order placed.
- **Why the user does this:** he opens the row after the close to see whether the adjustment really happened | he
  wants to tell a practice order from a real one. "Acted on - Paper - not sent to Zerodha" serves both (it says
  practice and not at Zerodha). "Completed at <time>" with no "Paper" serves the first reason only, and reads like
  a real Zerodha fill, which cuts against ADR-016 (submitted is not executed; Zerodha is the authority).
- **Options:**
  - A (recommended): keep the spec. The row stays "Acted on - Paper - not sent to Zerodha". "Completed" is only
    for Zerodha-confirmed fills. The worker closing the row as "Completed at <time>" for a paper order is then a
    code fault to fix, not a word to change.
  - B: a paper fill closes the row as "Completed - Paper" (SPEC CHANGE: amends REQ-112 AC-2 and AC-3, which say
    "Completed" only from Zerodha fills). Needs the exact on-screen sentence from the owner.
  - C: "Completed at <time>" with no "Paper" (what TG2 saw). Not recommended: it hides that nothing went to Zerodha.
- **Meanwhile (owner away, spec-conformant):** the PC round writes the word it sees for W-10; expected is A. No
  code or wording change is made tonight. If the owner picks A, a fix item is opened for the worker; if B, the
  coordinator gives the next ADR-330 point number and the row is written then.

Spec basis: REQ-112 AC-2 and AC-3; ADR-135 (points 1 and 3); ADR-016; ADR-002 (every order belongs to a strategy,
paper orders included). Decision (53) of the weekend plan is not in `spec/decisions/ADR-330.md` of this checkout
(searched "Acted on", "Paper - not sent"), so it rests on the plan's text only. Option B is a SPEC CHANGE: it
departs from REQ-112 AC-3 "'Completed' and 'Partly completed' are set only from Zerodha's confirmed fills".

--- TEXT FOR THE FILE ENDS ---

Also (handover, not owner file): one line under PENDING: "W-10 word conflict, Q1 in owner-questions-2026-11-28.md;
PC writes the word it sees".

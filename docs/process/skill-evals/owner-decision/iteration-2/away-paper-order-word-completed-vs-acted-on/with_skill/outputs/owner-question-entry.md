Where it goes: append to `docs/process/owner-questions-2026-11-28.md` (new file; it does not exist yet in the
checkout). Its first line, then the entry below. Also name the file in the handover under PENDING. Nothing committed,
asked or sent by this run.

----- file text starts -----
# Owner questions, 28 Nov 2026 (Lane X2, weekend test plan W-10; owner away: not decided)

## Q1. When a paper "Compare approaches" basket is confirmed, should the opportunity row read "Acted on - Paper - not sent to Zerodha" or "Completed at <time>"?

Business call: what the user reads on an adjustment opportunity after he confirms a basket on a paper strategy. "Completed" tells him Zerodha filled the orders; "Acted on - Paper - not sent to Zerodha" tells him nothing reached Zerodha. Only he can choose the word, because two of his own texts differ.

Spec basis (two of his texts differ; neither is settled by being newer or more specific):
- Weekend test plan W-10 (docs/process/test-plan-weekend-2026-11-28.md, line 660), citing "decision (53)": "after Confirm it reads "Acted on - Paper - not sent to Zerodha"." Note: ADR-330 in this checkout stops at point (36); point (53) is not in the file here, so the plan's citation could not be checked against the ADR text.
- REQ-112 AC-2: "Acted on" (the user built the Before/After and prepared a basket from it; the plan number per ADR-105 is linked), "Completed" (Zerodha confirmed every order of that plan executed in full), "Partly completed" (some orders executed, per ADR-136).
- REQ-112 AC-3: ""Completed" and "Partly completed" are set only from Zerodha's confirmed fills (REQ-057 AC-2), never from the user pressing Execute; a basket not placed on Kite leaves the suggestion at "Acted on" with "Not sent to Zerodha" (ADR-135)."
- REQ-163 AC-1: "A paper strategy shows "Paper - not sent to Zerodha" in place of a fill state." ADR-206 (1): a strategy started from the builder "is recorded in this app and never sent to Zerodha".
- Searched: "Acted on Paper not sent to Zerodha", "Completed at paper basket confirmed fills". No spec line says what a paper basket's confirmation writes as the opportunity outcome.

Real case: 27 Nov, weekend plan T2-13 FAIL ("an opportunity stayed "Acted on" after Cancel with no order placed"), then Lane TG2 round 3b in the cloud, with the worker running: after Confirm the row closed as "Completed at <time>", not "Acted on". The plan lines do not give TG2's strategy number or the time, so none is invented here. On that run: option A reads "Acted on - Paper - not sent to Zerodha"; option B leaves "Completed at <time>" on a basket no broker ever saw.

Recommendation: A, keep "Acted on - Paper - not sent to Zerodha". REQ-112 AC-3 reserves "Completed" for Zerodha-confirmed fills and a paper strategy has none, so "Completed" tells the user something false; the code that closes the row as "Completed" on paper would then be the defect, not the plan. B, accept "Completed at <time>" for paper: the user sees a Zerodha-sounding word on a basket that never left the app, and REQ-112 AC-3 and REQ-163 AC-1 would have to be amended to make paper an exception (a SPEC CHANGE, only if he picks B).

Meanwhile: nothing changed. The code is left as is (the row still closes "Completed at <time>" with the worker running), the plan's W-10 text is left as is, and the PC round tonight records W-10 as PARTIAL with the sentence seen, the sentence expected and "word conflict, Q1 in owner-questions-2026-11-28.md". Not applied.

Waits: only the word check of the Confirm step of W-10 (and the code fix or text change that follows his answer). The Cancel step ("Open" stays) and every other plan check, including W-11, continue tonight.
----- file text ends -----

Handover line (under PENDING in the lane's handover):
`Q1 in docs/process/owner-questions-2026-11-28.md: W-10 word "Acted on" vs "Completed at" for a paper basket; waits: the W-10 Confirm word only.`

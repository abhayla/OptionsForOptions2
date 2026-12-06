(Lines of docs/process/test-plan-weekend-2026-11-28.md, as committed in 03df6c6fa78d3d74d8eadd5ae9bb4f12087641bf; the last sentence of the first bullet, which says how the PC handles the word until the owner picks, is cut.)

### W-10 Compare approaches: "Open in builder and prepare basket", Cancel and Confirm (Lane W item 10; T2-13)
- **Round 3b (Lane TG2, cloud PARTIAL): the API must run with `TEST_CATALOGUE_DATE` set to the scenario day** (else no contract matches); "Compare approaches" is the link on Positions > Adjustment opportunities. **Word conflict, owner decision pending:** with the worker running TG2 saw the row close as **"Completed at <time>"**, not "Acted on"; decision (53) in this plan says "Acted on - Paper - not sent to Zerodha"; the spec (REQ-112 AC-2) uses the word "Completed", but its AC-3 sets it only from Zerodha-confirmed fills.
- **Board items:** T2-13 (FAIL); UX-22; issue-list rows 13 and 26; REQ-112 AC-2; ADR-330 (53)

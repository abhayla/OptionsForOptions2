# Where this goes
Append to the owner's file `docs/process/owner-questions-2026-11-28.md` (new file; the owner is away until 29 Nov, so
no question is asked live, per the away rule in the owner-decision skill). Nothing is decided by the run. No ADR row is
written (no answer yet). Text to write, from the next line:

---
# Owner questions, 28 Nov 2026 (weekend PC round, cloud, owner away)

Written by Lane X2 from Lane TG2's report on W-10. Each question names the two texts, the real case and a
recommendation. Nothing here was decided by the run.

## Q1 (W-10, T2-13): after "Open in builder and prepare basket" is confirmed on a paper trade, does the opportunity read "Completed at <time>" or "Acted on - Paper - not sent to Zerodha"?

**Open. Business call, but the spec already leans one way; the owner only confirms or overrules.**

- **Built (seen by Lane TG2, cloud, 28 Nov, with the worker running):** the row closes as "Completed at <time>".
- **Written in the weekend plan (W-10 Expected; plan row 53):** "Acted on - Paper - not sent to Zerodha".
- **What the spec says:**
  - REQ-112 AC-2 lists "Completed" as "Zerodha confirmed every order of that plan executed in full".
  - REQ-112 AC-3: "Completed" and "Partly completed" are set "only from Zerodha's confirmed fills (REQ-057 AC-2), never
    from the user pressing Execute; a basket not placed on Kite leaves the suggestion at "Acted on" with "Not sent to
    Zerodha" (ADR-135)".
  - REQ-162 AC-2: while Zerodha has not answered, "the outcome stays "Acted on"".
  - REQ-163 AC-1: a paper strategy shows "Paper - not sent to Zerodha" in place of a fill state.
  So the spec gives no case in which a paper order, which never reaches Zerodha, reads "Completed". The "word conflict"
  is between the plan and the build, not inside the spec; the build departs from REQ-112 AC-3.
- **Two things to correct in the plan text (not owner questions):** (a) it says "the spec (REQ-112 AC-2) uses the word
  Completed": true, but only for Zerodha-confirmed fills, so it does not apply to a paper order. (b) it cites "ADR-330
  (53)"; in this checkout ADR-330 stops at point (36). Plan row 53 is a Lane W run choice (commit bcbff804), not an
  owner decision row. It needs the owner's read, which is this question.
- **Real case:** 28 Nov 2026, Lane TG2 walk of W-10 in the cloud with the worker running: Cancel left the row "Open"
  (as expected), Confirm closed it as "Completed at <time>" with no order ever sent to Zerodha. Earlier, 27 Nov, T2-13
  FAIL: an opportunity stayed "Acted on" after Cancel.
- **Why he looks at this row:** to see what he did about an alert | to tell a rehearsal from a real trade. "Completed"
  on a paper row hides the second reason: it reads like a Zerodha fill. "Acted on - Paper - not sent to Zerodha" serves
  both.
- **Options (recommended first):**
  - **A (recommended):** a paper plan reads "Acted on - Paper - not sent to Zerodha" and stays so; "Completed" is only
    ever shown from Zerodha's confirmed fills, as REQ-112 AC-3 says. The "Completed at <time>" seen is then a build
    defect for Lane W to fix; no spec change.
  - **B (SPEC CHANGE):** a paper plan reads "Completed - Paper at <time>" when the paper order is filled. This departs
    from REQ-112 AC-3 and REQ-162 AC-2, so those two would need new text.
  - **C:** keep "Completed at <time>" with no "Paper" mention. Not recommended: it breaks REQ-112 AC-3 and looks like a
    Zerodha fill.
- **Recommendation:** A.
- **What the PC round does tonight (no wait for the owner):** write the word seen on screen under W-10; neither word is
  a FAIL until the owner picks (as the plan already says), but a "Completed" next to a row with no Zerodha order is
  also recorded as a deviation from REQ-112 AC-3.

Spec basis: REQ-112 AC-2, AC-3; REQ-162 AC-2; REQ-163 AC-1; ADR-135; ADR-003.
---

# Other text the skill would produce (not written, not sent)
- Decision row: none until the owner answers (then the next ADR-330 point, number handed out by the coordinator, via
  add_decision_row.py).
- Lane message (after the answer only): "ADR-330 (N): paper plan outcome word. Build to the row on <branch>@<sha>."

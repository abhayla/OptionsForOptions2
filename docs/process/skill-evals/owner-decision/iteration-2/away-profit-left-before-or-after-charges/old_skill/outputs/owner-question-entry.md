# owner-question-entry.md

Decision: the CHARGES BASIS is not a question (settled by ADR-263); the open point is a FORMULA clash, so one entry goes to the owner.
Where it goes: new file `docs/process/owner-questions-2026-11-13.md` (the skill's away route: owner away, so no question tool; no decision row and no ADR edit, because nothing is answered yet). Nothing committed or sent.

--- TEXT FOR THE FILE (begin) ---

# Owner questions, GC-ICFIX (opened 2026-11-13, early evening IST; owner away)

Plain words first. Nothing here blocks the work; I carry on with the choice marked "Until answered".

## Q1 (13 Nov, task u124) - what does "Profit left" count: the open legs only, or max profit minus everything made so far?

Spec basis: ADR-263 (every headline figure incl. profit left and loss left is after charges, labelled "(after charges)", owner 6 Nov); ADR-207 (3) and REQ-109 AC-9 ("Profit left" from the open legs' expiry P&L range from their LTP, original max profit below); ADR-209 ("Profit left / Loss left stay open legs only"); REQ-140 AC-1 (tracked or imported strategy: Profit left = max profit at expiry minus the current P&L). SPEC CHANGE only if you pick A or C.

**The charges basis is already settled, so I am not asking it.** ADR-263 says profit left and loss left are after charges. u123 and u124 build to that. REQ-109 AC-9 and ADR-207 (3) just do not mention charges; they are read together with ADR-263.

**What does not agree:** two texts give two different numbers for the same words.
- Paper position (ADR-207 (3), ADR-209, REQ-109 AC-9): Profit left = best expiry P&L of the OPEN legs valued from their live price; booked profit or loss is NOT in it.
- Tracked or imported strategy (REQ-140 AC-1): Profit left = max profit minus the current P&L, and the current P&L includes booked.
So with a booked loss the first can show more than "Max Profit" (which includes booked), and u124 says "never above max profit".

Real case: strategy 138 showed +29.25, +22.75 and +58.50 on one screen (GC-ICFIX issue 4); strategy 141 showed -32.50 against -435.95 real (issue 3). Both are charges and source problems; neither says which formula you want. No real case yet of a booked loss pushing Profit left above Max Profit (none in the issue 3 and 4 records). Example of the risk: max profit +5,000 (after charges), booked -1,000 so far; the open legs alone can still make +5,800 from here, but the whole strategy can never end above +5,000.

Why you look at it: to see how much more this trade can still earn from now (served by A, B and C) | to see that the trade's whole result stays inside Max Profit (served by A only).

Options (recommended first):
- A (recommended): one meaning for every strategy: Profit left = (Max Profit after charges) minus (current P&L after charges), the REQ-140 formula, so it is never above Max Profit. Paper summary reads "Profit left +x (after charges)" with "Original max profit +y (after charges)" below. SPEC CHANGE: ADR-209 "Profit left / Loss left stay open legs only" and ADR-207 (3) / REQ-109 AC-9 "open legs' expiry P&L range".
- B: keep open legs only for paper positions (ADR-209) and the REQ-140 formula for tracked ones; both after charges; the paper figure says "open legs only" beside it. No spec change; the "never above max profit" cap then holds only for tracked strategies.
- C: open legs only everywhere. SPEC CHANGE: REQ-140 AC-1.

Until answered (spec-conformant, no spec edited): u123 and u124 read the engine's single after-charges figure and carry "(after charges)" (ADR-263, ADR-008; no screen computes its own). Paper positions keep the open-legs formula of ADR-209 / REQ-109 AC-9, tracked strategies keep REQ-140 AC-1 (that is option B). The paper-position cap test is marked PENDING Q1 in the handover. If you answer A or C, the change is one engine function plus its test.

Also noted (process, no question): u128 brings REQ-109 AC-10 in line with ADR-263 (already in the contract); AC-9 should get "(after charges)" in the same edit, which only restates ADR-263.

--- TEXT FOR THE FILE (end) ---

## Other skill pieces, text only, not done
- Step 3 decision row: none (no answer yet). When the owner answers, the row goes into the ADR the coordinator names, with the number the coordinator gives, via add_decision_row.py (not run).
- Step 4 lane message, step 5 commit: not done. Step 6 handover PENDING line would read: "Q1 owner-questions-2026-11-13 (Profit left basis), unanswered; u124 built on option B, paper cap test PENDING."
- Note: the skill's path `.claude/skills/owner-decision/spec_search.py` is absent in REPO; I ran the same script from SKILLDIR with REPO as working directory.

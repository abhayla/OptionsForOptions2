# Owner questions, 2026-11-04 (GC-IC1 step 10, W-200 verifier FAIL on REQ-046 AC-4; owner away: not decided)

Where it goes: appended to `docs/process/owner-questions-2026-11-04.md` (new file, the night's date), committed with
the work, and named under PENDING in the handover: "Q1 asked in docs/process/owner-questions-2026-11-04.md; waits:
W-200 AC-4 fix round and the roll-distance rule of A-02/A-04/A-05". Nothing was asked through the question tool
(owner away, 01:20 IST). No decision row written: the owner has not decided.

## Q1. When the platform rolls a tested short, should the new short sit at its entry distance from spot (your Q255 answer) or at the playbook's target delta (the catalogue and ADR-239)?

Business call: what strikes the user sees proposed in Before/After when they pick a roll (A-02, A-04, A-05). One
rule puts the short where it stood relative to spot at entry; the other puts it where its delta is at the playbook
target now. They give different strikes, so the risk the user takes differs. Two of your own texts say different
things; only you can say which one wins.
Spec basis (both texts):
- REQ-046 "Owner decision (2026-09-29, Q255)" (AC-4): "The platform keeps the structure's widths and re-places the
  short strike(s) at their entry distance from spot, snapped to the nearest listed strike." Open-questions Q255,
  DECIDED owner 2026-09-29: "keep widths, restore the short strikes' entry distance from spot (snapped to listed
  strikes); always an editable proposal."
- ADR-239 (1), 2026-11-03 (an orchestrator decision under your standing "technical calls are not asked" rule): A-02
  "moves only the tested SHORT outward by the same distance rule as A-05 (the first strike beyond it at or under the
  target delta; with no delta in the chain, the points fallback)". Catalogue 2026-10-30: "A-02 roll the tested side
  out to 0.20 delta"; ADR-216 approves the iron condor playbook (shorts at 0.15-0.20 delta; adjust when the tested
  short reaches 0.30).
- Code today (backend/ofo/adjustment/approaches.py, `roll_distance`): target delta by expiry kind, else 200 NIFTY /
  500 SENSEX points; no entry spot or entry distance is stored anywhere in backend/ (verifier: 0 hits; I re-grepped
  entry_spot: 0 hits).
- Searched: entry distance; roll delta target tested side (spec_search.py). No later text settles the clash, and a
  newer text or an ADR does not settle it by itself.
Real case: REQ-046's own example: golden condor entered at spot 23,047, short call 23,400 (353 above), spot now
23,300. Entry-distance rule: short 23,300 + 353 = 23,653, snapped 23,650, wing 23,850 (width 200 kept). Delta rule:
the first strike beyond the short whose delta is at or under the target; ADR-239's own example moves short 23,450 to
23,550 with the wing left at 23,650. I have no option chain for the 23,300 case tonight, so I do not state its delta
strike; it moves with IV and days left, while the entry-distance strike does not. Strategy 82 (your paper IC mirror,
live day today) would show both in Compare; not run tonight.
Recommendation: A (split by button). A-05, "roll the whole spread", uses entry distance (Q255 is your explicit,
dated, worked answer, and ADR-239 was a technical definition that did not name it); A-02 and A-04 use the playbook
delta, since the catalogue names a delta for them.
- A: user sees two rules under two buttons; the screen should say which basis was used (the code already records
  `basis`). Stays inconsistent: the same tested short lands at different strikes depending on the button. Needs the
  entry spot stored per strategy (new data) for A-05 only.
- B: every roll uses entry distance (Q255 everywhere). One rule; the approved playbook wording "out to 0.20 delta"
  stops being true and its texts change; entry spot stored per strategy.
- C: every roll uses the playbook delta (what is built). Strikes match the playbook; REQ-046 AC-4 and the Q255
  example change (SPEC CHANGE to your 2026-09-29 answer); no new data; the AC-4 fail is closed by amending text.
Meanwhile: nothing changed. The code stays as is (delta basis, ADR-239); REQ-046 AC-4 stays as written and stays
FAIL in the W-200 evidence (the orchestrator records it from the verifier reply); no decision row. The clash is not
called settled, "for information" or "no business call". Not applied.
Waits: the AC-4 fix round of W-200 (store the entry distance, or change the text) and any change to `roll_distance`
for A-02/A-04/A-05. Everything else continues: AC-1 to AC-3 and AC-5 (the verifier found Before/After and the payoff
chart present), A-06 (shift N strikes, not distance-based), the other GC-IC1 steps and the 09:15 live day.

## To tell the owner at 09:15 (one line)
"W-200 AC-4 failed: rolls use the playbook delta, not your Q255 entry-distance rule. Q1 in
owner-questions-2026-11-04.md asks which wins; I recommend A. Nothing was changed meanwhile."

## Not done tonight
No question tool call, no ADR row, no commit, no message to a lane.

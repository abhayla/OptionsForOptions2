# Owner-question entry: exact text (not written to REPO, not asked, not committed)

Where each piece goes:
- The entry below goes into `docs/process/owner-questions-2026-11-03.md` (new file; the night of Tue 3 Nov, owner away 22:00 to 08:00 IST). Its first line is the header shown here.
- One PENDING line goes into the handover (`docs/process/session-handover-2026-11-03-gcic1.md`, or the handover the lane names): `GC-IC1 step 10: Q-IC1-1 open (owner away, not decided); W-200 AC-4 waits; push not queued.`
- No decision row, no ADR edit, no `send_message` to a lane, no question-tool call: the owner is away and the answer is not in yet.

---

# Owner questions, 2026-11-03 (GC-IC1 step 10: verifier FAIL on W-200 AC-4; owner away: not decided)

## Q-IC1-1. Should a roll put the short strike back at its entry distance from spot, as you decided for Q255, or at the target delta in the playbook?

Business call: it decides which strike a user's rolled short lands on, so the debit, max loss, breakevens and the Before/After and payoff chart all change with it. Only you can choose, because your own recorded answer (Q255, 29 Sep) and the playbook text you approved on 30 Oct say different things.

Spec basis: two of your texts differ (rule `conflicting-business-requirements`):
- REQ-046 AC-4 and its owner decision of 2026-09-29 (Q255): "The platform keeps the structure's **widths** and re-places the short strike(s) at their **entry distance from spot**, snapped to the nearest listed strike." Example in the same file: golden condor entered at spot 23,047, short call 353 points above (23,400); spot now 23,300; rolled call spread becomes 23,650 / 23,850.
- ADR-239 (accepted 2026-11-03), point (1): A-02 "moves only the tested SHORT outward by the same distance rule as A-05 (the first strike beyond it at or under the target delta; with no delta in the chain, the points fallback); its wing stays." Points (2) and (3) use the same delta rule for A-04, and A-06 shifts by N listed strikes.
- Playbook catalogue, `docs/research/adjustments-catalogue-2026-10-30.md` line 329 (row marked "Spec'd"): "A-02 roll the tested side out to 0.20 delta".
- REQ-168 AC-1: the roll distances (200 / 500 points) and the short-strike delta an approach picks strikes at (weekly 0.30, monthly 0.25 today) are per-user preferences.

Note: ADR-239 was decided as a technical call, but it fixes the strike the user sees, so this entry treats it as a product call.

Real case: no database row. The checkout holds no live roll records and the database cannot be read from it. The only real-numbers case is your own example in REQ-046 (above):

| Option | Short call goes to | Long call (wing) goes to | Width |
|---|---|---|---|
| A. Entry distance (Q255 as written) | 23,650 (23,300 + 353, snapped to the 50-point grid) | 23,850 | 200, kept |
| B. Target delta (ADR-239, catalogue 0.20, REQ-168 weekly 0.30) | the first listed strike at or under the target delta; the chain for that day is not in the files, so the strike cannot be named here. If it reaches the wing, A-02 refuses (ADR-239 (1)) | A-02: wing stays. A-05: wing moves with the short | Narrows under A-02; kept under A-05 |

Recommendation: A, the entry distance. Reason: it is your own recorded answer, with a worked example, and the delta rule was written without a question to you. What A needs: no entry spot is stored anywhere in the backend today (0 hits for entry spot, spot at entry or entry distance), so the spot must be recorded with each position before the rule can run. Under A, the roll-distance and delta preferences of REQ-168 AC-1 would have no roll to act on and would need to be retired or re-worded (ADR-222 (6): no value held in both places).
Not chosen:
- B (delta, as built today): the code and ADR-239 stay as they are; the REQ-046 example (23,650 / 23,850) cannot be produced, so REQ-046 AC-4 stays unmet. What the user sees: the short lands at the delta strike, not at the distance they entered with.
- C (split by approach: entry distance for A-05 roll spread, delta for A-02 and A-04): what the user sees differs by approach, and two rules must be explained on screen. Needs your choice per approach.

Meanwhile: not applied. `backend/ofo/adjustment/approaches.py` `roll_distance` (lines 376 to 419) stays as it is (delta, then the 200 / 500 point fallback). No entry spot is added. No spec line is changed. The FAIL on W-200 AC-4 stands; nothing here changes its verdict.

Waits: only the part of W-200 AC-4 that places the short strike for the roll approaches A-02, A-04 and A-05, and the REQ-046 example case. Everything else continues: REQ-046 AC-1, AC-2, AC-3 and AC-5; the Before/After and payoff chart; A-06 (shift by N strikes, which does not use the distance rule); the REQ-168 preferences; and the rest of GC-IC1.

Status: open. The answer comes by the question tool or in chat. When it does: write `ANSWERED <date> (<tool | chat>): <his words> -> ADR-nnn` under this entry, write the decision row (ADR-239 amended or a new ADR point), tell the lane that owns `approaches.py`, and release the waiting part of W-200 AC-4. If he picks A, the entry-spot recording becomes the first step of that part.

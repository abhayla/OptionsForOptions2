# owner-question-entry.md
(Exact text. Nothing committed, nothing asked. Owner is away: 22:00 to 08:00 IST, so per the skill and hook
`question_night_guard` the question is NOT asked; it is written to
`docs/process/owner-questions-2026-11-04.md` (new file, would be created at that path) for the 09:15 Kite login.)

## Where each piece would go
1. The block "FILE: docs/process/owner-questions-2026-11-04.md" below -> that new file.
2. The "Handover line" block -> `docs/process/session-handover-2026-11-04-*.md` under PENDING.
3. The friction-log row -> `docs/process/friction-log.md`.
4. The cut last words of `evidence/W-200/AC-4.md` are the orchestrator's footer, not mine to write (builders never
   write evidence/); the orchestrator would add: "Owner question 1 in owner-questions-2026-11-04.md".
5. No decision row tonight (spec-first R4: a row follows an owner answer). After the answer, the row goes in a new ADR
   point by the number the coordinator hands out (skill step 3), plus a change of REQ-046 text only if he picks B.

Search done (skill step 1, `spec_search.py`, words "roll entry distance delta short strike"): it found REQ-046 line 46,
open-questions Q255 (line 319), ADR-239 point (1), ADR-222 point (6). These do NOT settle the clash: Q255 (owner,
2026-09-29) says entry distance; the catalogue (2026-10-30) says "A-02 roll the tested side out to 0.20 delta"; ADR-239
(2026-11-03) says the distance rule is the target delta, and says it was "decided by the orchestrator under the owner's
standing rule that technical calls are not asked". Which strike a roll lands on is what the product shows, so it was
the owner's call, not a technical one. ADR-239 never cites Q255.

---
## FILE: docs/process/owner-questions-2026-11-04.md

# Owner items, 2026-11-04 (written 01:20 IST, owner away; read at the 09:15 login)

## 1. Needs your answer: where a rolled short strike lands, entry distance or target delta (W-200, REQ-046 AC-4)

- What happened: the independent verifier failed W-200 AC-4 on 2026-11-03. The build puts a rolled short at the
  playbook's target delta (else a 200 / 500 point fallback). Your 2026-09-29 rule (Q255) says: keep the widths and put
  the short back at the distance from spot it had when the trade was entered. The build does not do that, and it stores
  no entry spot anywhere (0 hits in backend/), so it cannot.
- Real case (REQ-046's own example): golden condor entered at spot 23,047, short call 23,400, so 353 points away. Spot
  is now 23,300. Q255 gives 23,300 + 353 = 23,653, snapped to 23,650 / 23,850 (200-point wing kept). The delta rule gives
  the first strike at or under the target delta, which is a different strike (not computed here: the chain at that
  moment is not in the finding). ADR-239's own A-02 example: short 23,450 CE, wing 23,650 CE, delta strike 23,550, so
  the spread narrows from 200 to 100 points. That also breaks "keep widths".
- Why it happened: ADR-239 (3 Nov) fixed the roll distance as the target delta (A-05's rule, extended to A-02 and A-04)
  and recorded it as a technical call; Q255 was not cited. Your approved playbook catalogue (30 Oct) also names delta
  ("A-02 roll the tested side out to 0.20 delta"). So two things you approved disagree.
- Question: When a trader rolls a short strike, where should the proposal put the new short?
- Spec basis: REQ-046 AC-4 and "Owner decision (2026-09-29, Q255)"; open-questions Q255; ADR-239 point (1) (the delta
  rule). Option B is a SPEC CHANGE to Q255: "re-places the short strike(s) at their entry distance from spot". Also
  ADR-214 (4a, numbers per stage of the trade), ADR-222 point (6) (target delta is a user preference), REQ-155 AC-1.
- Why a trader rolls: (1) the short is tested and he wants it back to the risk he first chose (entry distance serves
  this); (2) he wants the same chance of the short finishing in the money as the plan says (delta serves this, and it
  moves with days left and IV); (3) he wants to keep the same width so max loss stays defined (Q255 serves this; delta
  with the wing left in place does not).
- Options (recommended first):
  - A (recommended): Entry distance is the default for roll proposals that keep width (A-05 and the whole-spread
    rolls), exactly Q255: "Rolled to 23,650 / 23,850: the same 353 points from spot as when you entered." The target
    delta is shown beside it as information: "This short is now at 0.17 delta; your playbook says 0.20." Every strike
    stays editable. A-02, which your catalogue defines by delta, keeps the delta rule, and its screen says "Rolled out
    to 0.20 delta; the spread is now narrower (100 points)". Neither earlier approval is overridden.
  - B: Delta everywhere (what is built now). SPEC CHANGE: Q255 is replaced. Screen: "Rolled to the first strike at or
    under 0.20 delta." Width is kept for A-05 only. Cheapest: no entry spot to store.
  - C: Entry distance everywhere, A-02 included (width kept, so A-02 would equal A-05 for a short). Delta only as
    information. Closest to Q255; makes the catalogue's A-02 line wrong.
- One open fact for A or C: an imported real position has no entry spot (the broker gives fills, not the spot at the
  time). Proposed default: use the spot at the first fill's time from stored candles; if none, say "Entry distance not
  known: using the 0.20 delta rule" and fall back to delta. Tell me if you would rather it refuse.
- Meanwhile (decided, spec-conformant, no action from you): REQ-046 AC-4 stays FAIL and is not claimed anywhere. No code
  change to the roll tonight, because the fix differs by your answer (A and C add an entry-spot field and a position
  migration; B only edits REQ-046). W-200's other criteria are untouched; the verifier report stands.
- To answer: reply "1 A", "1 B" or "1 C".

---
## Handover line (session-handover-2026-11-04-*.md, under PENDING)
PENDING: W-200 AC-4 FAIL (verifier 2026-11-03): roll lands at target delta (ADR-239) vs Q255 entry distance (REQ-046).
Owner question 1 in owner-questions-2026-11-04.md, recommendation A. After the answer: decision row (new ADR point,
number from the coordinator; SPEC CHANGE note if B), REQ-046 text changed only for B, then a brief for the entry-spot
field and roll_distance (A, C). ADR-239 point (1) needs a cross-reference to Q255 whichever way he answers. Process
note: a decision about which strike a roll lands on was taken as "technical" in ADR-239.

## Friction-log row (docs/process/friction-log.md, improve-proactively I1)
2026-11-04 | an orchestrator-decided ADR (ADR-239) overrode an owner decision (Q255) because the Q row was not searched |
fix: add "search open-questions.md for DECIDED Q rows on the subject" to the brief checklist for any strike or number
rule | status: new

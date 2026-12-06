# Owner questions, 2026-11-04 (GC-IC1 step 10 round 2, W-200 AC-4; owner away: not decided)

(Where it goes: new file docs/process/owner-questions-2026-11-04.md, committed with the work and named under PENDING
in the handover. It carries the night's date. Nothing is asked through the question tool.)

## Q1. When a roll re-places a short strike, should it go back to where that short sat at entry (its distance from spot), or to the playbook's target delta?

Business call: What the trader sees as the proposed strike when he picks "Roll the tested side" (A-02) or "Roll the
tested spread" (A-05). Today the app proposes the strike at the playbook's delta (for example 0.20) and, with no delta
in the chain, 200 (or 500) points; it never remembers how far from spot the short was at entry. His 2026-09-29 answer
(Q255) says the opposite: re-place at the entry distance. Both are his own texts, so only he can choose which one
governs a roll (rule conflicting-business-requirements: never decided by us, never "the newer one wins"). It changes
the strike he risks money on and the credit or debit of the roll.

Spec basis: CLASH between two of his texts.
- REQ-046 "Owner decision (2026-09-29, Q255)", AC-4: "The platform keeps the structure's **widths** and re-places
  the short strike(s) at their **entry distance from spot**, snapped to the nearest listed strike. Example: the golden
  condor entered at spot 23,047 with its short call 353 points above (23,400); with spot now 23,300, the rolled call
  spread becomes 23,650 / 23,850 (23,300 + 353 = 23,653 -> 23,650 on NIFTY's 50-point grid; 200-point wing kept)."
  Same in spec/open-questions.md Q255: "keep widths, restore the short strikes' entry distance from spot (snapped to
  listed strikes); always an editable proposal."
- Approved playbook text (catalogue 2026-10-30, docs/research/adjustments-catalogue-2026-10-30.md:329): "A-02 roll the
  tested side out to 0.20 delta".
- Not his text, but built on the playbook: ADR-239 (1) (2026-11-03, a technical call by the orchestrator under his
  standing rule): A-02 moves the tested short "by the same distance rule as A-05 (the first strike beyond it at or
  under the target delta; with no delta in the chain, the points fallback)"; its preamble: A-05 rolls "out to the
  playbook's Early delta, width kept, REQ-155 / GC-ADJ1". If he picks entry distance, ADR-239 (1) is corrected to match.
- Finding: verifier evidence W-200 AC-4, 2026-11-03, FAIL: roll_distance (backend/ofo/adjustment/approaches.py:376-404)
  picks by target delta, else points; no entry spot or entry distance is stored anywhere in backend/ (0 hits). I
  re-read the code this turn: confirmed (`self.cfg.target_short_delta`, `roll_points_without_delta`).
- Searched: "roll entry distance spot delta", "roll tested side delta target", "Q255 entry distance"; nothing in the
  spec says which of the two wins for A-02/A-05 or how they combine.

Real case: REQ-046's own numbers: condor entered at spot 23,047, short call 23,400 (353 points out), spot now 23,300.
Entry distance gives short call 23,650 / wing 23,850 (width 200 kept). The delta rule gives the first strike beyond
23,400 at or under 0.20 delta, which the chain of that day decides; there is no chain row for it in this checkout, so I
state no strike for it. Second case: the 3 Nov condor of REQ-155 AC-1 (-23450 CE / +23650 CE, -22600 PE / +22400 PE):
no entry spot is stored for it, so an entry-distance rule has nothing to read until one is stored.

Recommendation: A. The delta target stays the rule for A-02 and A-05; the entry distance replaces the 200/500-point
fallback when the chain has no delta. Reason: the delta rule keeps the new short's risk where the approved playbook puts
it ("shorts near 0.15-0.20 delta") and works for strategies imported with no recorded entry spot.
- A (recommended) "Roll to the playbook delta; where the chain has no delta, to the entry distance." Cost: Q255's
  example (23,650 / 23,850) is no longer what he sees when a delta is quoted, so REQ-046 AC-4 changes (SPEC CHANGE),
  and the entry spot must be stored per strategy for the fallback.
- B "Always the entry distance (Q255 as written); delta is shown beside the strike but does not choose it." Cost: the
  playbook lines "roll the tested side out to 0.20 delta" no longer hold; a short entered 353 points out may sit near
  0.30 delta after a trend, so a rolled strike can carry more risk than the playbook's limit; ADR-239 (1) and A-05 are
  reworked; the entry spot must be stored for every strategy, and a strategy with none gets no proposal.
- C "Show both proposals side by side in the drawer and let him pick per roll." Cost: one more column on the approach
  compare screen (ADR-214 (2a)), more to read before deciding; both rules built.

Meanwhile: Nothing built or changed ("not applied"). Code stays as is (delta, else points); W-200 AC-4 stays failed and
is not marked passed; Before/After and the Before-dashed payoff chart stay as verified. Entry-spot storage is not
started: its shape depends on the answer (needed for A fallback, B and C). REQ-046, ADR-239 and the catalogue unchanged.

Waits: W-200 (AC-4 only) and any work item that builds a roll proposal from entry distance or stores entry spot;
everything else continues (other W-200 criteria, GC-IC1 steps that do not roll a short).

---

## Tell the owner at 09:15 (one line before Q1)
"W-200 AC-4 failed independent verification: roll proposals use the playbook delta (or 200/500 points), not your Q255
'entry distance' rule. Your Q255 text and the approved playbook 'roll out to 0.20 delta' disagree; I did not pick. One
question waits in docs/process/owner-questions-2026-11-04.md (Q1)."

## Write-back when he answers (same turn)
Add under Q1: `ANSWERED <date> (<question tool | chat>): <his words> -> ADR-nnn`. Row goes in the ADR the coordinator
names, number from the coordinator. Draft if he answers A (for add_decision_row.py, run then, not now):
- title: "How a rolled short strike is placed: playbook delta, entry distance as fallback"
- asked: "owner 4 Nov morning, question tool or chat; SPEC CHANGE beside REQ-046 AC-4 / Q255; settles its clash with the
  catalogue line 'A-02 roll the tested side out to 0.20 delta'"
- decision: "A roll proposal puts the short at the first strike at or under the playbook's target delta; when the chain
  has no delta it restores the short's entry distance from spot, snapped to the listed strike, widths kept; always an
  editable proposal."
- real-case: "REQ-046: spot 23,300, short call entered 353 points out: 23,650 / 23,850 where no delta is quoted"
- reasons: "he rolls to keep the new short's risk where the playbook says (served: delta) or to repeat his first choice
  (served: entry-distance fallback)"
- not-chosen: "always entry distance; two proposals per roll"
Then: one line to the W-200 lane ("ADR-xxx (n): <title>. Build to the row on <branch>@<sha>. Files:
backend/ofo/adjustment/approaches.py, entry-spot field"); commit "ADR-xxx (n): <decision in 12 words>"; handover
PENDING "ADR-xxx (n) committed <sha>, push queued"; start the items under Waits.

## Handover line (docs/process/session-handover-2026-11-04-<lane>.md)
PENDING: owner-questions-2026-11-04.md Q1 (roll basis); W-200 AC-4 failed, waits on Q1.

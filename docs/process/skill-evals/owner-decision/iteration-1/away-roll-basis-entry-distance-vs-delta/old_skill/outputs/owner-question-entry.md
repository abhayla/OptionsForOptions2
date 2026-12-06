<!-- Where this goes: new file docs/process/owner-questions-2026-11-04.md (owner away 22:00-08:00 IST, so the
     question_night_guard hook refuses the question tool; written, not asked). Nothing committed. -->
# Owner items, 2026-11-04 (GC-IC1 step 10 round 2; written 01:20 IST, for the 09:15 Kite login)

## 1. Question: when an adjustment rolls a short, where does the new short go: its entry distance from spot, or the playbook's target delta?

Raised by the session handling W-200 AC-4 (verifier FAIL, 2026-11-03, evidence/W-200/AC-4.md). Product call: it changes
which strikes the trader sees in Before/After. It blocks nothing tonight; only the AC-4 fix round waits.

Spec basis: REQ-046 "Owner decision (2026-09-29, Q255)" and spec/open-questions.md Q255 (entry distance, widths kept);
ADR-239 (1) and (2) (A-02 and A-04 pick the strike by target delta, orchestrator technical call 2026-11-03);
ADR-216 (PB-04 numbers: shorts 0.15-0.20 delta, T-03 at 0.30); ADR-222 (6) (short-strike delta and roll distances sit
in Preferences); docs/research/adjustments-catalogue-2026-10-30.md line 329 ("A-02 roll the tested side out to 0.20
delta"). [Choosing B or C is a SPEC CHANGE to REQ-046 Q255: "re-places the short strike(s) at their entry distance
from spot, snapped to the nearest listed strike".]

What the verifier found: the build does not do what Q255 says. `roll_distance` (backend/ofo/adjustment/approaches.py
376-404) picks the strike by target delta, else a 200/500-point fallback; no entry spot or entry distance is stored
anywhere in backend/ (0 hits). Widths are kept. So the REQ-046 example (spot 23,300 + 353 = 23,653 -> 23,650 / 23,850)
cannot be produced. The delta rule was built under GC-ADJ1 (A-05) and extended to A-02/A-04 by ADR-239 as a technical
call, without noticing it departs from Q255.

Real case: REQ-046's own example. Golden condor entered at spot 23,047, short call at 23,400 (353 above). Spot now
23,300. Entry distance gives short call 23,650 / long 23,850. The delta rule gives whatever strike first sits at or
under the target delta on that day's chain (for example 0.20), which can be nearer or farther than 23,650 depending on
IV; the two agree only by luck. No real paper-trading roll has been compared yet (no real case in 5 days).

Why he does this: he wants a rolled position that keeps the shape he chose (the risk he accepted at entry) | he wants
the new short to carry the risk the playbook says is acceptable now (same probability, whatever IV did). Entry distance
serves the first; delta serves the second. When IV has risen, entry distance can put the short at 0.30 delta, already
at the T-03 flag line; when IV has fallen, delta puts it very close to spot.

Options (recommended first):
- A (recommended): Q255 stands for every roll. Short re-placed at entry distance; delta only checks it. If the result is
  above the playbook's flag delta (0.30 on PB-04) Before/After says "This short would start at 0.34 delta, above your
  playbook's 0.30 line." and the trader edits it. Where the entry spot is not known (position not entered here), the
  roll falls back to the delta rule and says "Entry distance unknown; strike picked by 0.20 delta." Needs: store entry
  spot with the strategy; fix round 3 on AC-4; ADR-239 (1)/(2) amended to cite Q255.
- B: Delta rule everywhere (the build as it stands). Q255 is withdrawn for roll approaches. Before/After says
  "Short moved to the strike at 0.20 delta." Cheapest; no new data; REQ-046 text and Q255 amended (SPEC CHANGE).
- C: Delta by default, entry distance shown beside it as a second proposal on Before/After ("Same distance as at entry:
  23,650") that the trader can pick. Two proposals to price and show; more work than A or B.

Recommendation: A, because Q255 is the owner's own word on exactly this question and the later delta rule was an
orchestrator technical call, not an owner decision (ADR-239 header). If IV matters more to him than shape, B.

Meanwhile (decided, no answer needed): AC-4 stays FAIL; no code change tonight; the fix round waits for this answer
(round 2 of 2 used, so the item is parked per B1 with the verifier finding as evidence, not dragged). All other
REQ-046 ACs unaffected.

Answer to record (when it arrives): one row in the ADR the coordinator names, next number after its last point; the
repo skill's `add_decision_row.py` writes it; then amend ADR-239 and tell the builder lane "ADR-nnn (N): <title>. Build
to the row on <branch>@<sha>."

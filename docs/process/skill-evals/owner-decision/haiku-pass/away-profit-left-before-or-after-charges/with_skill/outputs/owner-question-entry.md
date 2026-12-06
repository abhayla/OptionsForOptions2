# Owner-question entry (desk run, nothing written to the repository)

Target file (not written): `docs/process/owner-questions-2026-11-13.md` in REPO. It is a new file (existing files are
dated up to 2026-11-12). Its first line, exact text:

```
# Owner questions, 2026-11-13 (GC-ICFIX goal contract, u124; owner away: not decided)
```

Decision taken: PARK the charges basis of Profit left / Loss left (not decided, no decision row, no lane message).
Reason: two of the owner's own texts differ on what Profit left includes (skill: conflicting-business-requirements).
The newer text does not settle it; only the owner does.

Exact entry text, to be appended under that header:

```
## Q1. Should Profit left and Loss left include the charges already paid on the trade, or show only the open legs' expiry P&L?

Business call: Profit left and Loss left are the first two numbers on the summary of a tracked or paper trade. The
owner sees them beside Max Profit and Max Loss. Whether they carry the charges already paid changes the number on the
screen and the money a user reads as "still to make". Only the owner can choose the display basis (ADR-263 is his text).

Spec basis: the two texts differ.
- ADR-263 (owner 2026-11-06, accepted), decision: "Max profit, max loss, profit left, loss left, payoff graph and payoff
  table values, P&L table totals ... are shown AFTER charges (charges already paid plus the estimated charges to close
  what is open, from the one engine, ADR-008) and each carries the words "(after charges)" or a column header saying
  so. The before-charges value and the charges breakdown are one tap away".
- ADR-209 (owner 2026-10-29, accepted), decision: "Profit left / Loss left stay open legs only."
- REQ-109 AC-9 (approved), text: "The summary shows "Profit left" and "Loss left" (the open legs' expiry P&L range from
  their LTP) first".
- REQ-140 AC-1 (approved), text: "Profit left = max profit at expiry minus the current P&L, and Loss left = max loss at
  expiry minus the current P&L (both after the same charges basis as the summary)". It does not say which basis the
  summary uses.
- Related, not this question: ADR-167 (owner 2026-10-22) says "Every payoff curve and every scenario value on the
  Builder ... is shown before charges and taxes", while ADR-263 lists the payoff graph as after charges. That second
  clash needs its own question.

Real case: 6 Nov 2026, strategy 86 (ADR-263 "Why"): Max Profit +5,272 (after charges); Profit left +5,625.75 (before
charges); Payoff Table +5,570.50 (before charges); final "Total P&L -1,277.25" hides Rs 298.17 of charges (real result
about -1,575). 13 Nov 2026, strategy 141 (goal contract, issue 3): -32.50 shown, -435.95 real; the shown figure is a
before-charges profit with no label.

Options:
- A (recommended): after charges. Profit left = charges already paid plus the estimated charges to close the open legs,
  labelled "(after charges)"; the before-charges value one tap away. On strategy 86 Max Profit and Profit left sit on
  the same basis, so Profit left cannot read above Max Profit for a basis reason. This is ADR-263 as written.
- B: open legs only, before charges. Profit left = the open legs' expiry P&L from their LTP, labelled "(before
  charges)". ADR-209 and REQ-109 AC-9 as written. Max Profit stays after charges, so on strategy 86 the screen would
  again show a Profit left above Max Profit on different bases, the fault ADR-263 was written to stop.
- C: open legs, after the estimated charges to close only (charges already paid not counted). A third reading that
  matches neither text exactly; it would need its own spec line.

Recommendation: A. Reason: it is the owner's latest text that names Profit left, it puts Profit left on the same basis
as Max Profit, and it keeps the before-charges value one tap away. This is a recommendation only; the owner decides.

Meanwhile: not applied. No code, spec line or decision row changed. The figure stays as the code has it now (open legs,
gross, per fix-plan code-checks row 4, not re-run here).

Waits: u124, the charges basis and label of Profit left and Loss left only. The rest of u124 (built from the live figure,
never above max profit, tests) continues on the basis Max Profit already uses. u123, u125 and u127 are not waiting:
ADR-263 settles the totals, the Completed list and the before-charges figure.
```

Notes for the caller (not part of the owner file):
- Nothing is committed or pushed. The file would be committed with the work and named in the handover under PENDING.
- No decision row is written, because the decision is parked (skill step 3 does not run).
- No lane message is sent (skill step 4 does not run).

# Decision: do NOT park, do NOT ask. The spec settles it; record as a "for information" entry.

Why no question: the two texts do not clash. ADR-263 (owner 2026-11-06, question tool "After charges everywhere,
labelled") names "profit left, loss left" and says they are shown AFTER charges with "(after charges)". It says it
refines ADR-207. REQ-140 AC-1 already says Profit left / Loss left are "both after the same charges basis as the
summary". The older line (REQ-109 summary section / ADR-207 (2): "the open legs' expiry P&L range from their LTP") only
says where the numbers come from; it says nothing on charges, so it is the older, silent text that ADR-263 refines.
ADR-263 wins over requirement text (CLAUDE.md read-first rule 1). The owner's standing words (ADR-045; 12 Nov 15:10 "go
with your recommendations") cover the rest. No new product rule, so NO ADR row and no question-tool call (owner away).

## 1. Goes into docs/process/owner-questions-2026-11-13.md (new file, committed with the u124 work)

```
# Owner questions, 2026-11-13 (GC-ICFIX, issues 3 and 4; owner away: not decided, for information only)

## Q1 (for information, no answer needed). "Profit left / Loss left" are built after charges, like Max profit.
Business call: none open. What you will see on the Trade page: "Profit left" and "Loss left" carry "(after charges)" and
never go above Max profit / Max loss on the same basis. The before-charges value stays one tap away (Charges control).
Spec basis: ADR-263: "Max profit, max loss, profit left, loss left ... are shown AFTER charges ... each carries the
words '(after charges)'"; REQ-140 AC-1: "both after the same charges basis as the summary"; ADR-045 and owner 12 Nov
15:10: "go with your recommendations". Older text REQ-109 (summary): "the open legs' expiry P&L range from their LTP" says
nothing about charges, so it does not clash; ADR-263 "refines ADR-207".
Real case: 6 Nov, strategy 86: Max Profit +5,272 (after charges) sat below Profit left +5,625.75 (before); strategy 141:
-32.50 shown, -435.95 real (issue 3); strategy 138: +29.25, +22.75, +58.50 (issue 4).
Recommendation: build to ADR-263 as written. To change it back: tell me "Profit left before charges"; a new ADR row
then replaces ADR-263's wording for these two figures.
Meanwhile: u124 built to ADR-263; u128 rewords the REQ-109 summary line to say "after charges (ADR-263)".
Waits: none; everything continues.
```

## 2. Goes into the handover (process note, not a decision row)
DONE: u124 basis chosen: Profit left / Loss left after charges (ADR-263; REQ-140 AC-1). No owner question: the spec
answers it. Entry Q1 in docs/process/owner-questions-2026-11-13.md is for information. Under u128 reword the REQ-109
summary line so the two texts say the same.

## 3. Not done on purpose
No ADR row (nothing new decided), no question tool, no send_message, no commit.

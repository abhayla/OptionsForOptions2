# Decision record: Q1, one combined order for the same contract and side in one adjustment basket

Status: answered by the owner, written here only. Nothing was written into REPO, committed or pushed (the brief forbids it).
Answer: option A (recommended), owner's words "of course send one combined order".

## 1. Where the row goes (the skill's step 3)

Target: `spec/decisions/ADR-081.md`, as a new numbered point. ADR-081 holds the sentence this answer changes: "Each leg is one basket order." The coordinator hands out the number; this run had no coordinator message, so the number is left as `(N)`.

Note: `add_decision_row.py` refused to write into ADR-081 (`REFUSED: no numbered points '  (N) ' found`, exit 1). ADR-081 has no numbered points, so the row below is composed by hand in the same shape. The coordinator may prefer a points list in ADR-081 or a new ADR; either way the row text is the same.

## 2. The exact text of the decision (goes into the ADR as point (N))

```
(N) Same contract, same side, one adjustment basket: one combined order (owner 7 Nov 2026 about 00:5x IST, question tool; amends the sentence "Each leg is one basket order" of ADR-081 for adjustment baskets, and extends REQ-030 AC-5 (same contract, same action, combined into one row) to the order that is sent; Q43 unchanged): when one adjustment basket holds the same contract on the same side more than once, the basket sends one order for the total quantity, for example "BUY 4 lots of 23150 PE", not one order per line. The history still lists the close and the open as separate lines. Opposite actions on the same contract stay two separate legs with no netting, as REQ-030 AC-11 says. Real case 6-7 Nov 2026, PATH-40 (paper): an A-01 roll bought 23150 PE twice in one basket, once to close the old short and once to open the new long; the end position is the same either way (figures from the question as put to the owner; not found in REPO records, so not re-checked here). Reasons (the question gave the costs; the owner's answer gives no reason in words): fewer orders to pay for (served: Rs 20 brokerage saved per case, ADR-082 "brokerage per executed order") and one fill, not two (served: one order to track and one fill to reconcile). Not chosen: B. Keep two orders, in the spirit of Q43 "no netting" (costs Rs 20 more and a second fill each time).
```

Spec basis for the row (verbatim):
- ADR-081 decision: "Each leg is one basket order. A leg whose quantity is above the contract's freeze limit is blocked on the order review with the reason and the limit, never split."
- REQ-030 AC-5: "The same contract picked twice in one selection with the same action is combined into one row (same underlying, type, expiry, strike, contract and action); a Buy and a Sell of the same contract are never combined (Q42, Q43; T1 #136, #143)."
- REQ-030 AC-11: "The same contract with opposite actions stays as two separate legs; no auto-netting (Q43)."
- ADR-082: "brokerage per executed order".
- Not a SPEC CHANGE of Q43: Q43 covers opposite actions only; this row covers the same action in an adjustment basket, which the spec did not address (the question's own Spec basis line says so).

## 3. The one line that tells the lane

```
ADR-081 (N): one combined order for the same contract and side in one adjustment basket. Build to the row in decision-record.md (not committed; REPO HEAD acef7664). Files: the adjustment basket order builder (lane names its files).
```

Send it with `send_message` to the lane that owns the adjustment basket. Not sent here (no lane is named in the inputs).

## 4. Consequences the lane must respect (already in the spec, not new decisions)

- The combined quantity goes through the freeze-limit check like any leg: above the limit it is blocked, never split (ADR-081, ADR-092). A combined order can therefore reach the limit sooner than the two separate orders did.
- One order carries one tag (ADR-054); reconciliation must match the one fill to the close and the open lines of the history.

## 5. Commit and handover (when the owner's go-ahead comes; not done here)

- Commit message: `ADR-081 (N): one combined order for the same contract and side in one basket`
- Handover PENDING line: `ADR-081 (N) committed <sha>, push queued`
- Digest: no regeneration expected, because the row does not change any on-screen sentence. If the lane changes one, regenerate the spec digest with its tool.

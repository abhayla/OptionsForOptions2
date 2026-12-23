# Owner questions, 23 Dec 2026: strike picker and special sessions

## Q1. Should the strike picker grey out Buy/Sell for contracts Zerodha has not confirmed?

Two of your rules conflict.
- REQ-030 AC-16: a contract Zerodha has not confirmed is shown as unavailable (today enforced on the Option Chain and
  at the Execute gate, not in the builder's strike drawer).
- ADR-330 (61): the builder keeps working on yesterday's contract list from 08:30 until today's list loads.
Example: greying built the plain way disabled every B and S button on 27 Nov 2026 at 08:31 with yesterday's list.
**Recommendation:** grey out only when today's list is loaded and says the contract is not tradable; with yesterday's
list, leave the buttons on. The Execute gate still refuses a bad contract. Not built until you answer.

Spec basis: REQ-030 AC-16; ADR-330 (61); issue 582 item 5.

## Q2. During a muhurat session, should paper exits and stops work? (no rush: next one is 29 Oct 2027)

Built as: prices and the screen read "open" during the session; Execute, paper orders and stops stay 09:15 to 15:30.
Example: on 8 Nov 2026 14:30 a paper stop would not have fired although NSE was trading.
**Recommendation:** keep it blocked until the 2027 timing is published, then decide.

Spec basis: ADR-119.

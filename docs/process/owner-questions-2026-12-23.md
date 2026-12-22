# Owner questions, 23 Dec 2026

## Held condor exit: whose price is recorded?

Two rules disagree for a position "Held at my broker".

- ADR-292 (4): "The user records each change with the existing paper order and exit forms at their own typed price (REQ-109)."
- The exit form that exists today (C10, REQ-109 AC-4) does not take a price. The server uses the live price it reads
  at that moment. The branch `claude/project-thread-odbt2o` does the same for a held position.

Effect, with a made-up example: you exit a sold call at 41.00 at your broker and record it ten minutes later when the
live price is 48.00. The app books 48.00, so the booked profit is wrong by 7.00 per unit. Outside market hours there
is no live price and the exit cannot be recorded.

**Recommendation:** for a held position only, the exit (and the exit half of a roll) takes your typed fill price.
Paper trades keep the server price.

Spec basis: ADR-292 (4), ADR-330 (73), REQ-109 AC-1 and AC-4.

## New wording to read

After a held exit the screen reads: "Exit stored. Not sent to Zerodha. Place it in Kite."
Spec basis: ADR-330 (73).

# Owner questions, 23 December 2026: after-close prices

## Q1. Should the app fetch the 3:30 closing price from Zerodha when it was not running at 3:30? (issue 768, not built)
- Today: if the app was off at 3:30 and you start it at 6 pm, a leg shows the first price it receives, for example
  100.10 "as of 15:33:48", not the 3:30 price (99.75). The label is honest, but it is not the close.
- Recommendation: yes, only for legs you hold, using the last one-minute price before 3:30 (not the exchange's
  day-closing figure, which ADR-200 (2) excludes). Build it after your Zerodha login works again, because only a real
  login can prove which figure Zerodha returns.
- Why it needs you: you decided on 26 Nov that the app reads it at start-up (ADR-330 (36)). On 27 Nov the session
  chose a saved table instead and set aside reading 15:29 from Zerodha, for the request limit and the 6 am session
  end (ADR-330 (63)). You were told of that choice and may reverse it.
- Spec basis: ADR-330 (36) and (63), ADR-200 (2).

## Q2. Done this way, say if you want it otherwise: a late price with no exchange time is not shown (issue 771)
- After 3:30, a price that arrives without Zerodha's own time is now ignored. The leg shows the saved close, or "no
  price" if there is none. Before, it was labelled with the time it reached the PC, for example "as of 21:05:12".
- The other choice was to label it "as of 15:30:00". ADR-330 (36) forbids that for a price first seen after the close.
- Spec basis: ADR-200 (2) and (4), ADR-330 (36).

# Owner questions, 23 December 2026 (written at night instead of asked)

## Q1. May cloud threads run the pre-push check with the proxy setting removed for that one command?
- Recommendation: yes, for this command only. `docs/process/runbook.md` (Before a push) already says to do it.
- Why it is asked: the cloud session's own rules say not to remove that setting, so a thread will not do it unasked.
- Without it: 1 of 256 app tests fails (`test_attack2_user_profile_outside_the_door_is_refused_by_the_egress_gate`),
  the check never says TOTAL PASS, and no thread can push.
- Spec basis: none (searched: proxy, pre-push).

**Withdrawn 23 Dec:** the failing test was fixed (pull request 908) and the full check passed with the proxy unchanged.

## Q2. The demo checklist asks for a real order, but the app places none. Which one stands?
- Checklist row B5 (approved as written, ADR-287, 11 Nov): "The strategy goes to the broker as a real order: basket to
  Kite, the user presses Execute, the app reads back what was executed". Row B7 asks for "One adjustment and one close
  on the B5 position".
- ADR-290 (11 Nov, later the same day): "No real order is placed through the app: ADR-289 part (2) (one real 1-lot iron
  condor on the owner's account) is withdrawn and ADR-281's paper-only hold stays in force for everything."
- What this blocks: ADR-287 says you reapply to Zerodha only when every row is ticked. B5 can never be ticked today.
- Recommendation: keep ADR-290 and change the checklist. B5 becomes: "A condor already placed at the broker is typed in,
  and the app tracks it to the exit." B7 becomes: "One adjustment and one exit are recorded in the app and match what
  was done at the broker." Row A1's proof drops the Kite basket and Execute. These are new words for approved rows, so
  only you can say them. The risk: Zerodha then sees a product that places no order.
- Spec basis: ADR-287, ADR-290, ADR-281, ADR-289 (withdrawn part).

## Q3. Should the app refuse to start in live mode from 1 December if next year's holiday list is missing?
- Recommendation: no. Keep a warning 30 days before the listed year ends. A missing year already blocks Execute
  (ADR-119), and refusing to start would also stop the screens you use to look at what you hold.
- The cost of "no": if the warning is missed, every day of the new year reads as closed, so rule checks, paper fills and
  alerts stop, not only Execute. The finding `market-calendar-runs-out-at-year-end` proposes the refusal for that reason.
- Today neither the warning nor the refusal is in the code on main (the finding marks it unguarded).
- Spec basis: ADR-119; knowledge/findings/market-calendar-runs-out-at-year-end.json.


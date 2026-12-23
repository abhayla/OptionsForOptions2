# Owner questions, 23 Dec 2026

## Held condor exit: whose price is recorded?

**Answered by the owner, 23 Dec 2026: the typed price, for a held position only. ADR-330 (79).**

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


## Q1. Withdrawn. May cloud threads run the pre-push check with the proxy setting removed?
- No answer is needed. The one test behind it was fixed (PR 908, same change in PR 910), and the full pre-push check
  passed with the proxy setting unchanged.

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

## Q4 (tracking-truth thread). Keep the 2-minute wait before a trade reads "Monitoring paused"?

If the background watcher dies, a trade can still read "active" for up to about 2 minutes and 10 seconds. The 2 minutes
is your decided window; the other 10 seconds is how often the screen re-reads (it was 30, now 10).

Example (2 December): the watcher was stopped at 11:30:12 and every trade read "active" until about 11:32.

Recommendation: keep 2 minutes. A shorter window can show "paused" when the watcher is only slow, and the server was
slow under load on 2 December (issue 888). Look again after the slowdown fix has had one live day.

Spec basis: REQ-115 AC-6 ("no heartbeat for 2 minutes"), ADR-286.

## Q5 (order-messages thread). What should a list say when it cannot be loaded?
**Today:** "Could not load this list. Nothing was changed." On Positions the real-position part can show this right after a paper exit was stored.
**Recommendation:** "Could not load this list." and drop "Nothing was changed."
**Spec basis:** none (searched: list failed, Nothing was changed, LIST_FAILED_TEXT); ADR-017 covers orders only.

## Q6 (order-messages thread). The server's message when it cannot check for a repeated order
**Today:** "No order was stored; ..." (code 583). On a repeat of the same press that can be false. The order screens no longer print it.
**Recommendation:** "The app could not check whether these orders were already placed. Read the Orderbook before you try again."
**Spec basis:** ADR-017 (no second order while the result is unknown); the sentence itself has no row (searched: 583, request key).

## Q7. "Held at my broker": how should Positions total it?

**Answered by the owner, 23 Dec 2026: the recommendation. ADR-330 (80).**

The paper wording that needed no new words is gone from a held position (ADR-330 (73)). The figures are unchanged.
**Example (made up):** you hold one condor at your broker, up 1,200.00, and have no paper trade. Positions reads
"Real P&L —" and "Paper P&L +1,200.00", and the filter "Real" hides the condor.
**Recommendation:** a third total, "Held at my broker P&L"; "Paper P&L" sums paper trades only; the "Real" filter shows
held positions. The server sends the three totals.
**Spec basis:** ADR-330 (10) and (73); ADR-292 (4). No row says which total a held position is in.

## Q8. "Held at my broker": paper words that need a new sentence to replace them

**Answered by the owner, 23 Dec 2026: the recommended words. ADR-330 (81); the filter button with Q7, ADR-330 (80).**

Still shown for a held position (made-up condor in each case):

| Where | Shown today | Recommended words |
|---|---|---|
| Builder total when prices stop | "Paper P&L paused - prices not live" | "P&L paused - prices not live" |
| Same, no live connection | "Paper P&L paused - live prices are not connected" | "P&L paused - live prices are not connected" |
| Button and dialog title while adding it | "Add to Paper" | "Add position" once the box is ticked |
| Message after saving it | "Added to Paper" and the link "Open Paper position" | "Stored in the app" and "Open position" |
| Positions filter button | "Paper" (the held condor is under it) | decided with Q7 |
| Idea closed after an order | "Acted on - Paper - not sent to Zerodha" | "Acted on - Not sent to Zerodha" |

**Spec basis:** ADR-330 (73) ("the same screens", the real tag and the "Not sent to Zerodha" line); it gives no words
for these places. ADR-330 (78) fixes the "Acted on - Paper - ..." words for a paper order only.

## Q9. Adjustment history of a held position: which line per row?

**Answered by the owner, 23 Dec 2026: keep the short words on every row. ADR-330 (81).**

Each row now reads "Not sent to Zerodha" (it read "Paper - not sent to Zerodha").
**Example:** the first row is the condor you already hold; "Place it in Kite." there could make you place it twice.
**Recommendation:** keep the short words on every row.
**Spec basis:** ADR-330 (73) ("as in" the line with "Place it in Kite."), ADR-292 (4).

## Q10. "Today": should held money and paper money be added together?
**Today:** the "Today" figure adds held positions and paper trades into one number, and it shows under the "Paper" filter.
**Example (made up):** a held condor is up 1,200.00 today and a paper trade is down 200.00. "Today" reads +1,000.00
under "Paper", where only -200.00 is paper.
**Recommendation:** "Today" is paper only, plus a separate held figure for today, or held positions are left out of it.
**Spec basis:** ADR-330 (10), (80); ADR-326 (6).

## Q11. The tick line on a held exit when prices are not live
**Today:** "Prices are not live; the entry is the last captured price." It shows on an exit too, where no entry is made.
**Recommendation:** on a held exit: "Prices are not live. The price is the one you typed."
**Spec basis:** ADR-330 (28), (79).

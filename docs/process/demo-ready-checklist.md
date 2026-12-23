# Demo-ready checklist: what Zerodha must see before we reapply (approved 2026-11-11, ADR-287)

Status: **Approved as written by the owner on 2026-11-11 (ADR-287).** Written 2026-11-10 by GC-ICSAFE row c20 (standing
direction step 2, card D-02). Adding, dropping or rewording a row needs the owner's words again.
Rows B5, B7 and A1's proof were reworded on the owner's 2026-12-23 answer: no real order is needed (ADR-330 (82)).
Drafts of the written answers:
`zerodha-answers-draft-2026-12-23.md`.

Sources: Zerodha's written asks in ticket 403947 (finding F-31 in `spec/findings.md`), and the parts of the product
ADR-060 says must run end to end before the demo ("live data, the engine, saved strategies, the screens, the owner's
own orders through the Kite basket, and monitoring").

How to read the "State today" column: it holds only what was measured, with where the measurement is written.
`unmeasured` means nobody has checked it; the "Proof needed" column then says how to check. No state here is a guess.

## Part A. What Zerodha asked for in writing (F-31)

F-31 lists ten asks. (The plan for this list said nine; the count from the ticket text is ten, so all ten are here.)

| # | What Zerodha must see | State today | Proof needed | Who does it |
|---|---|---|---|---|
| A1 | The complete workflow, and how trades are executed | Drafted 2026-12-23 (`zerodha-answers-draft-2026-12-23.md`), not approved. Says what the product does today: it places no order (ADR-281, ADR-290) | A 1-page walk-through: log in, build an iron condor, watch, adjust, close. Written after row B5 is true | Session drafts; owner approves |
| A2 | The specific use case | Drafted 2026-12-23 (`zerodha-answers-draft-2026-12-23.md`), not approved | 5 to 8 lines taken from the vision: decision support for NIFTY/SENSEX option strategies, never advice (ADR-003) | Session drafts; owner approves |
| A3 | Whether the platform is in Production or Beta ("permissions are granted only for production-ready platforms") | Paused by ADR-291 (one user for now). Not production: the app runs on one PC and only the owner can log in (review of 2026-11-10, `docs/process/standing-direction.md`) | The app answers at a public link on a host, and a second person logs in and completes rows B1 to B7 | Owner picks the host and spend; session builds (standing direction step 4) |
| A4 | A demo video showing the complete functionality | Script drafted 2026-12-23 (`zerodha-answers-draft-2026-12-23.md`). No video recorded | One recording of the whole journey on live prices in market hours, with no cut between steps | Owner records; session prepares the script |
| A5 | The website/application link with demo credentials | Paused by ADR-291. No link exists. Demo login: unmeasured | A link that opens from outside this PC, and a demo account that can log in but cannot see the owner's live data (ADR-060: no other user sees live data from the owner's app) | Owner (host, spend); session builds |
| A6 | The API endpoints required (Holdings, Positions, Orders, Portfolio, Trade Book ...) | Listed from the code on 2026-12-23, main `76fb60e9` (`zerodha-answers-draft-2026-12-23.md`). Not approved | A list produced by a search of the Kite adapter for every endpoint it calls, each with why it is needed | Session |
| A7 | Unique and additional features | Short list drafted 2026-12-23 (`zerodha-answers-draft-2026-12-23.md`), no screen pictures yet. Not approved | A short list with one screen picture each; only features that work in the video | Session drafts; owner approves |
| A8 | Whether use is limited to Holdings, Portfolio, Positions, Order Book and Trade Book | Measured 2026-12-23 from the code: **No** (market data, funds, margin and profile are used too; holdings are not read). `zerodha-answers-draft-2026-12-23.md` | A yes/no with the A6 list beside it. Market data (A10) is used as well, so the honest answer is expected to be "no", to be confirmed by A6 | Session |
| A9 | A SEBI RA registration number, if the platform "provides investment research, recommendations, or advisory services" | Wording tests on main `76fb60e9`, 2026-12-23: 846 passed. They do not scan screen texts as a whole. Statement drafted, held for compliance (`zerodha-answers-draft-2026-12-23.md`). Decision support, never advice (ADR-003, ADR-055) | The wording checks pass on the release that is recorded, and a one-paragraph statement of why no RA number applies. Any registration the owner holds: owner states it | Owner (the statement is a compliance call); session runs the checks |
| A10 | The market-data endpoints required (Quote, Historical Data, WebSocket) | Listed from the code on 2026-12-23 (`zerodha-answers-draft-2026-12-23.md`). The product's normal instrument count: unmeasured. A test script carried 1,091 on one WebSocket on 2026-10-08 (F-32) | A list from the feed code: which of Quote, Historical, WebSocket are called, how many instruments, how often | Session |

Also in the ticket: "If required, we will schedule a demo call", and the ticket was closed on 2026-10-01, so
reapplying needs it reopened or a new one. Both are the owner's steps.

## Part B. What must work on screen first (ADR-060, and the goal sentence of the standing direction)

| # | What Zerodha must see | State today | Proof needed | Who does it |
|---|---|---|---|---|
| B1 | A person who is not the owner opens the link and logs in | Paused by ADR-291. Not possible today: only the owner can log in (standing direction, 2026-11-10) | A second person logs in from their own device | Session builds (step 4); owner names the tester |
| B2 | Live market data on the option chain and the builder | Works on the owner's account on this PC (live days 2026-11-02 and 2026-11-04 in the handovers). On a host: unmeasured | Chain and builder show prices with their time on the hosted app, in market hours | Session |
| B3 | Build an iron condor and save it (builder, My Strategies) | Works on paper on this PC (GC-ICGUIDE). With live prices at four expiries: not yet run (rows c10, c11 of this contract) | Rows c10 and c11 done with screenshots | Session |
| B4 | Every P&L and payoff number comes from one engine | Run 2026-12-23 on main `76fb60e9` (cloud). Engine, scenario, outcome, charges, adjustment and range suites: 2,811 passed, 0 failed. 112 database test files picked for money, engine and iron condor: 2,812 passed, 0 failed (one file needed more than 4 minutes and was run again). Whole `tests/` run: 11,121 passed, 2 failed, both `test_egress_gate.py` behind the cloud proxy (not calculation tests) | The engine test suites green on the recorded release | Session |
| B5 | A condor already placed at the broker is typed in, and the app tracks it to the exit | Unmeasured: no run of an iron condor held at the broker, typed in and tracked to the exit, is recorded | One iron condor already placed at the broker, all four legs typed in, tracked in the app to the exit; contracts, sides, quantities and prices match the broker | Owner gives the held condor; session types it in with the owner and reads back |
| B6 | Monitoring with no screen open: the loss alarm and the other rules are checked in the background | The margin-based loss alarm was NOT checked on any strategy on the live day 2026-11-04 (#627: 143 log lines "not checked"). Fix is in this contract (rows c22 to c24, proof c40) | One live day where the worker log shows the alarm checked on every open strategy and 0 "not checked for missing margin" lines | Session |
| B7 | One adjustment and one exit are recorded in the app and match what was done at the broker | Works on paper for iron condor (GC-ICGUIDE). For a condor typed in from the broker: unmeasured | One adjustment and one exit on the B5 condor, recorded in the app; contract, side, quantity and price of each match what the broker shows | Owner makes both at the broker; session records and compares |
| B8 | The app keeps working without a hand-push | Three known failures, each measured: the daily contract list is refused until forced (#680), two screens hang when database connections are short (#682), every day from 1 Jan 2027 reads as closed (#686). Fixes are in this contract | Three days of the daily refresh with no force; both screens answer with one connection; a 2027 date is named as "no calendar", and the 2027 list is loaded in December | Session; owner loads the 2027 list |
| B9 | The owner is told when the background watcher stops | Not built (#627 item 3). In this contract (rows c25 to c27) | One real test warning received on the owner's phone, and a stopped watcher raises one warning | Session |

## What this list does not cover

More strategy types (standing direction step 5), SENSEX, billing, and anything Zerodha did not ask for.

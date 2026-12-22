# Draft answers for Zerodha (ticket 403947): rows A1, A2, A4, A6 to A10

Status: **DRAFT. Not approved. Nothing has been sent to Zerodha.** The owner approves the content.
Based on the repository at main `76fb60e9`, read on 23 Dec 2026. The app was not run for this draft. "Proven live" below
means a dated record of a run on the owner's PC with live prices, on the build of that date.
Rows A3 and A5 (public link, demo login) are paused by ADR-291 (one user for now), so they are not drafted.
Read "Notes for the owner" at the end before approving.

---

## A1. The workflow, and how trades are executed

**Where the product stands.** It is in development. It runs on one computer and serves one user, on that user's own Zerodha Kite Connect app, which supplies the market data. There is no public link and no sign-up.

**How trades are executed.** The app places no order. It does not send, change or cancel any order at any broker. The user places every order themselves in their own broker's app, outside our product. The user then records what they did in our app.

**The workflow for an iron condor**

1. **Connect for prices.** The user logs in to Zerodha from Account & Settings > Broker & Market Data.
2. **Build or type in.**
   - Build: Strategies > Create Strategy, choose Short Iron Condor, open it in the Strategy Builder, set the strikes.
   - Type in: in the Strategy Builder, enter the legs of a condor already held at any broker.
3. **Look before recording.** The builder shows the payoff chart, maximum profit, maximum loss and breakevens.
4. **Record.** Add to Paper stores the legs, lots and prices. For a position held at a broker, the user ticks "Held at my broker" and enters the entry date, time and broker name. This step works in market hours only.
5. **Follow.** The app recalculates the open strategy in the background, including with no page open. It checks the rules of the user's playbook.
6. **Review.** When a rule is met, an alert appears inside the app. The user can compare possible adjustments side by side, including an exit. The app picks no overall approach.
7. **Act at the broker.** The user decides. Any real order is placed by the user at their broker.
8. **Record the change.** The user records the adjustment or exit in the app.
9. **Close.** A closed strategy moves to Completed Strategies.

**Limits**
- A recorded strategy does not update itself from the broker. The user records each change. (The app does read the account's Zerodha positions and order book for its Positions screen; see A6.)
- A recorded exit is priced by the app at its live price, not at the price the broker filled. The app's profit and loss can differ from the broker's.
- Alerts show only inside the app. There is no email, SMS or phone notification.

**Kite basket.** Code to hand a basket to Kite's own order page exists (ADR-054). It is switched off. The server refuses the order routes and the screens hide the Execute action. The switch can be turned on only in the test environment. No real iron condor has been run through it.

---

## A2. The specific use case

OptionsForOptions is a decision-support tool for NIFTY and SENSEX option strategies, starting with the iron condor.
The problem it addresses is impulsive, unplanned trading.
A trader builds a strategy, or types in one they already hold, and sees what can happen to their money at each market level.
The app follows the open strategy against the trader's own rules and says when a rule is met.
The trader can then review possible adjustments, decide, and act in their own broker account.
It gives no investment advice and it places no orders today.
It is not a trading terminal, an autonomous trading bot or copy trading.
Current stage: one user, on that user's own Kite Connect app, for market data.

---

## A4. Demo video script

Rules for the recording
- Record in market hours (Mon-Fri, 09:15-15:30 IST). Recording a strategy is refused when the market is closed.
- Each scene stands alone. Cuts between scenes are allowed. A single take is not assumed.
- Log in to Zerodha before recording. Keep client id, funds, margin, real positions and the address bar off camera.
- Several held features (platform strikes, probability of profit, chart tabs and others) are on whenever APP_ENV is development or test, and cannot be switched off there. Do not open the Ready-made tab or the Strategy Chart tab, and keep probability of profit off camera.
- Say "paper record" when the screen says paper. No real order is shown.

| # | On screen | What is said | Live market needed |
|---|---|---|---|
| 1 | My Strategies | "This tool helps a trader plan and follow option strategies. It places no orders. The trader places orders at their own broker." | No |
| 2 | Market > Option Chain, NIFTY | "Prices come from the user's own Kite Connect app." | Yes |
| 3 | Create Strategy > "I already know my strategy" > NIFTY > expiry > Short Iron Condor > Open in Strategy Builder | "The app loads a template shape with starting strikes. These are placeholders. The trader chooses the strikes." | Yes |
| 4 | Strategy Builder: change a strike; payoff chart; max profit, max loss, breakevens | "These figures show what can happen at each index level, before any trade." | Yes, for live figures |
| 5 | Add to Paper > review list > Confirm | "This is a paper record. No real money and no order." | Yes |
| 6 | Second strategy in the builder > Add to Paper > tick "Held at my broker" > entry time, broker > Confirm | "A condor already held at any broker can be typed in. The app follows it from now." The dialog also says it is not a real trade: explain that this means the app sends no order. | Yes |
| 7 | My Strategies, then Live Strategies | "Both strategies are followed. The server keeps checking them with no page open." | Yes |
| 8 | Strategies > Adjustments (playbooks) | "The rules and limits are settings the trader can change." | No |
| 9 | Positions > Paper > Stops: set a stop on one leg of the paper strategy (not the held one) | "For a paper strategy, the trader can set a stop for a paper exit. It places no order." | Yes |
| 10 | Positions > Adjustment opportunities, or Alerts > Active | "When a rule is met, it appears here." Film only if a rule has really been met. It cannot be forced on live prices. | Yes |
| 11 | Review adjustment > Compare | "Possible approaches side by side, including exit. Highlighted cells show which leads on each line. The app picks no overall approach." | Yes |
| 12 | Open in builder and prepare basket > Review and add > Confirm | "The trader acts at their broker, then records the change here. The app prices a recorded exit at its own live price." | Yes |
| 13 | Exit all > Completed Strategies | "The strategy is closed and kept in history." | Yes |
| 14 | Close on My Strategies | "In development: one user, no public link yet, no order placing." | No |

---

## A6. API endpoints required

Taken from the code (`backend/ofo/broker/kite_endpoints.py` and its callers). No call places, changes or cancels an order.

**Used by the product today**

| Endpoint | Why it is needed | How often |
|---|---|---|
| POST `/session/token` | Log in | Once per login |
| GET `/instruments` | Today's contract list | At start, then every 60 min, 08:35 to 15:45 IST on weekdays; retry every 3 min after a failure |
| GET `/user/profile` | Show the masked client id in Settings | On screen visit; at most once per 30 s |
| GET `/user/margins` | Available funds, for margin figures | On demand; screen reads at most once per 30 s |
| POST `/margins/basket` | Margin of a strategy's legs (read only) | On outcome and adjustment checks, and the background loss alarm |
| GET `/portfolio/positions` | Positions screen | Every 45 s while connected, and on screen visit |
| GET `/orders` | Order book, read together with positions | Every 45 s while connected, and on screen visit |
| GET `/quote` | Index spot when the feed has no tick; India VIX | On demand; at most 1 request a second |
| GET `/instruments/historical/{token}/day` | Expiry-day index close for paper settlement; daily candles for one market measure | Once a day after 15:45 IST (retried to 18:00); at most once a day per index |
| GET `/instruments/historical/{token}/minute` | Price history for a saved strategy's chart (a feature behind a server switch, on in a development setup); also a by-hand end-of-day script | When the user opens the chart tab |
| WebSocket `wss://ws.kite.trade` | Live prices | One connection while logged in (see A10) |

**Built but switched off today** (the order path): GET `/trades`, GET `/quote` for circuit limits, and the Kite
publisher basket page `kite.zerodha.com/connect/basket`, where the user would place orders themselves.

**Not used:** GET `/portfolio/holdings`. It is on the app's allow-list, but nothing calls it.

**Browser links only:** `kite.zerodha.com/connect/login` (login) and `/positions` (a plain link). The `/orders` link appears only in the switched-off order path.

## A8. Is use limited to Holdings, Portfolio, Positions, Order Book and Trade Book?

**No.** Holdings are not read. Positions and the order book are read. The trade book is read only in the order path,
which is switched off. The app also needs: login, user profile, funds and margins, basket margin, the contract list,
quotes, historical candles and the WebSocket (market data, see A10).

## A9. Research analyst (RA) registration

**Draft statement (a compliance call, for the owner to confirm, change or drop):**
OptionsForOptions is a decision-support tool. The user chooses the strategy and the strikes, sets or accepts the rules,
sees what could happen at each index level, and decides. The app reports when a rule is met and shows possible
approaches. It does not tell the user what to trade, it promises no return and no smaller loss, and it places no order.

**Do not send this as it stands.** Two things in the product weaken it today (notes 1 and 2): the app picks strikes
inside its adjustment approaches and starting strikes for the guided condor. Whether this counts as advice is a
question for your compliance or legal reviewer (ADR-055, open question Q211). No statement about needing, or not
needing, an RA registration is made here. Any registration you hold: state it yourself.

**Wording checks, run 23 Dec on main `76fb60e9`:** 846 tests passed. They cover the shared advice and promise-phrase
checker, the message catalogue and some labels. They do **not** scan the screen texts as a whole, and the frontend
tests were not run. A text search of the screen source found the planning lines ("not a recommendation"), "Possible
approaches ... never one best", and the "Is it safe to connect?" panel (note 12).

## A10. Market-data endpoints required

| Data | Used for | Count and frequency |
|---|---|---|
| WebSocket, full mode | Live prices for the screens and for background tracking | The set follows what is open: the screen's chosen expiry, the legs of tracked strategies and the index. Code limits: 3,000 instruments per connection, 3 connections per app key. Reconnects after 60 s of silence |
| Quote | Index spot fallback, India VIX | On demand, at most 1 request a second |
| Historical Data | Expiry close, daily candles, minute history for a strategy chart | A few requests a day, plus one set when a chart is opened (limit in code: 3 a second) |

**Measured** (test script on 8 Oct, not the product itself, finding F-32): 1,091 instruments on one connection in the
morning and 1,603 in the afternoon; NIFTY and SENSEX option chains for two expiries, the two indices and India VIX.
How many instruments the product subscribes on a normal day has **not been measured**.

## A7. Features that work today

| Feature | Screen (route) | Evidence | Standing |
|---|---|---|---|
| Iron condor from a guided path | /strategies/create-strategy, then /strategies/strategy-builder | docs/process/screen-checks-2026-11-26.md, row A01 (created paper trade 171, PASS) | Proven live 26 Nov |
| Type in a condor held at a broker | /strategy/builder, Add to Paper with "Held at my broker" | docs/process/gc-track1-run-log.md, 12 Nov 15:16; tests_app/test_held_entry.py; frontend/tests/paper-held-form.test.js | Proven live 12 Nov |
| Background tracking with no page open | /strategies/live-strategies | Run log 12 Nov 12:11 (30 minutes, 59 checks each on two condors); tests_app/test_held_tracking.py | Proven live 12 Nov on a typed-in and a paper condor. The "held" label itself came later that day |
| Rule alert inside the app | /alerts/active, /positions/adjustment-opportunities | Same run log entry (rule T-03 raised with no page open); tests_app/test_alert_routes.py | Alert record proven live 12 Nov; these two screens not named in that entry |
| Compare adjustments, then record one | Builder, Review adjustment drawer and compare view | Run log 12 Nov 15:06 (9 approaches, one recorded); frontend/tests/adjust-compare.test.js | Proven live 12 Nov; changed since |
| Paper stops and exit levels | /positions/current-positions (Paper) | screen-checks-2026-11-26.md: a crossed index level refused (A01); a leg stop set and fired (C-11). Index level firing: tests_app/test_paper_monitor.py | Leg stop proven live 26 Nov. Saving and firing an index level: built and tested, not shown live. Never fires on a held strategy (test_held_stop_ra_1128.py) |
| Payoff, max profit and loss, breakevens | Strategy Builder | tests/engine/; frontend/tests/payoff-both-curves.test.js | Built; used in the live runs above. Figures not compared with a broker in the records read |
| Option chain with live prices | /market/option-chain | demo-ready-checklist row B2 (live days 2 and 4 Nov) | Proven live on the owner's PC |

Not to be listed as features: order placing (switched off), notifications outside the app, sign-up or other users, a public link, billing.

---

## Notes for the owner

1. **ADR-055 point (1) and adjustments.** The compare view builds adjustments with strikes picked by the app (by target delta; backend/ofo/adjustment/approaches.py), and "Open in builder" fills them in. The system playbooks carry default numbers: 50% profit target, 50% of maximum loss stop line, 2 adjustments, an entry guide of 0.15 to 0.20 delta with wings 200 to 400 points out. ADR-055 (1) says no platform-picked strikes, stop-losses, targets or adjustment instructions presented as the platform's view. The screen says the app picks no overall approach, but it does pick the strikes inside each approach and highlights leaders ("Leads on N of M"). I read this as a real tension. It needs your compliance call before Zerodha sees it.
2. **Starting strikes.** The guided iron condor card arrives with strikes already set (short legs 2 steps from at-the-money, wings 2 steps further; strategy/catalogue.yaml), with max profit and loss. This path is not behind the held "platform_strikes" switch.
3. **Held switches are on in a development setup.** ofo_app/held_switches.py turns every held feature ON when APP_ENV is development or test (ready-made shapes, probability of profit, chart history, events and others). I did not check the PC's setting. Check before recording.
4. **A held position cannot be recorded faithfully.** Exit prices are set by the server (routes/paper.py, _server_exit_prices); the user cannot type the broker's fill. Recording is also refused outside market hours. This is the weakest point of the "tracks your real condor" story.
5. **Wording on screen.** The held entry dialog is titled and worded as paper ("This is not a real trade. Paper orders use no real money.") although the position is real. A reviewer can find this confusing.
6. **Vision says more than is built:** execution through Zerodha (off); public SaaS (one user, one PC); trial and paid plan (billing pages are text only, and held by ADR-055 (2)); broker order pages (placeholders); several menu pages not built. The vision says Zerodha only; ADR-290 now says a held condor from any broker. Tell Zerodha the same story in both places.
7. **Zerodha's condition.** F-31 records "permissions are granted only for production-ready platforms". By these drafts the product is not in production. Also F-31's A9 (RA registration) is touched by note 1.
8. **Calendar.** backend/ofo/market_calendar.json holds 2026 dates only. From 1 Jan 2027 every day reads as closed (issue 686). A demo call after that date fails until this is loaded.
9. **Known screen failures.** The 29 Nov PC checks (on branch `claude/pc-results-1216`, not on main) record two FAILs (a repeated "paused" sentence; an old stop sentence on a moved leg). I did not check whether later commits fix them.
10. **Freshness.** Most live proofs are from 12-26 Nov. Do one full dry run of the video script on the current build before recording.
11. **Checklist wording is partly out of date.** Row A1's proof names the Kite basket and Execute, which ADR-290 removed. Row A4 asks for one recording with no cut, but this script has separate scenes. Record it in one take to meet the row, or change the row in your words.

12. **The "Is it safe to connect?" panel** (Settings > Broker & Market Data) says the app prepares orders that you confirm on Zerodha's page. That is switched off today. Its title also uses "safe", a word ADR-003 bans in platform messages, although REQ-015 asks for this exact title. Fix both before Zerodha sees the screen.

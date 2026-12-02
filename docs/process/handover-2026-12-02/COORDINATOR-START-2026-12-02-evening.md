# Coordinator start file, written Wed 2 Dec 2026 17:2x IST after the first live paper test day

Read this instead of the long history. Times are IST. Build under test: `integration/weekend-r3-1129` at `ebfb207b8`
(frozen, paper only). Database 0064, no change today. Everything below is pushed on `fix/ic-live-test-1123`.

## 1. Role and the owner's standing orders (unchanged unless marked NEW)

* Coordinator = test manager and release manager. Ask, split, route, verify, report; helpers do the work
  (Haiku mechanical, Sonnet building/tests/browser, Opus only Tier A money reviews).
* NEW (owner, 2 Dec, in `docs/process/standing-direction.md` change log): do not ask the owner things a test manager
  decides. Decide test-day and process calls yourself, keep him informed. STILL HIS: any real order and ADR-281, any
  spend, breaking the frozen build or the no-database-change rule on a market day, a new lane or build work, a change
  to product behaviour (decision row), closing or merging issues.
* NEW (owner, 2 Dec): testing never stops; a blocked row is recorded with the reason and the next row starts at once.
* NEW (owner, 2 Dec): the PC session may stop ANY other session or program for memory during market hours. Never:
  the database service, the app under test (except a test row's planned stop), system processes, its own session.
* NEW (owner, 2 Dec): push findings in batches (about hourly), not per finding; never report a green CI to the owner.
* Paper only. ADR-281 stays. No "Fixes #N" unless the whole issue is done. Issue 876 stays open.
* Advisor tone: lead with the bad news; tag confidence; plain words; one question at a time only for his decisions,
  recommendation first, with a "Spec basis:" line.
* Every report starts with the money burn-down (confirmed / suspected / proven).

## 2. Where everything is

| What | Where |
|---|---|
| Test register (86 rows, the day's script) | `docs/process/handover-2026-11-29/TEST-REGISTER-2026-12-02.md` |
| Every finding of the day, with times and words, plus the end-of-day fix list and Thursday list | `docs/process/handover-2026-11-29/AFTER-MONDAY-2026-11-29.md`, section "Live day Wed 2 Dec 2026" to the end |
| Status page source (90 rows with planned/tested time, result, evidence, next action, partial reason) | `docs/process/handover-2026-12-02/status-page/` (`index.html` + `data.json` + `meta.json`) |
| The published status page | the owner's claude.ai artifact titled "Live Test Day Status" (find it with the Artifact tool, action list; do not write its link in the repo). Republish from the files above with `url` = that artifact after reading it first |
| PC start message template (detached app start, rules, order) | `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md` |
| Raw PC results | PR 722 comments of 2 Dec (`gh api "repos/abhayla/OptionsForOptions2/issues/722/comments?since=2026-12-02T03:30:00Z"`); PC-local files under the PC's scratch ofo-logs folder |
| Process wastes of the day | `docs/process/friction-log.md`, rows dated 2026-12-02 (status `new`) |
| Owner's delegation | `docs/process/standing-direction.md`, last change-log line |

## 3. What was done today (2 Dec)

* 09:11 pre-market message; PC was blocked on an owner question; owner cleared the PC session 09:24, switched it to
  Sonnet; fresh start message sent.
* 09:36 the 86-row test register was built (helper) and sent; 4 paper trades opened through the screens (227, 228,
  229, 230) plus scratch 231. Owner's choices: two paper trades, caution not fix on the no-answer wording.
* Live tests ran 09:35 to 15:28; outage about 11:53 to 12:57 (the app stack died with the PC session; restarted
  detached and proved); frozen-price read 15:31 to 15:36; close-out of partial rows 15:37 to 16:00; PC final tally 16:08.
* Final (status page, 90 rows): PASS 15, FAIL 6, PARTIAL 36, NOT POSSIBLE 19, NOT RUNNABLE 8, NOT RUN 4, other 2.
  Money: 2 confirmed failures, 1 suspected; 7 money rows passed.
* Issue 876 got three evidence comments (one claim withdrawn and corrected on the issue the same morning).

## 4. Results that matter

Confirmed money failures:
1. Add to Paper with no answer says "Nothing was changed and no order was placed" while the order WAS stored
   (4 of 4 presses). Breaks ADR-330 (74) and ADR-016/017.
2. TR-074: a percent stop and a rupee stop save together; the rupee silently wins (percent shown 26.12); typing a
   rupee stop empties the percent box.

Suspected money: TR-051, screens say "active" for about 2 minutes after the worker dies.

Server under load (likely one cause, high on the list): API memory 192 MB to 1,395 MB in 2.5 h; plan watch 18-22 s
and "Could not load the rules in force" about 90 s at 15:10; "answered as not live" 260 times in a live market
(TR-049); /health 2.5-4.5 s after the close. Plan watch queries grow with trade count (24 to 57).

Cleared: P&L agrees to the paisa on every surface that shows it, with frozen prices (TR-025, TR-065); adjustment limit
holds at the server (TR-039 screen-only); a plan stop fires by itself with pop-up, bell and Active row (n=1);
two tabs send one exit request (TR-010).

Issue 876 lead: the worker raises no alert when an alert for the same rule is already open
("loss rule true, nothing alerted: ... alert_already_open"). The 27 Nov shape (rupee stop crossing on a trade older
than its plan) was set up on 230 but never crossed.

Withdrawn today (were wrong): "876 reproduced" (one early read), "alerts stay Active after close" (transient),
"210 draft listed active" (draft with orders = Running), "P&L differs across screens" (moving prices), "194 missing
from Positions" (card at the bottom).

## 5. State at hand-over

* PC session OFO2-PC (session_01QaT8YGvTk8cS2G7qtuoCeb), Sonnet, about 265,000 of 400,000 tokens: CLEAR IT before the
  next run and send a fresh start from the template.
* PC app stack running DETACHED (API, feed, worker, Redis); the feed needs FEED_MODE, REDIS_URL, LIVE_MARKET,
  DB_POOL_SIZE that are in no .env (copy from the running process or the dev runner).
* Open paper trades: 194 (one leg, no plan, unwatched), 228, 230 (60 lots, plan saved 15:09), 231 (scratch, renamed
  H1202-SCR3). Paper only; leave them unless a row needs them.
* PR 722: this session watched it for comments. A new session must call subscribe_pr_activity again.
* No lane is open. No code changed. Nothing is owed by the PC.

## 6. Plan for the next session (this evening, after a few hours; market CLOSED)

Step 0 (5 min): read this file, `git fetch origin fix/ic-live-test-1123`, `get_session` on the PC, find the status
artifact by title, subscribe to PR 722.

Step 1, needs the owner's word (ask ONE question, recommendation first): start fixes now, in this order:
  a. the no-answer wording (money 1), b. the stop conflict (money 2), c. the API slowdown and memory growth,
  d. the 2-minute false "active" (TR-051). Recommendation: yes to a, b, c as one fix lane each through the normal
  delivery loop, on a fresh branch from the frozen build, each with a failing test first and an Opus money review;
  d after them. Not deployed to the PC until the owner says so; nothing touches the frozen build on a market day.
  Spec basis: ADR-016/017/019, ADR-330 (74), ADR-008, ADR-189 (delivery).

Step 2, needs no new approval (read-only investigation, coordinator's call): issue 876 check on the PC: did strategy
207 have an OPEN alert for the same rule at 13:28 on 27 Nov (alerts table, read only)? Post the answer on 876.

Step 3, prepare the next live day (coordinator's call, docs only):
  * Test-data setup list to run first next market morning: one monthly trade, one leg with a stop, one adjustment
    idea left to lapse, a fresh draft for delete timing, a trade older than its plan for the 876 shape.
  * Apply `.claude/rules/project/cloud-first-testing.md` (T1 to T7), which today's register did NOT do: class every
    remaining step CLOUD or PC ONLY with a one-phrase reason. Wording, dialogs, counts, closed-market behaviour and
    refusals are CLOUD and are proven in a cloud browser before the PC round (a cloud test lane needs the owner's word;
    ask it together with Step 1). The PC round is the PC ONLY list plus at most ten cloud-proven cross-checks.
  * The register for the next live day = the PC ONLY part of the 36 PARTIAL rows' remaining live steps + the 4 NOT RUN + the 876 shape,
    money first; reuse the status-page files, reset the actual/result columns.
  * PC start from the template; app started detached FIRST; a background timer instead of waiting turns; PC
    get_session every 30 minutes from the coordinator with its own background timer.

Step 4, at the end of the session: run the `improve` skill on the 2 Dec friction rows (seven rows) and give the owner
the ranked recommendations.

## 7. Next live market day (Thursday 3 Dec, from 09:15) unless the owner says otherwise

* 08:30 PC: app detached and verified (two reads), memory 4 GB, register delivered.
* 09:15 to 10:00: test-data setup, then money rows first (the no-answer wording and stop conflict are re-checked only
  if a fix has been deployed with the owner's word; otherwise they stay recorded FAIL).
* All day: the 36 partial rows' live steps, the 876 shape, Option Chain "connecting" re-check live, TR-010 greyed half.
* 15:30: frozen-price read again if trades are open; 15:45 close-out; final tally; status page refreshed every
  PC report.

## 8. Lessons from today (all in the friction log)

1. A test register from every source is step 1 of a test day, before the open.
2. Start the app stack detached or as a service, never inside a Claude session.
3. Never end a turn to wait for a clock time; use a background timer (both sessions).
4. Read get_session on the PC every 30 minutes, not only on PR events.
5. Two reads a minute apart before any alert or money claim; one read is "suspected".
6. Push findings in batches; do not echo CI.
7. Read the clock in the same command that writes a time (the coordinator's times ran ahead twice today).

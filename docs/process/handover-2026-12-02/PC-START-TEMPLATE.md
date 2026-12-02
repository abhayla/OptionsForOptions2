PC START v2, Wed 2 Dec 2026 afternoon (fresh session after a context clear). From the coordinator session "OFO2-Cloud" (session_01QaT8YHmr7R73Wovt3RR8zP). The owner's word for today carries over: paper only; the coordinator's messages carry his word, including stopping the API or feed briefly for test rows; memory approval: you may stop any non-essential program, never the database service, the app under test (except as a test row says), system processes or your own session.

Read first:
  git fetch origin fix/ic-live-test-1123
  git show FETCH_HEAD:docs/process/handover-2026-11-29/TEST-REGISTER-2026-12-02.md   (the 86-row script)
  git show FETCH_HEAD:docs/process/handover-2026-11-29/AFTER-MONDAY-2026-11-29.md     (section "Live day Wed 2 Dec 2026": what is already found)
  PR 722 comments of today (gh api repos/abhayla/OptionsForOptions2/issues/722/comments?since=2026-12-02T03:30:00Z): your own earlier results, last "Register progress 11:55" and "APP DOWN 12:56" and "RESTARTED".

State: build ebfb207b8; database 0064, no change. The app stack must run DETACHED (Start-Process, own log files, python -u), never as a child of this session; check it is alive before any row. Open paper trades: 228 (strangle, plan stop already fired) and 230 ("H1202-LOT", 60 lots BUY NIFTY 8 Dec 25950 CE, no plan). KEEP BOTH OPEN until 15:45. 227 and 229 are closed.

Rows already done this morning (do not redo): see the 11:55 table and earlier comments; the coordinator's status page has the full list.

Afternoon order:
1. 13:30-14:00: TR-020, TR-021, TR-022, TR-076 (stop the API or the feed as each row says, 2 minutes or less, never the database; restart detached; wait one minute; confirm the worker lists 228 again).
2. Then the register rows still "not run", money rows first, then live-market rows, then the rest. Released earlier: TR-067, 074, 082 on a NEW scratch draft only.
3. 15:30-15:45: frozen-price read: all six P&L surfaces for 228 and 230 (Home, Positions, builder, P&L Table, My Strategies, strategy page) and the Home total vs Positions total, once each, with times.
Rules: two reads a minute apart before any alert or money claim; evidence = row, time, exact screen words, counts; progress comment "Register progress HH:MM" every 30 minutes; a money FAIL in its own comment "MONEY FAIL TR-nnn". No code, no pull, no push, no database edit. If memory is under 3 GB after freeing what you may, or the app stops: one comment, wait for the coordinator.
Finish 15:45: "Live day 2 Dec DONE" with counts and the IDs of every non-pass. Reply to the coordinator by send_message with one line when you have started.

# Test-day plan: Wednesday 2 Dec 2026 (live market, paper only, build ebfb207b8)

Spec basis: process only. Rules applied: `.claude/rules/project/cloud-first-testing.md` (T1 to T7) and steps 2 to 4 of the
`run-live-market-test-day` draft skill. No product decision is made here. Business call: none in this plan, but
three open owner questions are listed in section 5 and stay with the owner.

Source: `TEST-REGISTER-2026-12-02.md` (86 rows). Classed copy with the checker's PASS: `register-copy.md.classed.md`
in this folder. The original register was not edited.

## 1. Result of the classing

| Class | Rows | Count |
|---|---|---|
| CLOUD (cloud browser or cloud test) | TR-024, 026, 029, 030, 031, 036, 037, 038, 039, 040, 041, 042, 043, 044, 045, 047, 048, 053, 058, 063, 064, 066, 067, 071, 074, 075, 076, 077, 079, 080, 081, 082, 083, 084, 085, 086 | 36 |
| PC ONLY | the other 50 rows (list in section 2) | 50 |

Checker result: `rows 86: CLOUD 36, PC ONLY 50, no class 0, PC ONLY without reason 0` and `PASS`.

Not runnable today (keep their class, stay off the PC list):
- TR-012 (real Execute; order placing off under ADR-281), TR-018 and TR-019 (hold-back relay not built), TR-023 (fix not in build; D-TG-2 known FAIL, owner chose not to fix), TR-034 (no leg expires today), TR-072 (fix not in build), TR-036 (sends order requests; order placing off), TR-071 (fix not in build; known FAIL).

Runnable on the PC if the round runs: 44 PC ONLY rows (50 minus the six PC ONLY not-runnable rows TR-012, 018, 019, 023, 034, 072).
Runnable in the cloud: 34 CLOUD rows (36 minus TR-036 and TR-071).

## 2. Which rows need the PC

Reason groups (row ids):
- Live feed or live market prices (the cloud cannot make a real tick): TR-001, 002, 003, 004, 005, 006, 007, 008, 009, 010,
  011, 017, 020, 021, 022, 025, 028, 032, 046, 049, 050, 055, 056, 057, 059, 061, 065. (Also TR-018, 019, 023 but not runnable.)
- Broker session or owner's real position or Kite login: TR-013, 014, 015, 060.
- Owner's real rows or real database (the cloud cannot see the owner's data): TR-016, 027 (freeze-count query on the owner's DB),
  033, 035, 062, 070, 073. TR-027 needs the freeze-count query first.
- Owner's machine, worker restart, memory, disk, load time, DB link speed: TR-051, 052 (nine running trades on the live feed),
  054 (owner's DB link speed and second tester), 068, 069.
- Cloud browser cannot narrow the window (#853): TR-078.

Ambiguous rows (classed by the part that needs the PC; the cloud part is listed so the desk can split them before the round):
- TR-016 (cloud can prove the contract-list refusal step 7; steps 3 and 5 need the owner's trades).
- TR-059 (the closed-market half is already PASS; the live half needs the feed).
- TR-065 and TR-046 (the Fired or live state needs a live tick).
- TR-083 (date formatter is cloud; the disconnect banner half needs the feed stopped).
- TR-029 is CLOUD only if a seeded adjusted trade is used; if the owner's real trade is required it moves to PC.

## 3. Settled before the round starts (desk work, no PC)

1. Build and database: confirm commit ebfb207b8 and migration 0064 with the cloud check, then send that to the PC (TR-068 is
   the PC's own check; the desk checks the register's commit).
2. Resolve every UNKNOWN "In build" value at the desk with `git merge-base --is-ancestor` or `git branch --contains`:
   TR-001, 017, 018, 019, 025 (fix/pnl-totals-1127 is not an ancestor; find which commit carries Lane L), 028, 076 (fix
   commit not found; #724 is a deferred issue). A row with no commit is not sent to the PC as "fixed".
3. Walk all 34 runnable CLOUD rows once in a cloud browser against the build; correct plan faults (wrong control, address,
   or a record that does not exist) before the PC sees the plan (T5).
4. Known FAILs the owner has not fixed stay off the PC: D-TG-2 (TR-023), the one-sentence paused fix (TR-071), the
   after-restart "not listed" wording (TR-072). They are not re-run on the day unless the owner asks.
5. Open owner questions are recorded in the rows, not judged by the PC or the desk (section 5).
6. Write the PC start message for a fresh PC session from `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md`
   with the build, DB revision, rows already done, open paper trades to keep, order of the day, and the coordinator
   session name.
7. Start the stack detached from the PC session, with `python -u` and log files for each process (skill step 6). Check each
   process's parent id on the PC before row 1 (skill step 8).

## 4. The PC round

Composition: the 44 runnable PC ONLY rows, in register order (money-path rows first), plus a cross-check sample of at most
ten CLOUD rows that were proven in the cloud before the round (T4). The ten sample rows, chosen because they touch the
same screens as the PC rows:

TR-024, TR-026, TR-031, TR-037, TR-038, TR-053, TR-058, TR-063, TR-074, TR-076.

Total on the PC: 44 + 10 = 54 checks. A sample row that fails is a fault of the cloud method: find its root cause the same
day (T4). Rules on the PC (T6): one browser window, one helper at a time, close tabs after each check, stop below 3 GB
free, never run the full push check there.

Stop rule: the round stops at the first failed proof of the build (skill step 7), not at a row failure.

Money-path rows in the PC round (first): TR-001 to TR-011, TR-013 to TR-016, TR-027, TR-033 is a closed-row check (PC) and runs
after the open rows.

Close: the PC posts `Live day 2026-12-02 DONE` with counts per result and proof level, and the ids of every row not a
pass (skill step 15).

## 5. Left out, and why

- Not runnable today (6 PC ONLY): TR-012, TR-018, TR-019, TR-023, TR-034, TR-072.
- Not runnable today (2 CLOUD): TR-036, TR-071.
- CLOUD rows not on the PC (24 of the 34 runnable): proven in the cloud before the round; not repeated on the PC (T2).
  They are TR-029, 030, 039, 040, 041, 042, 043, 044, 045, 047, 048, 064, 066, 067, 075, 077,
  079, 080, 081, 082, 083, 084, 085, 086 (24 rows). The other ten runnable CLOUD rows are the sample in section 4.
- TR-067 is conditional on the weekend result: run only if re-seen broken.

Open owner questions carried into the rows (recorded, not judged, not decided by the desk or the PC):
- Q1: the alert is marked answered at once, so after Cancel it leaves Active (TR-005).
- F3 vs D-05: ADR-330 (60) says open the dialog, D-05 says grey it (TR-021). Two conflicting requirements. Business call:
  owner. Ask once with both texts; do not pick one.
- Question 1 (TR-028 word 'Completed' vs 'Acted on'), question 4 (TR-053 'No plan' wording), question 5 (TR-037 Cancel
  clears staged exits), LR-Q18 (TR-057, no expected text).

## 6. Recommended changes to the register (not made here)

- Split the mixed rows named in section 2 into a CLOUD row and a PC ONLY row before the round (TR-016, TR-059, TR-065,
  TR-046, TR-083).
- Give TR-080 (1536 px) a cloud viewport check; only the phone-width row (TR-078) is held to the PC because the cloud browser
  cannot narrow the window (#853).

Recommended friction-log row (not written to the repository):
`| 2026-12-01 | register classing | new | 86 rows; 6 PC ONLY rows and 2 CLOUD rows not runnable today; 3 UNKNOWN in-build values needed a git check before the round |`

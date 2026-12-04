STATUS 13:45 | item: F2 cure + owner additions (own-201 flag, new foreign sentence): Fixed, not tested (live) | second push (this commit) after full prepush | blocker: none | review: Opus FIX FIRST on round 1, finding 1 and 2 now built by owner decision; 3, 4, 5 recorded | not done: see "Not done"

# Lane F1c: Positions paper list, no second exit on a stale list

Base e2ab69bc0, branch fix/r3-positions-stale-1129. Spec basis: ADR-016 to ADR-019, ADR-330 (60), ADR-003. Finding: RESULTS-lane-z4.md, "Opus review round 2", row F2.

Core: after another tab decides an unknown exit, this tab cannot send an exit on the old list. Proof: the reviewer's sequence as a failing vitest on the base.

## Core proof (failing first)
Real case: strategy 1, leg 776, SELL 65. Sequence: (a) Exit + Confirm, server 503; (b) the other tab writes `ofo.lockDecided` with the lock's nonce, removes lock and key, storage event; (c) the list read has not landed; (d) the leg is ticked again, Exit + Confirm.

| Run | Dialog at (b) | POSTs | keys | Exit disabled |
|---|---|---|---|---|
| base e2ab69bc0 (red) | open | 2 | 2 different | false |
| base e2ab69bc0 (red) | closed | 2 | 2 different | false |
| with the cure (green) | open | 1 | 1 | true |
| with the cure (green) | closed | 1 | 1 | true |

Red run on base: `Tests  8 failed | 4 passed (12)` (log line `F1C-PROOF dialogOpen=true POSTs=2 keys=[cee1c6d6-..., 4b0a6217-...] exitDisabled=false`, same for closed). Green: `Tests  13 passed (13)`.
Note: at (b) the page already closes an open dialog and clears the ticks (`endExit('changed')`, unchanged). The hole was the user ticking again on the old row.

## The cure (frontend/src/components/strategy/PaperStrategies.vue only)
- `listStale` ref + `staleFrom`. Set in `releaseForeignDecided`, marker branch only (another tab said it DECIDED this lock); `staleFrom = readSeq + 1`.
- Cleared only in `show()`'s good-read path, when `token.seq >= staleFrom` (a read that STARTED after the release and has LANDED). A read already in flight at the release carries the old book and does not clear. An unreadable reply (`read === null`) does not clear. Time never clears it.
- One path: `ask()` returns first thing; `doExit()` returns before the not-live check. Both of the page's entry points (button, `?exit=` link via `openExitFromLink`->`ask`) pass them.
- One gate: fed to `usePaperExit` as `pending` (blocked, no sentence of its own, so a failed read still shows its own not-live sentence first). ExitButton `:blocked` also ORs `listStale` (the gate's `notLive` case would otherwise leave the button pressable). Reason shown: `PAPER_PLACED_NOT_REFRESHED_TEXT` (reused, tracking.js:47). Dialog: `:blocked` ORs `listStale`, `:error` shows the same sentence.
- No new sentence.

## Answer states of the re-read (tests/exit-stale-list-f1c-1129.test.js, real case above)
(a) landed, new quantity (leg 776 net 65 -> 130): Exit live, next Confirm = 1 more POST; (b) landed, position gone: no Exit control, 1 POST total; (c) failed: stays disabled, `paper-error-retry` shown, 1 POST total; (d) pending 10 min (fake timers): disabled, reused sentence shown, 1 POST; (e) empty list: no Exit, sentence gone; (f) two more storage events while stale: stays disabled until a read lands; (g) dialog open at the flag: Confirm off if present, closes on landed moved book, 1 POST. Attack tests: in-flight read lands with the OLD book (stays stale; only the read started after the release clears it); storage cleared with no marker (no flag, 1 POST).

## Checks
| Claim | Evidence |
|---|---|
| new test green | `npx vitest run tests/exit-stale-list-f1c-1129.test.js` -> 13 passed |
| whole vitest suite green | `npx vitest run` -> Test Files 439 passed, Tests 4450 passed |
| eslint clean | `npx eslint --max-warnings 0` on the vue file and the test -> no output |
| browser specs, both projects | previews on 4173/4175/4225, `playwright test e2e/screen-positions.spec.ts e2e/screen-builder-legs.spec.ts` (mobile-390 and desktop-1280) -> 472 passed (2.6m) |
| EXIT-17 / EXIT-17b among them | same run, 0 failed |

## Round 2 (coordinator message, owner decisions 29 Nov 12:59 and 13:02)
1. Finding 2 built: the tab's own 201 now sets `listStale` and `staleFrom = readSeq + 1` just before `refreshNow()` (same clearing rule: a read that started after, landed; failed keeps it).
2. Finding 1 built: new `PAPER_CHANGED_ELSEWHERE_TEXT` = "Another tab changed an exit; loading the positions again." (tracking.js, owner's words), shown only when the flag was set by ANOTHER tab's decision; the own-201 flag keeps `PAPER_PLACED_NOT_REFRESHED_TEXT`. One field: `staleOwn` (a foreign reason wins over an own one). The builder page is untouched. Tests expecting the old sentence: only this lane's own foreign cases changed (e2e and other tests do not expect it on Positions).
Red then green, reviewer run A1 (strategy 1, leg 776, SELL 65: own Exit + Confirm 201, re-read held, leg ticked again, Exit + Confirm): base-plus-test `F1C-OWN-PROOF POSTs=2 keys=[03da60ce-..., 8ba33763-...]`; with the fix `POSTs=1`, Exit disabled. Red run: `Tests  5 failed | 11 passed (16)`; green: `Tests  16 passed (16)`.

| Claim | Evidence |
|---|---|
| new test file green | `npx vitest run tests/exit-stale-list-f1c-1129.test.js` -> 16 passed |
| whole unit suite | `npx vitest run` -> Test Files 439 passed, Tests 4453 passed |
| eslint | `npx eslint --max-warnings 0` on vue, tracking.js, test -> clean |
| browser specs, both projects | `playwright test e2e/screen-positions.spec.ts e2e/screen-builder-legs.spec.ts` -> 472 passed (2.7m) |

Findings 3, 4 (still open: no test reaches the `doExit` guard or the dialog `:blocked`), 5 stay recorded, not built. Finding 1 and 2 above are no longer open; the "Question for the owner" on the wording is answered by the owner's words.

## Review (round 1)
Opus reviewer (read-only, ran 6 extra attack scenarios): verdict FIX FIRST. The F2 sequence itself is closed (attacks 1-12: no second POST through the foreign-decided path). Findings, none fixed in this push (1 and 3 are wording or fail-closed, 2 is outside the cure; the brief allows only blocker/money fixes inside the cure):
1. MAJOR wording (in the diff): the flag is set for ANY decision that writes a marker (stored, not_stored, changed, another tab's REFUSED), so `PAPER_PLACED_NOT_REFRESHED_TEXT` ("Placed on paper...") can show when nothing was placed, on every strategy's Exit. The brief forbids changing the sentence: see "Question for the owner". Reviewer's suggestion for a neutral one: "Another tab changed an exit; loading the positions again." (new wording, pending owner read).
2. MAJOR, same class, on base: after THIS tab's own 201 (PaperStrategies.vue ~666-672) the dialog closes, ticks clear and refreshNow runs, but `listStale` is not set; re-ticking and Exit + Confirm before that read lands sends a second exit with a new key (reviewer run A1: POSTs=2, 2 keys). Fix: set `listStale.value = true; staleFrom = readSeq + 1` just before `refreshNow()`. See "Found, not assigned".
3. MINOR fail-closed: `?exit=` while stale makes `openExitFromLink` show EXIT_NOTE "no open paper legs" and use up the parameter. Fix: the flag sentence as the fallback.
4. MINOR tests: nothing reaches the `doExit` guard or the dialog `:blocked || listStale` (only the same-strategy dialog is tested, which the release closes); (g) and (f) have conditional assertions. Missing test = reviewer's scratch A3 (dialog of ANOTHER strategy: Confirm disabled, 0 POSTs, enabled after landing, 1 POST).
5. MINOR race (reasoned): a lock written and removed before this tab's handler adopted it (or while items is still null) sets no flag; old rows stay exit-able until the next poll.
Not covered by the review: server read lag, real multi-tab timing, the builder's path.

## For the owner lane
None. The cure needed no file outside the May-edit list. (`usePaperExit.js` was not edited: `pending` already gives a blocked gate with no sentence.)

## Question for the owner
`PAPER_PLACED_NOT_REFRESHED_TEXT` ("Placed on paper. Loading the position again.") is shown on Positions beside a disabled Exit after ANOTHER tab decided the exit. On the builder it follows our own placed order; here the other tab may have stored the exit or not. It reads as if an exit was placed. Reused as decided; not changed. Review finding 1 makes it worse: it also shows when another tab's exit was refused or not stored. Does the owner want a neutral sentence for the Positions case? (Recommended: yes.)

## Found, not assigned
- PaperStrategies.vue ~666-672: the tab's own 201 path does not set `listStale` (review finding 2; a repeated partial exit in the window of one re-read; money path). Evidence: reviewer run A1, POSTs=2 with 2 keys. To file as a deferred issue; one-line fix named above.
- Review findings 3, 4, 5 above.

## Not in scope, recorded only
Review minors N1 to N4, F1 (backend, latent), F3 (a 590 classed REFUSED), the builder page, the save bar, any wording.

## Not done
- A live (market-open) run with two real browser tabs: not run here.
- Messages to the coordinator were refused (HTTP 401 / untrusted device); this STATUS line is the report.

## Model table
| task | model | minutes |
|---|---|---|
| failing test, cure, answer-state tests, specs | sonnet (this lane) | ~45 |
| review of the cure | opus (reviewer) | see Review |

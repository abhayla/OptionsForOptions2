STATUS 11:50 | item: F2 cure, Fixed, not tested (live) | next push: one push after review + prepush | blocker: none | review: PENDING (see "Review") | not done: see "Not done"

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

## Review
PENDING at the time of this STATUS line; the verdict is added before the push.

## For the owner lane
None. The cure needed no file outside the May-edit list. (`usePaperExit.js` was not edited: `pending` already gives a blocked gate with no sentence.)

## Question for the owner
`PAPER_PLACED_NOT_REFRESHED_TEXT` ("Placed on paper. Loading the position again.") is shown on Positions beside a disabled Exit after ANOTHER tab decided the exit. On the builder it follows our own placed order; here the other tab may have stored the exit or not. It reads as if an exit was placed. Reused as decided; not changed. Does the owner want a different sentence for the Positions case?

## Found, not assigned
(none yet)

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

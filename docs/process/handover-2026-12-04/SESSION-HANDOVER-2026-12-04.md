# Session handover, Fri 4 Dec 2026 (coordinator, cloud)

Step: standing direction step 4, item (10) (defects that make the tracking wrong). Market closed work; paper only;
ADR-281 stays.

## Owner's words this session
* Start question answered "Yes, both, in that order (Recommended)": fix the two 2 Dec money failures on a fresh
  branch from main, failing test first, Opus review each.
* "Log a friction row ... Do not merge to main without my word." (row in friction-log.md, 4 Dec)
* Stop conflict: "Refuse the save (Recommended)" -> ADR-330 (77). Plan sheet lines: "Clearer line 1
  (Recommended)" -> exact lines in ADR-330 (77).
* "For all the questions that's coming up, go with the recommendation until my ask is done." Scope: questions
  inside these two money fixes only, until PR 887 is merged or closed. It does NOT cover merging to main (his
  explicit word needed), deploying to the PC, any real order, spend, or new build work.

## DONE
* PR 887 (draft), branch fix/money-wording-stop-1204 at 4102bde3 (+ this note): both fixes, two Opus rounds,
  pre-push TOTAL PASS on 4102bde3. Subscribed for PR activity.
* Deferred issues from the round-2 review: #884, #885, #886.
* Friction rows 4 Dec: owner's ask-first note; a lane broke the cloud test DB.

## PENDING
* Owner's word to merge PR 887 (then: deploy to the PC only on his word; re-check TR-074 and the no-answer
  wording live).
* Next items from COORDINATOR-START-2026-12-02-evening step 1: (c) API slowdown and memory growth, (d) TR-051
  2-minute false "active". Each needs the owner's start word.
* Read-only 876 check on the PC (step 2 of that file); PC session results cfa3ebfb are still only on the PC.
* improve skill run on the friction rows (2 Dec and 4 Dec).

## Lessons
* Running DB test files one after another on the cloud ofo_test leaves catalogue rows; later files fail with
  "would drop 750 of 750 live NIFTY contracts" (also on base). Rebuild with: DROP DATABASE ofo_test, then
  scripts/orchestrator/cloud_services.sh. Never change a role password.
* Builder worktrees under .claude/worktrees make the ruff ratchet count every rule N+1 times; remove them (links
  first, plain remove) before the pre-push run.
* Pre-push needs the proxy-unset form of runbook line ~109, or the Kite egress test fails.

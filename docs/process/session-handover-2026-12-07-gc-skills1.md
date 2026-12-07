# Session handover 2026-12-07: GC-SKILLS1 (eight candidate skills, tested)

## What is bad (read this first)

- Known fault left in the improvement plan after two checking rounds: section 7 says "two failed correction rounds"
  without saying that these are rounds of independent checking of one document, not the three tune-and-score loops of
  section 3. Not corrected here because the owner ruled out a third touch; it is corrected when step 1 of the
  improvement run revises the plan.
- Six of the eight skills were DECLINED by the rule: the bar was not met (the owner then said: not declined, see the correction below). The six are `fix-bug-and-all-similar-cases`,
  `audit-unmerged-branches`, `merge-parallel-session-branches`, `write-session-handover`, `owner-decision` (a change
  to a live skill) and `coordinate-parallel-sessions` (ledger rows d6, u6, m6, h6, q6, p6). Only two met the bar:
  `diagnose-failed-github-checks` (0.9444 against 0.4683) and `run-live-market-test-day` (0.8889 against 0.627).
  The bar is: at least 0.80 with the skill and at least 0.20 above the run without it.
- Two declined drafts missed by a hair: `audit-unmerged-branches` 0.7857 and `write-session-handover` 0.7778 (bar 0.80).
  Both clearly beat the plain run; the packets say so.
- The always-loaded rules are still over the cap: 9637 bytes before this goal, 9029 after, against 8192 (837 over;
  ledger row s40). Getting under needs the owner to approve a further, larger trim of the rules (the plan's 'cut 6') or a change to the kit.
- Correction, 7 Dec 2026 (follow-up f1): PR 894 is merged (merge commit 9e4c21ac1590d1140589aac1ee463afb9e0f47b3,
  method merge, reviewed head 037a4e92c6404601a3a88297b2dc735a9bb716f0, through the GitHub API after all online checks
  were green, on the owner's words "merge 894 without the merge script"). The merge script still cannot run from a
  cloud session (issue #900), but nothing waits for the owner's PC any more.
- Correction, 7 Dec 2026: the owner answered the packets. `diagnose-failed-github-checks` and `run-live-market-test-day`
  are LIVE under `.claude/skills/` (the second loads only when named). The other six are NOT declined: "Don't decline.
  Plan and Improve those skills as they all are important and needed." The word DECLINED in the ledger rows d6, u6,
  m6, h6, q6, p6 only records that the first test missed the bar; those rows are left as they are.
- The measurement method is weak, and every verdict should be read with that in mind:
  - One run per case. The unchanged live `lanes` text scored 0.61 in round 1 and 0.39 in round 2 on the same
    coordinator cases (friction-log row dated 2026-12-07).
  - Statements drift toward the revised text: independent checks found 7 to 11 of 32 statements (`owner-decision`),
    16 of 35 (`coordinate-parallel-sessions`), 12 of 19 (`merge-parallel-session-branches`) and 6 of 17
    (`write-session-handover`) passable by following wording added after round 1.
  - Graders differ in strictness: the Haiku run of `audit-unmerged-branches` was graded strictly (0.5119) while the
    runs with the draft were graded leniently (0.7857), so the two are not on one standard (packet, ledger row u5).
  - Even the two passes are thin: `diagnose-failed-github-checks` had no unseen case (all three cases shaped the
    skill); `run-live-market-test-day` gave a 0.89 in round 2 after 0.94 in round 1, and one soft grade flips its
    gap to 0.2143.
- Nothing goes live on its own. Every packet is a recommendation; the owner decides each (answers: see the
  corrections above and the closing section of the owner-questions file).

## DONE

Ledger state when this file was written (`python scripts/process/goal_ledger_check.py docs/process/GC-SKILLS1-ledger.md`):
`LEDGER OPEN: DONE=67 DECLINED=6 N/A=7 PARKED=0 BLOCKED-OWNER=0 TODO=2 IN PROGRESS=0`. The two TODO rows are s61
(this file) and s60.

What exists, by stage (all under `docs/process/` unless stated):
- Set-up (ledger rows s01 to s05, the five preparation steps): the ledger `GC-SKILLS1-ledger.md`, its checker `scripts/process/goal_ledger_check.py` (with
  `tests/hooks/test_goal_ledger_check.py`), the checker hash in `skill-evals/GC-SKILLS1-proofs/checker.sha256`, and the
  method's first trial.
- Per skill, the nine steps of the contract (ledger rows `<letter>1` to `<letter>9`): a draft under `skill-drafts/<skill>/`, test cases, two or three rounds with and without the
  draft, a Haiku pass, a verdict, an independent check, an owner packet. Evidence is under `skill-evals/<skill>/` and
  `skill-evals/GC-SKILLS1-proofs/<row>.txt` with `<row>-verify.md` beside it.
- Trigger test: done only for `diagnose-failed-github-checks` (held-out 6 of 8 before tuning, 7 of 8 after; a rough
  hint). N/A for the other seven (manual start only, or declined at step 6).
- s40: twelve clauses moved out of the always-loaded text, each to a new home (`skill-evals/GC-SKILLS1-proofs/s40-moves.md`).
- s50: six deferred issues filed (below). s51: six kit-owned fixes listed in `harvest-candidates-2026-12-07.md`.

| skill | verdict | with draft | baseline (no draft; for q and p, the live text) | Haiku | packet |
|---|---|---|---|---|---|
| diagnose-failed-github-checks | bar MET, packet recommends approve with open eyes | 0.9444 | 0.4683 | 1.0 (one run saw answer-key lines by accident) | `skill-evals/diagnose-failed-github-checks/OWNER-PACKET.md` |
| run-live-market-test-day | bar MET, packet recommends approve as manual-start with three fixes | 0.8889 | 0.627 | 0.6825 | `skill-evals/run-live-market-test-day/OWNER-PACKET.md` |
| fix-bug-and-all-similar-cases | first test missed the bar; not declined by owner | 0.6012 | 0.4524 | 0.2857 | `skill-evals/fix-bug-and-all-similar-cases/OWNER-PACKET.md` |
| audit-unmerged-branches | first test missed the bar; not declined by owner | 0.7857 | 0.4167 | 0.5119 | `skill-evals/audit-unmerged-branches/OWNER-PACKET.md` |
| merge-parallel-session-branches | first test missed the bar; not declined by owner | 0.5317 | 0.3571 | 0.3254 | `skill-evals/merge-parallel-session-branches/OWNER-PACKET.md` |
| write-session-handover | first test missed the bar; not declined by owner | 0.7778 | 0.30 | 0.30 (one run blocked by a guard, graded 0 of 6) | `skill-evals/write-session-handover/OWNER-PACKET.md` |
| owner-decision (change to the live skill) | first test missed the bar; not declined by owner | 0.5438 | 0.4152 (live version) | 0.6057 | `skill-evals/owner-decision/OWNER-PACKET.md` |
| coordinate-parallel-sessions (split of `lanes`) | first test missed the bar; not declined by owner | 0.6857 | 0.459 (recount 0.4571; the live text) | 0.40 | `skill-evals/coordinate-parallel-sessions/OWNER-PACKET.md` |

Sources: ledger rows c6, l6, d6, u6, m6, h6, q6, p6 and the packets. The packet of `coordinate-parallel-sessions`
(row p9) passed its independent check after two failed rounds and one further one-phrase correction (owner question
Q15); ledger row p9 is DONE. The eight packets total about 75 KB.

## PENDING

- Ledger now (7 Dec 2026, after the s60 close): `LEDGER COMPLETE: DONE=69 DECLINED=6 N/A=7 PARKED=0 BLOCKED-OWNER=0 TODO=0`.
  Row s60 is DONE: PR 894 is merged and an independent verifier passed it (`s60-verify.md`, `s60.txt`).
- The six skills not yet good enough are queued for the improvement run in `skills-improve-plan-2026-12-07.md`.
  The 123 remote branches and tags: audit first, then ask the owner; nothing deleted without the owner's yes.
- Workflow scan after f1: `Workflow scan: 17 log rows unprocessed (oldest 0 days; 3 repeat by hand), 3 commit shapes
  repeated 3+ times, 0 file-name shapes repeated 3+ times, 9 drafts awaiting the owner, skills 8 of 15. Run the
  improve skill.` Skills went from 6 to 8. The "9 drafts" is a count of every folder under `skill-drafts/`, including
  the two that are now live and the two working copies `lanes` and `owner-decision`; the scan has no "went live"
  notion (a small fix to `scripts/process/workflow_scan.py` is a candidate, not done here).
- Friction-log rows dated 2026-12-07 are lines 104 to 123 of `friction-log.md`, all status `new` or as written there;
  an improve pass is still due.

## BLOCKED

- Nothing. The merge of PR 894 is done (see the corrections at the top). Kept for the record: the merge script cannot
  run from a cloud session (friction-log row 103, issue #900).

## PARKED

- Nothing. The ledger shows PARKED=0.

## NEXT

1. The improvement run for the six skills, exactly as written in `docs/process/skills-improve-plan-2026-12-07.md`
   (fix the test method first, then up to 3 tune-and-score loops, go-live verdict only from unseen cases).
2. Separately, the branch audit of the 123 remote branches and tags (report only; then ask the owner).
3. Answered (point 9): no parking after two failed rounds and no quiet third touch; ask the owner with a recommendation from researched, cited practice, no assumptions. A9 (standing): decide by own recommendation and report afterwards; ask only before removing a skill from the goal's scope, and for a stuck item.

## Owner questions (file: `docs/process/owner-questions-2026-12-07-gc-skills1.md`)

- Q1 How the pass rate is computed (the average per run, as `benchmark.json` does). Recommendation: keep.
- Q2 Exact reading of the `owner-decision` and `coordinate-parallel-sessions` bars. Recommendation: keep.
- Q3 A declined skill needs the same proof as a pass. Recommendation: keep.
- Q4 Known soft spots of the ledger checker, left open. Recommendation: no action now; harden once if ledgers return.
- Q5 A third one-sentence correction to the first test-case step of `diagnose-failed-github-checks` and to the kit-fix list. Answered by the owner on 7 Dec: no third touch; see NEXT item 3.
- Q6 The trigger test was started by the main session after a helper was refused. Recommendation: accept.
- Q7 The trigger test needs other settings and more calls than assumed. Recommendation: accept for this run.
- Q8 "Without the skill" may use today's rules but not later records. Recommendation: keep.
- Q9 The validator rejects the manual-only line the contract requires. Recommendation: keep the line.
- Q10 One short call ran on Opus by mistake. Disclosure only.
- Q11 Frozen copies for the runs of `fix-bug-and-all-similar-cases`, and a small third touch on its cases.
  Answered by the owner on 7 Dec: no third touch; see NEXT item 3.
- Q12 The remote still holds 123 branches and archive tags. Recommendation: decide separately on cleaning up.
- Q13 The drafts check and two changes to live skills; should the coordinator skill load by itself? Decide when
  reading packets 7 and 8.
- Q14 A safety guard stopped one Haiku run. Nothing to decide.
- Q15 Three packets (`audit-unmerged-branches`, `owner-decision`, `coordinate-parallel-sessions`) took more than two rounds. Answered by the owner on 7 Dec: no third touch; see NEXT item 3.
- Q16 Keep only the owner-away part of `owner-decision`? Answered by A3: not declined; goes into the improvement run.
- Q17 PR 894 waits for your PC. Answered: merged, A8.

## What was filed (from `skill-evals/GC-SKILLS1-proofs/s50-issues.md`)

- #895 Add a stop check that blocks ending a turn with a background run pending.
- #896 Add one fast pre-check script to run before the first push.
- #897 Add an automatic clock stamp so stated times come from the clock.
- #898 Add a branches-against-main audit that prints at session start.
- #899 Add a coordinator sweep script for fetch, live-lane and timer checks.
- #900 Add a gh api fallback to merge.py and land.py for cloud sessions.

All six are labelled deferred and staged as `all`. `gh issue create` was refused in the cloud session (HTTP 403), so they
were filed through the REST route.

## Usage against the caps (`skill-evals/GC-SKILLS1-proofs/usage.md`)

- Helper runs: about 385 of 500 (the main session counted 381 transcripts on disk at 05:12 IST and about 4 more were
  running or still to come).
- Trigger-test calls: 254 of 800, unchanged by the last stages, plus 2 load-when-named calls (for `merge-parallel-session-branches` and `coordinate-parallel-sessions`) counted apart.
- Always-loaded text: 9637 bytes before, 9029 after, cap 8192.

## Lessons for the next goal contract

- Give every run a frozen copy of the project from the start (no later history, no answer keys).
- Run several times per case; one run per case is too noisy to decide by.
- Fix the test statements before any revision and never touch them afterwards.
- Use one grader standard for all runs, with and without the draft, and for Haiku.
- Push once per batch, not once per row; run the full pre-push check once per batch.
- The in-flight checker guard should block only paths a checker reads, not every git write.

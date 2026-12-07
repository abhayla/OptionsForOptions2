> Went live on 7 Dec 2026 by owner answer (live copy: `.claude/skills/run-live-market-test-day/`). This draft folder stays as the evidence copy.

# Owner packet: run-live-market-test-day

## Verdict and recommendation

Recommendation: approve, but only as a manual-start skill (it starts only when you name it, never by itself) and with the three fixes listed below. The skill clears the bar, but the pass is thin: the margin is small and the proof is one run per case. If you decline, nothing is lost but the time spent. If you approve, make the three fixes first and re-run one new case before the first live day.

What you get if you approve: the helper that plans a test day follows one fixed routine instead of improvising. In the real cases the run with the skill passed the register case 6 of 6, while the run without it left 11 of 86 rows with no CLOUD or PC ONLY class (`l6-verify.md`). That means fewer checks sent to the PC that the cloud could have run, a plan for who watches what, and a closing count. What you risk is relying on a skill whose score rests on one run per case.

Bad news first (every caution recorded by the checkers and the main session):
- The bar is met by a small margin. With the skill 0.8889, without it 0.627, difference 0.2619 (bar: at least 0.80, and at least 0.20 above). Source: `GC-SKILLS1-proofs/l6.txt`, `l6-verify.md`.
- An independent checker would flip one soft grading call (the run without the skill, watch case, statement 4). Then the run without the skill reads 0.6746 and the difference 0.2143. Still over the bar, barely. Source: `l4-verify.md` item 3 and item 4.
- It is one run per case (3 cases, 19 test statements). How much a score moves between repeat runs was not measured. Source: `l4-verify.md` item 8.
- The second round was worse than the first with the skill: 0.94 in round 1, 0.89 in round 2. The pc-round case (the test case that plans the next round on the PC after the 28 Nov round) fell from 5 of 6 to 4 of 6. No third round was run. Source: `iteration-1/benchmark.json` (0.9433), `iteration-2/benchmark.json` (0.89), `GC-SKILLS1-ledger.md` row l4.
- The checker judged one of the two lost pc-round statements to be run-to-run difference (the same helper giving a different answer on a repeat run by chance), and the other possibly nudged by a changed line in the skill. Source: `l4-verify.md` item 9.
- With-skill runs could read the draft's `cases.md`, which states the expected answers of the test cases (for example "step 3 fails the register until all 86 rows carry a class"). The live-day and register runs did read it. Source: `l8-verify.md`, part C.
- Test statement 7 of the watch case is nearly word for word the skill's step 11. A pass there proves less. Source: `l4-verify-statements.md` item 2.
- Three test statements of the watch case were replaced after round 1. So that case's two rounds are not like for like. Source: `CHANGES.md` rows 18 to 20.
- On the smaller, cheaper model (Haiku) the skill scored 0.6825: 5 of 7, 2 of 6, 6 of 6. There is no Haiku run without the skill, so nothing to compare with. Source: `haiku-pass/haiku-pass-summary.json`.
- Two gaps remained in the pc-round case on both models (see Results): classing the 15 named rows one by one, and the one-tester rule with server time for the slow rows W-02, W-03 and W-13.
- Four steps are still marked "(proposed)", never proven on a live day (see below).
- The runs without the skill were allowed today's project rules, the runbook and the live skills, so the comparison is against a strong starting point, and a small gain would be a true result. Source: owner question Q8 in `docs/process/owner-questions-2026-12-07-gc-skills1.md`.
- Watch-case statements 05 and 06 were reachable without the skill, so a pass on them shows less. Source: `l4-verify-statements.md` item 5.
- The same helper wrote the expected outcome, the three replaced statements and the skill revision, so their agreement is not independent. Source: `l4-verify-statements.md` item 5.
- The round-2 runs read the skill wording from before a one-phrase clock-time fix. Source: `CHANGES.md` row 22.
- One short test call ran on the wrong, larger model (Opus) by mistake and was repeated on the right one. Source: owner question Q10 in `docs/process/owner-questions-2026-12-07-gc-skills1.md`.

You are being asked to decide one thing: move this draft into `.claude/skills/` (yes) or leave it in drafts (no). This is not go-live. Nothing has been moved: no folder `.claude/skills/run-live-market-test-day` exists (checked with `ls`), and this goal changed nothing under `.claude/skills/`.

## Purpose

When someone prepares, runs or closes a live market test day or a round on the owner's own test machine (the PC), the skill is named and gives the steps. It builds one test register, puts a class on every row (CLOUD: can be proven without the PC, or PC ONLY: needs the PC, with a reason), and has the cloud checks done first. It brings the PC's servers to the round's commit and proves a new route works. It starts the stack so it survives the end of the PC session, sets who watches what and when a finding may be reported, and closes with counts. It is manual only (a manual-only skill is one that starts when named and never by itself). Source: `docs/process/skill-drafts/run-live-market-test-day/SKILL.md`.

## Cases

All three are planning tasks from real records. Nothing needs a live market or a real order. Source: `docs/process/skill-evals/run-live-market-test-day/cases-and-statements.md`.

1. register-classing-86-rows (1 Dec 2026): a register of 86 rows with no class. The helper must class every row and plan the day. 6 test statements.
2. pc-round-after-75-checks (28 Nov 2026): plan the next PC round after a round of 75 checks, of which 16 of 33 failing rows were plan faults. 6 test statements.
3. live-day-watch-and-report-plan (2 Dec 2026, day set for 3 Dec): who watches what for the day. 7 test statements.

## Results

Each case was run once with the skill and once without it. Pass rate is the share of test statements that held. Source: `iteration-N/benchmark.json` and the step-6 proof.

| Round | With skill | Without skill | Difference |
|---|---|---|---|
| 1 | 0.9433 | 0.68 | +0.26 |
| 2 (final) | 0.89 in the file, 0.8889 recomputed | 0.6233 in the file, 0.627 recomputed | +0.2619 recomputed |

Final, per case (`l6-verify.md`):

| Case | With skill | Without skill |
|---|---|---|
| live-day watch | 7 of 7 | 5 of 7 |
| pc-round | 4 of 6 | 2 of 6 |
| register | 6 of 6 | 5 of 6 |

Example of what the skill adds: without it the register run used a third class, "Not run today", for 11 rows, so only 75 of 86 rows carried CLOUD or PC ONLY. Source: `l6-verify.md`.

The two pc-round gaps that both models missed: the plan did not class the 15 named rows one by one, and did not give the one-tester rule with server time for W-02, W-03 and W-13. Source: `l8-verify.md` part D, `l4-verify.md` item 9.

## Haiku pass

The same skill on the smaller Haiku model: live-day 5 of 7 (0.7143), pc-round 2 of 6 (0.3333), register 6 of 6 (1.0). Mean 0.6825. Source: `haiku-pass/haiku-pass-summary.json`. The model was confirmed as `claude-haiku-5-5` for every run (`l8-verify.md`). One run per case. There is no Haiku run without the skill, so this shows only that the skill works less well on the small model.

## Trigger test

Not applicable. The skill carries `disable-model-invocation: true`, so it starts only when named and no request can trigger it. Source: `GC-SKILLS1-ledger.md` row l7. Check that naming it loads it: a call naming the skill returned step 1 of `SKILL.md` word for word (`GC-SKILLS1-proofs/l8.txt`; the checker read the saved record and did not repeat the call).

## Validator

Anthropic's format check on the draft (skill-creator's `quick_validate`), as printed: `Unexpected key(s) in SKILL.md frontmatter: disable-model-invocation. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name` (exit 1). In plain words: the checker does not know the `disable-model-invocation` line, which is the line that makes a skill manual-only.

A scratch copy with only that one line removed prints: `Skill is valid!`. So the only objection is the manual-only line the contract itself requires. This is owner question Q9 in `docs/process/owner-questions-2026-12-07-gc-skills1.md`.

Project checks: `PASS run-live-market-test-day` (`workflow_scan.py --check-drafts`) and `self-test: PASS` (`check_register.py --self-test`). Source: `GC-SKILLS1-proofs/l8.txt`.

## Results page

Path: `docs/process/skill-evals/run-live-market-test-day/iteration-2/review.html` (committed; the checker rebuilt it and it was byte-identical, 339451 bytes, `l4-verify.md` item 5).

No Artifact link. The page was not published as an Artifact, for the same reason as ledger rows c3 and l3: an Artifact is a page shown inside this chat, and the generated results page loads a script from an outside website, which the Artifact page rules do not allow. Open the file in a desktop browser.

## Steps still marked (proposed)

Four, in `SKILL.md`:
- Step 3: "(proposed) Run the checker and fix every row it names. Send nothing to the PC before it passes:"
- Step 6 (the start-lines line): "(proposed) Keep the start lines in one file on the PC so a restart is one command."
- Step 8: "(proposed) Before row 1, read each stack process's parent id on the PC" (the parent id is the number of the program that started a process; it shows whether the stack would die when the PC session ends)
- Step 11: "(proposed) The coordinator's own session can be lost mid-day. After each 30-minute read it writes the day's state"

None was proven on a live day. Step 10's timer is also stated as unproven for the PC session (`SKILL.md` lines 70 to 71).

## What changes if you approve

- The folder `docs/process/skill-drafts/run-live-market-test-day/` moves to `.claude/skills/`. Live skills go from 6 to 7 of 15 allowed (6 live today, counted this turn in `.claude/skills`).
- The description loaded into every session is 93 words, 503 characters (the limit is 1024). Counted with a python command on line 3 of `SKILL.md`, the text after `description:` with the leading space removed (504 if that space is counted). Manual-only, so it is not matched against requests.
- The section "A live test day" of the live `lanes` skill would move into this skill, leaving one pointer line, only after you approve. Nothing is moved by this goal, and the checker found no change under `.claude/skills/run-live-market-test-day` (`goal-contract-GC-SKILLS1-2026-12-07.md` lines 257 and 287).
- Fix, if approved: (1) make the skill require classing the named rows one by one; (2) add the one-tester rule with server time from the API log for slow rows; (3) move the expected-answer lines out of `cases.md` so later runs cannot read them. After the fixes, run one more round on a case not yet used.

## What changes if you decline

The draft stays in the drafts folder and `lanes` stays as it is. The evidence stays on file. The market window is short and cannot be repeated, so a missed class or a lost state note costs a test day. That is the risk of declining; the risk of approving is relying on a skill whose score is one run per case.

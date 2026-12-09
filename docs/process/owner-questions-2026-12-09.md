# Owner questions: GC-SKILLS2 (9 Dec 2026)

Written at night while the owner is away (run-discipline B2), so not asked live. Each item: what happened, the choice
made meanwhile, a recommendation, other options, and the spec basis. Nothing was made live and nothing was merged.
Evidence: `docs/process/session-handover-2026-12-09-gc-skills2-night.md` (score table).

## Q1. Skills 3, 4 and 5 should not go live (reverses "skills 3 and 5 go live into the loop" of 8 Dec)

- Happened: on new real cases written by an independent auditor, skill 3 scored 0.69 against 0.67 without the skill
  (open cases 0.82 against 0.39); skill 4 0.73 against 0.82 without (worse); skill 5 0.41 against 0.38 (open 0.74
  against 0.48). No lead is shown for any of the three.
- Choice made meanwhile: nothing went live; the three stay drafts; no more tuning.
- Recommendation: keep them as drafts; no more tuning; the feedback loop (`scripts/process/skill_feedback.py`) captures
  real failures of live skills only.
- Other options: put 3 and 5 live as planned on 8 Dec (known: no measured lead); one more tuning round on fixed cases
  (the audit of skill 4 says the gap is small).
- Spec basis: none: the spec says nothing about skill releases (searched: skill, live, tuning); the owner answer Q1 of
  8 Dec in `docs/process/owner-questions-2026-12-08.md` is what this changes.

## Q2. Skill 7: replace the live owner-decision with the draft

- Happened: draft 0.79, live 0.74, no skill 0.70 on unseen-v1 (lead over none +0.08, +-0.036, shown; better than live
  on 3 of 4 cases). It is the only change tonight that held on unseen cases. The written rule was not met (0.79 under
  0.80; away lead +0.14 under 0.20). Six changes were applied tonight, both reviews calling them general.
- Choice made meanwhile: the live skill stays.
- Recommendation: yes, replace it with the draft; the rule's thresholds were set before any unseen data and the lead is
  the only one shown.
- Other options: keep the live skill until the rule is met; change the rule's thresholds first.
- Spec basis: none: the spec says nothing about skill promotion thresholds (searched: owner-decision, skill, unseen).

## Q3. Skill 6 (merge-parallel-session-branches): live or not

- Happened: 0.81 on open cases (manual-start, injected) against 0.39 without; 0.44 against 0.38 on unseen-v1. The lead
  is not shown; only 1 of 2 cases was shown. Six general changes were applied tonight.
- Choice made meanwhile: not live; stays a draft.
- Recommendation: not live yet (unseen lead not shown); keep as draft.
- Other options: live as manual-start now (it only runs when called); re-measure on new unseen cases first.
- Spec basis: none: the spec says nothing about skill 6 (searched: merge-parallel, skill, manual-start).

## Q4. Skill 8 (coordinate-parallel-sessions): not live; fix the test side first

- Happened: on unseen-v1 the draft scored 0.45, the live lanes skill 0.47, no skill 0.55 (worse than no skill). The
  Fable review says the comparison was unfair: the draft was injected while the live text stayed on disk, and the helper
  case measured the wrong skill. Both reviews share only one weak item, so no skill change was applied.
- Choice made meanwhile: not live; no skill change.
- Recommendation: do the test-side fixes from both reviews (lane case run with the lanes skill; a fair baseline; one
  fact per statement), then re-measure.
- Other options: drop the draft and keep the live lanes skill; re-measure with no fixes.
- Spec basis: none: the spec says nothing about how the lanes skill is measured (searched: coordinate, lanes, skill).

## Q5. Rule clash: "ADR win over everything" against "never take auto decision ... ask"

- Happened: `CLAUDE.md` says "`spec/decisions/ADR-*.md` win over everything".
  `.claude/rules/project/conflicting-business-requirements.md` carries the owner's "never take auto decision when there
  is a conflicting business requirement" and sends clashes to him. The second rule is path-scoped (spec,
  docs/process), so most runs never see it, and a run that reads only CLAUDE.md would let an ADR win where the owner
  wanted to be asked. Real case: none found in the last days; this is a reading of the two texts.
- Choice made meanwhile: none; no text changed.
- Business call: yes (it sets who decides when two of the owner's own texts clash).
- Recommendation: add one line to `CLAUDE.md`: two of the owner's own texts that clash go to him (the cheap road under
  the always-loaded 8192-byte budget).
- Other options: make the rule always-loaded (costs bytes of the 5-rule, 8192-byte budget, E3); leave as is.
- Spec basis: CLAUDE.md "Read first" 1; `.claude/rules/project/conflicting-business-requirements.md`; run-discipline
  E3. This is a clash between owner texts, so it is asked, not decided.

## Q6. Where open owner questions live

- Happened: open questions sit in three places: the dated file `docs/process/owner-questions-YYYY-MM-DD.md`,
  `owner-questions/OQ-###.md`, and `spec/open-questions.md`. A question in the dated file never shows under "Needs you"
  on the status page, so the owner can miss it. Real case: the 8 Dec Q1 to Q3 were in the dated file only.
- Choice made meanwhile: this session wrote only the dated file.
- Recommendation: the dated file is the record and the status page reads it.
- Other options: one `OQ-###.md` per question as the record; `spec/open-questions.md` as the single list.
- Spec basis: none: the spec says nothing about where night questions live (searched: owner-questions, Needs you,
  open-questions); related rule: run-discipline B2.

## Q7. Coordinator hand-over "quiet point": do parked written questions count as "an owner question open"?

- Happened: `.claude/skills/lanes/SKILL.md` (line 181) starts a fresh coordinator "at the next quiet point (never
  mid-wave, mid-freeze or with an owner question open)". With questions parked in a dated file overnight, "open" could
  block the hand-over for hours (this file holds 9).
- Choice made meanwhile: none.
- Recommendation: no; only a question just put and unanswered counts.
- Other options: yes (any unanswered question blocks); only questions marked blocking.
- Spec basis: none: the spec says nothing about coordinator hand-over timing (searched: quiet point, coordinator,
  hand-over); the text is from the lanes skill.

## Q8. Method: stop tuning drafts

- Happened: across 6 skills (3 to 8) the gains on tuning cases did not hold on fresh real cases (skill 6 0.81 to 0.44,
  skill 5 0.74 to 0.41, skill 3 0.82 to 0.69). With no skill the base model scores 0.38 to 0.82 on the unseen cases, so
  it does these jobs nearly as well. Only skill 7 beat live and none.
- Choice made meanwhile: no further tuning; only both-reviews-general changes were applied tonight.
- Recommendation: stop tuning drafts; ship only what beats live or none on unseen cases (skill 7); invest in the
  feedback loop on live skills.
- Other options: keep the tune-then-unseen cycle with new cases each round (costly); freeze all skill work.
- Spec basis: none: the spec says nothing about skill-improvement method (searched: skill, unseen, tuning); this
  replaces the method of Q1 of 8 Dec.

## Q9. Skill 4 audit fixes (7 general fixes)

- Happened: an auditor who read the unseen cases of skill 4 proposed 7 general fixes
  (`/tmp/claude-0/s/959783440651/scratchpad/ua4b-audit.md`). Three statements lose 9 points (no slot for "local only", a
  strict DONE rule, merges listed apart); 4 of 19 statements test faults; a project hook refused the first handover
  write in 30 of 30 runs in both configs (the text named a protected folder). Because the auditor read the cases, their
  content is no longer unseen.
- Choice made meanwhile: not applied.
- Recommendation: hold; apply only after new unseen cases exist. Note for the owner: the hook refusal is a shared test
  fault; whether the hook should refuse such handover text is yours to decide.
- Other options: apply the 7 fixes now and treat today's cases as tuning cases.
- Spec basis: none: the spec says nothing about skill 4 (searched: write-session-handover, handover, hook).

## Older items still open (no new question)

- Delete the 105 merged branches offered (`docs/process/branch-audit-2026-12-07.md`).
- Decide each of the 15 unmerged branches (same file).
- Issue #902: scenario tests fail during market hours.
- Cloudflare token rotation (no record found where it is written).

No spec change: process and tooling questions only; Q5 waits for the owner.

## Answers (9 Dec 2026, morning, in chat)

Q1 Owner: 'C'. Means: skills 3 (audit-unmerged-branches), 4 (write-session-handover) and 5 (fix-bug-and-all-similar-cases) retired; drafts and their open and unseen test cases deleted in the commit titled "GC-SKILLS2: retire skills 3, 4, 5 (owner, 9 Dec Q1 C)" (branch gc-skills2-rt1).
- Q2 Owner: 'Keep live as is'. Means: live owner-decision unchanged; the draft stays a draft until it scores 0.80 or more on unseen cases.
- Q3 Owner: 'Retire it'. Means: skill 6 (merge-parallel-session-branches) retired; draft and its open and unseen test cases deleted.
- Q5 Owner: 'One line in CLAUDE.md'. Means: CLAUDE.md Read first 1 now says ADRs win except when two of the owner's own texts clash, which go to him.
- Q4 Owner: 'Retire draft; trial Projects'. Means: skill 8 draft (coordinate-parallel-sessions) and its test cases deleted; live lanes skill kept; trial Claude Projects (public beta) on one low-risk goal, then cut lanes down to what Projects lacks (file ownership per thread, merge, guard checks; cloud threads do not load settings.json hooks).
- Q6 Owner: 'Dated file; status page reads it'. Means: the dated owner-questions file is the record; the status page lists its unanswered questions under Needs you.
- Q7 Owner: 'No, only a live question'. Means: only a question just put and unanswered blocks a coordinator hand-over; parked written questions go in the handover note.
- Q8 Owner: 'Stop tuning; feedback loop only'. Means: no more tuning rounds on drafts; skills change only through the feedback gate plus owner approval.
- Q9 void: skill 4 retired under Q1.

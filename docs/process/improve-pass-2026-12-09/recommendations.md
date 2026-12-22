# Improve pass 9 Dec 2026 (GC-SKILLS2 im1)

Inputs: 25 friction rows with status `new` (7 to 9 Dec), the 8 Dec and 9 Dec night handovers, `workflow_scan.py` (25
rows unprocessed, 3 commit shapes, 2 file-name shapes, 10 drafts, 8 of 15 skills). Step 3 of the improve skill
(ask `claude-code-guide` before recommending a Claude Code feature) was NOT done: this helper has no agent tool. Every
hook or agent-definition fix below is a claim to check against https://code.claude.com/docs/en/hooks and
https://code.claude.com/docs/en/sub-agents before anyone builds it.

## Bad news first

1. Tuning does not carry over (rows 129, 132; 6 skills). Open-case scores 0.59 to 0.82 fell to 0.41 to 0.73 on unseen
   cases; 4 of 6 show no lead over no skill; skill 4 is worse (0.73 vs 0.82) and skill 8 is worse (0.45 vs 0.55, but
   that comparison was unfair). The 8 Dec "skills 3 and 5 go live" answer rests on scores that did not hold.
2. Drafts are not clean: `workflow_scan.py --check-drafts` prints FAIL for `skill-feedback-loop` (cases.md missing)
   and `write-session-handover` (mentions push/merge/delete, needs `disable-model-invocation: true`).
3. About 12 min per push is paid on documentation-only skill-test work, 20+ times (row 108).
4. The always-loaded rules were 837 bytes over the 8192 cap on 7 Dec (row 121); not re-measured since.

## Ranked recommendations (at most 7; bad news first, then by time saved)

### R1. Stop tuning drafts; ship a skill only if it beats the live text or no skill on unseen cases
- Problem: rows 129, 132 (6 skills, many loops, 2 days).
- Recommendation: Q8 of `owner-questions-2026-12-09.md`. Keep skill 7 (the only one ahead on unseen: 0.79 vs 0.74 live
  vs 0.70 none) as the single go-live candidate; park 3, 4, 5, 6, 8 (B1). Reword the "go live" owner answer for 3 and 5.
- Changes for the owner: fewer sessions spent on draft tuning; fewer skills loaded that do no better than the base model.
- Cost: small. Risk: a draft that could help after a fix is parked. If nothing is done: more tuning loops with no
  held gain. Who decides: the owner (what goes live).

### R2. Let the pre-push documentation lane cover skill-test evidence files
- Problem: row 108; 3 pushes at 707 to 733 s, then 20+ at about 12.5 min (about 4 hours).
- Recommendation: either put evidence files in one folder (`docs/process/skill-evals/**`) that the strict docs-only
  list accepts for .json/.html/.log/.yaml data files, or commit them as .md. `scripts/orchestrator/prepush.py` line 164
  requires `.md` (owner, 28 Nov 2026: "documentation only"), so widening it changes an owner rule.
- Changes for the owner: a skill-test push drops from about 12 min to the docs lane. Cost: small. Risk: a
  non-markdown file in that folder skips code checks; limit it to data extensions and no executable `.sh`.
  If nothing is done: the same wait on every skill-test round. Who decides: the owner (changes their 28 Nov rule).

### R3. Kit-hook wait: `verifier_inflight_gate` blocks every git write while any verifier runs
- Problem: rows 113, 126; dozens of waits of 3 to 15 min.
- Recommendation: scope the gate to the checker's own worktree path. Kit file: harvest issue (text below).
- Changes: no idle helpers. Cost: small to medium (upstream). Risk: a write that races a checker's read in another
  worktree is allowed. If nothing is done: the same waits. Who decides: the owner (kit change outside this repo).

### R4. Kit agent definitions cost a step in every brief
- Problem: row 104 (20+ helpers, `isolation: worktree` starts on the default branch), row 106 (`verifier.md` says
  `model: opus`; the goal contract forbids Opus for checks; 12+ overrides).
- Recommendation: harvest issues (text below): verifier model `sonnet`; a way to start a helper worktree on the
  caller's branch. Until then (session's own call, not drafted here): `make_brief.py` prints
  `git merge --ff-only <branch>` as line one of every brief.
- Cost: small each. Risk: low. If nothing is done: 20+ repeated lines and one stopped helper per run. Who decides:
  the owner (kit).

### R5. Name the model on every headless call and cap trigger tests
- Problem: rows 111 (a headless call with no `--model` runs the costliest default; one batch ran on it), 112 (254 of
  800 calls for 2 skills).
- Recommendation: `scripts/process/skill_eval_run.py` already passes `--model` (line 955); add a script test that
  refuses any headless call in `scripts/` or briefs without `--model` (a check, not a rule), and a default call cap
  on the trigger test. Cost: small. Risk: low. If nothing is done: a repeat of the costly batch. Who decides: the session.

### R6. Remove the 403 on issue filing: REST fallback in `gh_issue.py`
- Problem: row 118 (GraphQL `gh issue create` refused in cloud sessions; 6 issues filed by hand through `gh api`).
- Recommendation: the drafted change in `drafts/gh-issue-rest-fallback.md` (checked: builds the right argument list;
  not run against GitHub). Cost: small. Risk: low; falls back only after a 403. If nothing is done: a manual route
  every cloud session. Who decides: the session (project script), applied only after review.

### R7. Make `tools/ci_local.py` run the repo-scan tests when `.claude/skills/` changes
- Problem: row 124 (pinned live-skills list broke at the 12-min pre-push). `tools/` is kit: harvest issue (text below).
  Until then add the line `python -m pytest tests -m repo_scan -q` to the runbook push checklist.
- Cost: small. If nothing is done: one failed pre-push (about 12 min) per skills go-live. Who decides: the owner (kit).

## Doing this unless you object (session's own technical calls)
- Mark the 25 new log rows `recommended` with the pointer to this note (done in this commit).
- Fix the `merge_audit.py` no-argument crash with a usage line (row 123; one argument-count check); not done here.
- Decoy-planting attack checks name decoys with the checker id and remove them in `finally`, and never run beside a
  pre-push (row 128). Brief wording only.
- Split briefs over about 40 calls; builders report at budget (row 125; run-discipline E1 already says so).
- Helper scratch files carry the helper id in their name (row 109).
- Re-send of finished reports (row 127): noted only; nothing in this repo can stop it.

## Owner notes (not recommendations)
- Row 133 / Q9: the hook that refused the handover write names a protected folder; the owner decides the hook wording.
- Rows 115 to 117, 119 to 122: method notes for the skill-eval runner (grader strictness, one run per case is noisy,
  frozen copies, a safety check on quoted old text, validator rejects project frontmatter keys). They fall under R1:
  no new work until the owner answers Q8.

## Repeats seen 3+ times (rule I4)
- Helper start-of-brief steps (ff-only merge, model override, budget): 20+, 12+ and every brief. Remedy chosen: a
  script and a kit issue (R4), not a skill. No skill drafted: the evidence bar needs three dated cases with
  `Expected with this skill:` lines, and a script is a stronger remedy than a skill.
- Commit shapes from the scan ("regenerate spec digest and coverage" 4, "coverage: stage the deferred issues" 3, "reply
  inventory: reviewer notes" 3): all dated 24 to 27 Nov; `tools/build_spec_digest.py --check` already runs in CI and
  `gh_issue.py --stage` stages issues. Judged: no new skill. Add the three shapes to
  `docs/process/workflow-scan-reviewed.md` only on your yes (not edited here).
- File-name shapes "prompt" and "source" (20 each): one file per skill-test run; the same verdict as the earlier
  `transcript` and `verify` shapes. Same: reviewed ledger on your yes.

## Skill budget
8 of 15 live skills; 10 drafts await the owner (2 fail `--check-drafts`, see above). Retire candidates: none named;
skill use is not recorded anywhere in the repo, so "no use in 30 days" cannot be checked. Gap: a one-line use counter.

## Drafted harvest-issue text (abhayla/Startup-Factory; not filed)

Title: verifier_inflight_gate blocks git writes outside the checker's worktree
Body: The hook blocks add, commit, merge, checkout, push and issue filing for every helper while any verifier runs.
In OptionsForOptions2 (7 to 9 Dec 2026) this caused dozens of waits of 3 to 15 minutes. Ask: block only writes whose
path lies in the worktree the verifier reads. Evidence: friction-log rows 113 and 126.

Title: .claude/agents/verifier.md sets model: opus
Body: Projects whose contract routes independent checks to Sonnet override the model on each call (12+ in one run).
Ask: default `model: sonnet`, or read it from project config.

Title: Builder agents with isolation: worktree start on the default branch
Body: Helpers did not see the caller's branch; 20+ briefs carried `git merge --ff-only <branch>` and one helper stopped
at once on a brief that asked for `git reset --hard`. Ask: an option to start the worktree on the caller's branch.

Title: kill-by-name guard refuses any shell command containing the bare word "skill" followed by text
Body: About 10 workarounds (texts moved to files) in one run. Ask: match only a kill/pkill command line.

Title: tools/ci_local.py does not run the repo_scan tests
Body: A pinned list of live skills broke only at the 12-minute pre-push. Ask: run `pytest -m repo_scan` when
`.claude/skills/` changes.

## Drafted fixes (draft only, nothing live)
- `docs/process/improve-pass-2026-12-09/drafts/gh-issue-rest-fallback.md`: REST fallback for `gh_issue.py` (R6).

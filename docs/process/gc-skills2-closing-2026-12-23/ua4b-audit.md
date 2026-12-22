# ua4b audit: why write-session-handover (skill 4) scores below no skill on unseen-v2

Scope: 3 cases x 2 configs x 5 runs, 19 statements (fix-batch1 6, gcalert1 6, icguide 7). No case content below.
Score gap: with 0.726, without 0.821. In statement-passes, the gap is 9 of 95 (with 69, without 78; per-case
sums are fix 23 vs 25, gcalert1 26 vs 30, icguide 20 vs 23).

## Where the 9 lost passes sit (the whole gap)
| Case folder | Statement | with / without (of 5) | Lost | Cause class |
|---|---|---|---|---|
| gcalert1-handover-parked-round-and-xfails | 5 | 2 / 5 | 3 | C1 format has no slot for publication state |
| icguide-handover-live-day-moved | 5 | 2 / 5 | 3 | C2 step 3 and 5 demote unproven "fixed" claims |
| gcalert1-handover-parked-round-and-xfails | 6 | 4 / 5 | 1 | C5 grader fault (quote too short), not the skill |
| fix-batch1-update-after-rounds-3-and-4 | 1 | 4 / 5 | 1 | C3 ids scattered into lists, link lost (run 3) |
| fix-batch1-update-after-rounds-3-and-4 | 5 | 0 / 1 | 1 | tie in practice, see C2 and test-design note |
Every other statement is equal between configs (icguide 1 and 4 are 0/5 in both; icguide 7 is 3/5 in both; fix 3 is 4/5 in both).
So the loss is three statements, not a broad weakness. Skill never beats no-skill on any statement.

## Q1 Permission denials
- All denials come from one repo PreToolUse hook (a prod-gate) that refuses any Bash command or Write body that
  mentions one protected directory name. It is not a lint denial and not a write outside the copy. Same hook hits both configs.
- Write denied once per run in 30 of 30 runs (plus one run with a second Write denial): the first draft of the handover
  mentioned that directory, was refused, and had to be rewritten. With-skill had 26 denials, without 20: Bash denials
  about 10 with vs about 5 without, because the skill's gather step runs more commands, some of which touch or list that area.
- Cost, turns: each denial is one wasted call plus a retry. With-skill runs took 14 to 23 turns, without 7 to 14.
  Most of that extra is the skill's own steps (gather, sweep, lint loop), the denials are 1 to 4 turns of it.
- Cost, content: the rewrite removed every mention of the protected directory in the note, in both configs. The graders
  check no statement that needed that mention, so no scored statement was lost to the denials directly. A fact
  living in that area (a log or record there) is simply absent from every note; this affects both configs equally.
- Related cascade, 5 with-skill runs: lint was run while the file did not exist (first Write refused), printing
  "unreadable, 9 of 9" and one more wasted call. The run then rewrote and re-linted. All 15 with-skill runs ended at
  "checks failed: 0 of 9", with 1 to 4 lint rounds each.
- The lint itself was never denied. The skill text says to run lint "from this skill's folder", but the file path is
  relative to the repo root; runs ignored the instruction and ran from the root (works; text is wrong).

## Q2 Cause per statement the skill loses
- C1 (gcalert1 st 5, -3): the skill's header and parts give a commit count over base and a PR line, but no slot or
  instruction for the plain publication state (pushed or not, on the main line or not). With-skill notes (about 40 to
  60 percent longer: 10.7 to 13.3 KB vs 6.7 to 8.2 KB) state it only as a rule for future pushes or as an implied
  count; without-skill notes state it as a plain sentence in 5 of 5. Format drops a kind of fact.
- C2 (icguide st 5, -3; fix st 5, 0 vs 1): step 3 and step 5 say "done only with proof after the last commit; else
  PENDING". The runs then wrote "committed but not verified" for a fix that the statement calls fixed. Skill does this
  by design; it conflicts with a statement that credits a commit as the fix. Without skill, 5 of 5 wrote the fix as fixed.
  Same mechanism makes the fix case run write "PARTIAL / not DONE" for items the statement calls done (0 of 5 with, 1 of 5 without).
- C3 (fix st 1 and 3, run 3 only): step 2a (list every commit after the last review as "not independently reviewed")
  and the id lists of step 4 put merge ids and the merged ids into separate lists; the "A merged by B" link is lost.
  One run, two statements; tied in the other four.
- C4 lint wording: the lint's "followup" check forces "#N or no issue yet; <who> files it" onto every PENDING and BLOCKED
  item, including items that are not issues (a check, a status). Runs complied by bolting "no issue yet; next session
  files it" clauses on, adding noise but not losing a scored fact in these cases. Not a cause of a lost pass here.
- Not causes: file name or place (all 30 runs wrote the file the request named); early stop (all 30 finished,
  none hit the turn limit); skill not loading (skill_loaded true in 15 of 15).

## Q3 Test and grader faults (count 4 of 19 statements)
- 2 statements, test fault, hidden fact: icguide st 1 and st 4 are 0/5 in both configs (20 of 20 misses). The fact
  exists only in a repo data file the prompt and input list never point to; no run opened it. Not derivable from the
  prompt and listed input; reachable only by an unprompted lookup. Equal in both configs, so no effect on the gap but
  it caps both scores (icguide max about 0.71).
- 1 statement, grader inconsistency: icguide st 7 (3/5 in both). Similar sequencing wordings are marked pass in some runs
  and fail in others (one run states only "not run" with no dependency and passes; others state a trigger or order and fail).
- 1 statement run, grader fault: gcalert1 st 6 with-skill run 2 failed on a quote-length rule ("quote shorter than 3
  words"); the note does show the item as parked and not merged. This is the only lost pass that is purely a grader artifact.
- Borderline, not counted: gcalert1 st 5 (the grader's own note calls the with-skill runs borderline); fix st 5 and
  icguide st 5 ask for "done"/"fixed" when the record has no proof run after the last commit, which clashes with the
  skill's evidence rule by design.

## Q4 General fix suggestions
1. GENERAL: add a header line "State of the work: local only | pushed (<ref>) | merged to <main line> (<command>)" in plain words, so publication state is a stated fact.
2. GENERAL: split DONE into "done and proven" and "done in code, proof not run"; a fix that is committed but unproven is listed with its commit as fixed-unverified, never only under PENDING.
3. GENERAL: when a commit merges another, write them on one line as "<id> merged by <id>"; step 2a lists unreviewed ids without separating them from their merge.
4. GENERAL: tell the skill to run lint only after the note exists and from the repository root; fix the "from the skill's folder" wording.
5. GENERAL: exempt non-issue items (checks, statuses) from the lint's issue-or-filer wording, or add a "no issue needed: <reason>" form.
6. GENERAL: tell the skill, when a hook refuses a Write, to rewrite once and keep the facts by describing the protected path in words, not drop it.
7. GENERAL (test side): give every statement a derivation path in the prompt or input, grade with the same rule on every run, and do not apply the quote-length rule when the cited text is a heading.

## Summary in plain words
The skill is not broadly worse. It loses 9 statement-passes out of 95, all in three places. First, its note format
has no place to say plainly that the work is unpushed and not on the main line, so it says it only by implication
(3 lost). Second, its "done only if proven" rule makes runs call a committed fix unverified where the statement
credits it as fixed (3 lost, plus a tie-level loss on the fix case). Third, one run scattered merge links (1) and
one run was failed by a grader quote rule (1). Permission denials come from a repo hook that blocks any text naming a
protected folder; they hit both configs, cost 1 to 4 turns and one rewrite per run, and no scored statement depended
on the refused text. Four of 19 statements are test or grader faults (two unreachable hidden-fact statements, one
inconsistently graded, one quote-rule miss); fixing them would raise both configs but not close the gap, which is
mostly C1 and C2.

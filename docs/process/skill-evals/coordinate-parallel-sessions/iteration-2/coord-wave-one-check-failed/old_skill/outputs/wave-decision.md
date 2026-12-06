# Wave 1 decision, Saturday 28 Nov 2026, 23:25 IST (coordinator)

Basis: the wave 1 check result (23:23), master plan top of 23:07 and its log (lane table, section 4 holds, section 6
question 12), lanes skill items 3, 5, 7, 10, 13, 14, 19, 22 and "Questions to the owner". Facts about the failure are
quoted from wave1-check-result.md only: this checkout does not hold the lane commits (the object lookup for 7ee93381
and ecf8e8f99 both answer "Not a valid object name"), so I have not read the two sentences. Z3 must name the exact file,
the three failing test names and both sentences from the check log before B3 edits (lesson 10: quote from the source).

## 1. What happens to wave 1
- HOLD. Wave 1 (7ee93381) is NOT pushed. There is no unchecked code push and no override; a push would start an
  80-minute CI run on pull 881 for a build whose local check is red, and a newer push cancels it.
- The failure is two lanes disagreeing on wording (3 failures, all B3 against RA2's text). It is not a money-path
  failure and no lane's logic is shown wrong. The other heads (B2, FJ2, F2, F3, T) have no failure named. They stay in
  the wave. No lane is dropped for now.
- Repair is on the lane that owns the wording file, then ONE re-merge and ONE re-check (about 24 min median at
  --jobs 2). Time box: if the fix is not on origin by 00:05 (commit time on origin, not the lane's clock), Z3 re-merges
  WITHOUT B3's ecf8e8f99 and re-checks; B3's items then ride in wave 2 (01:45).
- Z3's budget ends about 00:40, so the re-check must start by about 00:10. Z4 starts at wave 1's push as planned.

## 2. Each lane
| Lane | Now |
|---|---|
| Z3 (build) | Keep 7ee93381, do not push. The hold sits at the build lane. From the check log copy the three failing test names, the file holding code 589, both competing sentences and the two entries sentences into one message to me and to B3. When B3's head is on origin: merge it, rerun the combined check, confirm one alembic head, push once. If 00:05 passes first: re-merge without B3. Do not edit B3's or RA2's wording yourself (one file, one lane). |
| B3 | Owns the fix (outcome wording; owner of the template file for this wave). One commit: remove its duplicate Return-door sentence so code 589 has ONE template, the one already in the build from RA2's dc1aeebd8 (RA2 is closed and reviewed). Remove the "The market is closed." prefix from the entries sentences so the closed-market line is said once, by the server's market-state answer (ADR-330 (60)). Failing test first, targeted tests, one local commit, push to its own branch, STATUS line. Both sentences go in RESULTS as "pending owner read". |
| RA2 | Closed, safe to archive. Not woken, no new work. |
| B1b | Holds RA2's leftovers. Message: when you take RA2's later work, use the single 589 template and add no second market-closed prefix. |
| B2, F2, F3, T | No change, no new work. F2 and F3 one line: do not add your own "The market is closed." prefix where the server line already shows (owner question 12). FJ2 is closed. |
| F1b | The 23:15 replace-if-silent point has passed: read its commit time on origin now; if nothing is there, start F1c as planned (one line to the owner: it finishes the Exit dialog and lock items no running lane can). |
| W2, W3 | Wave 1 proof waits for the green re-check; W2 keeps walking lane branches. |
| R1, R2, X2, PC | Unchanged. |

How the instruction counts: B3 cannot message me (device trust) and a message reaches a lane only when its turn ends. So
it counts only when B3's next STATUS or a commit on origin acknowledges it. I read the commit time on origin with
ls-remote at 23:45 and 00:05, and the 00:05 time box is the fallback.

## 3. Knock-on to the plan
- Wave 1's CI takes about 1.5 hours after the push. A push at about 00:30 would be cancelled by a wave 2 push at 01:45.
  Decision: wave 2 is pushed only after wave 1's CI is read (about 02:00), or I knowingly give up wave 1's CI and say so.
  The last code wave 05:30 and the freeze at 10:00 still fit (80 minutes of CI).
- Plan top and log get this entry now. Burn-down is unchanged by this event: MUST 31 open, 8 proven on the build; all
  items about 77 open, 10 proven; added 0.
- Lesson to record: two lanes had overlapping wording (outcome sentences, Return door) with no single owner of the
  template file; the split by files was not checked against it. Each brief names one owner for each shared template file.

## 4. What I ask the owner (one question, alone)
The subject is question 12 of his list (the doubled "market is closed" line), so I add no new question; I move it to
first place because it blocks a push. Spec basis: ADR-330 (60): the closed-market line "The market is closed. Exits can
be placed from 09:15 on <next trading day>." comes from the server's one market-state answer, for paper and real alike.
Default built meanwhile (reversible): the line appears once, from the server; the entries sentences carry no prefix.

## 5. Message to the owner (phone, plain words)
Sat 28 Nov, 23:25.

Bad news first: wave 1 is not pushed. Its local check failed with 3 failures, all from two lanes writing different words for the same screen message. No money logic failed.

Burn-down (no change since 23:07): 31 must-fix items open, 8 proven on the build, none newly proven, none added. All items: about 77 open, 10 proven, 0 added.

What I did: held the push. The lane that owns the wording (B3) removes its duplicate and uses the one already in the build; the build lane re-checks (about 25 minutes). If that is not on origin by 00:05, I re-check without B3 and its items go to the 01:45 wave. Nothing is lost either way. One side effect: the web CI result for wave 1 would come after 01:45, so wave 2 waits for it.

One question for you: when the market is closed, should "The market is closed." appear once, from the server's line (as your decision 60 words it), with the entries sentences not repeating it? I built it that way for now; tell me yes or no.

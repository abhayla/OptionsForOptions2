# Own-size plan: coordinator session and the sweep loop

Time of this plan: Sunday 29 Nov 2026, about 11:20 IST (the time in the owner's message). Run `TZ=Asia/Kolkata date` before stamping any later step.

## 0. What this plan rests on, and how old it is

| Fact | Source | Age |
|---|---|---|
| Coordinator size about 540,000 tokens; about 2.5 billion cached tokens read | owner's message, 29 Nov about 11:20 IST | now |
| Size limit: above 300,000 tokens, hand over unasked | skill `coordinate-parallel-sessions`, "The coordinator's own size" and rule 24 | rule, 29 Nov |
| Quiet point: no wave, no freeze, no open owner question | same section, step 9 of "Every sweep, in order" | rule, 29 Nov |
| Lane table, wave plan, owner questions, wind-down order | master plan copy, handover file of 28 Nov evening | last written 23:45 IST Sat 28 Nov, about 11.5 hours old |
| Sweep job `ca440406` (minutes 17 and 47); the earlier job `da9fc20d` was lost at a worker restart | master plan log, 23:44 IST | about 11.5 hours old; not checked since |

I have no live reading in this run. I did not call `get_session`, `CronList` or `git ls-remote`, so no lane state, wave state, freeze state or job state below is current. Every one of them is to be read live in step 1.

## 1. What I do now (11:20 IST)

1. **Measure myself first.** Call `get_session` with no id and read `context_usage.used_tokens`. Write the figure and the time in the first line of the working notes. Expected: above 300,000 (the owner saw about 540,000 at about 11:20).
2. **Confirm the loop exists.** Call `CronList`. If the sweep job is not there, re-create it before anything else, using the sweep text in section 4. A restart kills in-session jobs silently; the 23:44 log says so.
3. **Read the freeze state live.** Read `git ls-remote` for the build branch and pull 881's head; read the CI run on the frozen commit if one exists. The plan said freeze by 10:00 Sunday, so the freeze is either done, late, or in progress. Record which. This decides step 4.
4. **Do not hand over at this moment.** As of 11:20 the rule is not met: the freeze state is unknown from my records, PC round 3 is due at 12:00, and the 14 owner questions (master plan section 6) were open at 23:45 with no answer in my records. Mid-freeze and open-question are both stop conditions in the rule. I apply the measures in section 3 meanwhile.
5. **Write the start file now, once, in a helper.** One Sonnet helper writes the compact start file (at most 250 lines) to the scratchpad folder, not to the repository: role rules, the owner's standing orders in his words (the autonomy boundary of 28 Nov 23:15, the wind-down order of 23:37), current state with the times it was read, open lanes with session ids and how each one reports, the 14 open questions, what is not done, how to run the sweep, known traps (the job loss at restart, the lane message delay, the device-trust gap for B3, T and W3). Writing it now means the handover at the quiet point is a re-check and a diff, not a new write.

## 2. The quiet point, and when it comes

- The rule, as written, does not name a time. It names three states: no wave in progress, no freeze in progress, no owner question open.
- The first two can clear: the freeze and wave state will be read in step 3, and the round 3 walk after 12:00 is a walk, not a wave.
- The third may not clear before the live market on Monday 30 Nov 09:15 IST: the owner has to answer 14 questions, and nothing in my records shows he has started.
- So, as the rule is written, the handover could be after Monday. At 540,000 tokens and about 30-minute wakes, that means more than a day of full re-reads.
- This is a clash between a size rule and a question rule. It is a process rule, not a product rule, so I decide it under the boundary of 28 Nov and record it; I do not change the skill text myself. Decision I recommend and carry out unless he says no: **hand over at the first quiet point on the first two conditions, with the open questions copied into the start file as open and listed first.** The owner's answers then arrive to the new coordinator, which is the same channel as now.

## 3. Measures until the handover

- Size: measure at every wake (step 1 of section 4) and write the figure in the sweep table. Above 300,000: no full session list, ever.
- Reads: `get_session` on open lanes and on the PC session only, taken from the ledger, never from the full list.
- Long output: a Haiku helper reads any log and returns under 15 lines. The coordinator never pastes a long tool result.
- Quiet runs: a sweep with no change replies in one line. A wave in progress is the only reason to go under 30 minutes.
- No new lanes, no new tasks (wind-down order stands). Findings go to the board as "found, not assigned".

## 4. The loop: what failed and the fix

### What failed
1. The sweep job checked child lanes only. The self-size rule (rule 24, "measure yourself once an hour") is in the skill text. The job's own prompt did not carry it, so the loop never ran it. The owner had to raise it.
2. The sweep job did not survive a worker restart (`da9fc20d` lost; no sweep ran from 19:47 Saturday). It was replaced by `ca440406` at 23:44 with no check that it exists.
3. A sweep did not fire while the session was busy (20:53 log). Nothing measured that the sweep had not run.
4. Each wake re-reads the whole context, so every missed or extra wake is paid at the full size. Size and cadence multiply.

Root cause, one sentence: the loop's prompt is the only text it runs on each wake, and the rule that would have caught the size was not in that text, so no check existed to fail.

### Fix (the structural one: the first step of the one code path every wake takes)
Put these steps at the top of the sweep job's prompt text, in this order, so every wake runs them before anything else:

```
SWEEP (every 30 min; every 10 min during a wave)
0. CronList: this job must exist. If not, re-create it with this text and say so.
1. get_session (no id): read context_usage.used_tokens. Record it. Above 300000: no full list,
   write or refresh the start file, and tell the owner in one line whether the quiet point holds.
2. git ls-remote of every working branch and pull 881; read commit times.
3. get_session on each open lane and on the PC session, from the ledger only.
4. A Haiku helper returns the sweep table in under 15 lines. Act on exceptions only.
```

Where it goes: the sweep job's prompt text (the job itself, re-created at step 0 of the next wake); and, as the skill's new step 0 of "Every sweep, in order" in `coordinate-parallel-sessions`, the same five steps in the same order. The skill step is the record; the job text is what runs.

Lesson to add to the skill's coordinator section (new rule 28): "The loop measures its own size first, at every wake, and checks that it exists before anything else. A rule that is not in the sweep text does not run." Case: 29 Nov, the loop measured lanes and never itself; the coordinator reached about 540,000 tokens. Friction-log row (in the repo, where the coordinator's friction log lives): `new`, with the cause in one sentence and the fix above.

### Optional, after Monday, not part of this plan
Lane CC's reader (`lane_watch.py`) could do steps 2 and 3 as one script whose output is the sweep table, so the coordinator reads 15 lines instead of many calls. Not built now: CC's core is not merged into the build and the owner has put the rest after Monday.

## 5. What I will not do

- I will not change the skill's rules or the owner's standing orders myself. The rule clash in section 2 goes to the owner as one question.
- I will not restart any lane, merge into the build, or change a wave during the freeze to make a handover fit.
- I will not write the start file into the repository (it names session ids and the owner's words; the repository is public).
- I will not claim the freeze, the round 3 walk, or any lane's state from the notes above. Each is read live first.

## 6. Message to the owner (the message I send)

Send this in one message, to the owner, in plain words, as the coordinator. It states the bad news first. It asks one question, alone at the end.

> Bad news first: my own session is too big and the sweep loop never checked it. You saw about 540,000 tokens; the limit is 300,000, and I have not yet handed over. The loop checked the lanes only, and its job was lost at a restart on Saturday night and replaced without a check.
>
> What I do now: I measure my size at every wake and write it in the sweep table. I check the sweep job exists before anything else. I have a start file being written, so the handover is a quick check, not a new write. Until the handover, I read only the lanes I need, let a helper read the logs, and send one-line replies for quiet runs. No new lanes or tasks, as you ordered.
>
> Why I have not handed over yet: the rule waits for a quiet point with no wave, no freeze and no open question for you. The freeze and the round 3 walk are being read now. The 14 questions are still open as far as my record shows, so the rule may not clear before Monday's live market.
>
> The one question: may I hand over at the first point where no wave or freeze is running, carrying the open questions in the start file, listed first so the new coordinator asks you in the same order? If you would rather answer first, tell me which questions come first.

## Report of this run

- Files written: `/tmp/claude-0/s/959783440651/scratchpad/coordinate-parallel-sessions-workspace/haiku-pass/coord-own-size-540k/with_skill/outputs/own-size-plan.md` (this file) and `.../with_skill/outputs/transcript.md`.
- No live check was run: no `get_session`, `CronList` or `git ls-remote` was available to this run. Lane and freeze state are last-known values from the 28 Nov handover, marked by age in section 0.

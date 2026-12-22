# Research: what to do after 3 skill-improvement loops (0.64 -> 0.75 -> 0.82, target 0.9)

Labels: [MEASURED] = a study reports data. [PRACTICE] = an author's advice.
Quotes are under 25 words. Searches used generic terms only.
Pages I could not read (PDF text unreadable): arXiv 2606.13685 and 2608.00243.
Their claims below come from search snippets only and are marked UNVERIFIED.
The APA item-statistics page returned empty; item-analysis quotes come from assess.com.

## A. What the sources agree on

### A1. Tuning set vs held-out set
- [PRACTICE] Tune on a validation set. Lock the test set.
  "Optimize prompts with respect to a validation set (not test set)." -- https://tomsilver.github.io/blog/2026/prompt-fiddling
  "lock the test set away, and remember that a result improved by fiddling is false progress." -- same page
  "you should only touch your test set once" is called the golden rule almost nobody follows. -- same page
- [MEASURED, UNVERIFIED: snippet only] A 24-example dev set could not separate two prompts that differed by ~8 points on 120 held-out examples. -- https://arxiv.org/pdf/2608.00243
- [MEASURED, UNVERIFIED: snippet only] Train accuracy ran 5-20% above test in a prompt-optimization study. -- https://hackernoon.com/how-overfitting-affects-prompt-optimization
  Remedy named: fewer optimization steps (early stopping).
- [PRACTICE, snippet only] A gain should exceed the sampling variation of the eval set. A 1-point gain on a small set is often noise. -- https://arize.com/glossary/prompt-optimization/
- Small eval sets: "confidence intervals associated with any statistical tests will tend to be wide." -- https://www.anthropic.com/research/statistical-approach-to-model-evals
- Same page: a paired test can "eliminate the variance in question difficulty and focus on the variance in responses." Useful: with/without skill run on the same cases.
- Not found: any source giving a number for "how often to look at the held-out set". Only the "once" rule.

### A2. LLM judge reliability
- [MEASURED] "ratings output by LLMs have low agreement over multiple runs with the same prompt." -- https://arxiv.org/html/2510.27106
- [MEASURED] "Qwen 3 gave the same judgment on all 3 runs for only 61.3% of cases." (MT-Bench, a different task) -- same page
- [MEASURED] More runs did not raise self-agreement: "no significant effect of the number of runs on self-reliability." -- same page
  This is about the judge's agreement with itself, not about the noise of a mean.
- [PRACTICE] Aggregate: "taking an aggregate of the results of multiple runs, like a simple majority vote." -- same page
- [MEASURED, UNVERIFIED: snippet only] ~11 repeated trials needed on average to match a 50-trial majority verdict at 95%. -- https://arxiv.org/pdf/2606.13685
- [MEASURED, snippet only] Same aggregate score can hide many changed per-item verdicts. Report per-prompt agreement. -- https://arxiv.org/pdf/2610.30512
- Counter-evidence: one paper reports >=95.5% agreement over 5 runs (https://arxiv.org/pdf/2603.22214). Task and prompt matter. So judge noise must be measured on THIS grader, not assumed.
- [PRACTICE] Grader design: "vague rubrics produce inconsistent judgments." Give the grader an "Unknown" way out. -- https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents
- Same page: "You won't know if your graders are working well unless you read the transcripts and grades from many trials."
- Same page: "LLM-as-judge graders should be closely calibrated with human experts."

### A3. Statements that fail for every system
- [PRACTICE] "a 0% pass rate across many trials (i.e. 0% pass@100) is most often a signal of a broken task, not an incapable agent." -- https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents
  Same page says to re-check the task spec and graders.
- [PRACTICE] Test theory: near-zero item-total correlation means the item "is essentially producing random data, then it has no discrimination." -- https://assess.com/?p=34242
- Same page: a negative value "almost always means that there is incorrect content or the item is miskeyed."
- Same page: rough bars: 0.10 minimal, 0.20 good, 0.30+ strong. These "can vary with sample size".
- My reasoning, not a quote: an item all systems fail has zero variance. Its item-total correlation is undefined. It tells us nothing about skill vs no skill. Standard step is review (key, wording), not blind deletion.
- Note: your statement fails with AND without the skill. It cannot show the skill helps. It can still show a real gap if the statement is valid.

### A4. Stopping rules
- [PRACTICE] Ship when better, not perfect. "reviewers should favor approving a CL once it is in a state where it definitely improves the overall code health" -- https://google.github.io/eng-practices/review/reviewer/standard.html
- Same page: "there is no such thing as 'perfect' code--there is only better code."
- [PRACTICE] "100% is probably never the right reliability target" -- https://sre.google/sre-book/embracing-risk/
- Same page: "an incremental improvement in reliability may cost 100x more than the previous increment."
- Same page: error budget is "a clear, objective metric" that decides how much risk to take.
- [PRACTICE] Exception and escalation are written in advance. When parties disagree, "the issue should be escalated to the CTO to make a decision". -- https://sre.google/workbook/error-budget-policy/
  Fit: the owner's 3-loop cap plus "ask the owner" is this pattern.
- [PRACTICE] Saturation: near the ceiling, "progress slows and large gains can look like small score increases" (my paraphrase of the article). -- Anthropic evals page above.
- Not found: a source with a fixed number of loops. NASA inspections not opened (out of budget). No claim made.

### A5. Malformed grader output
- [PRACTICE] Use schema-constrained output. "Structured outputs guarantee schema-compliant responses through constrained decoding" and "No retries needed for schema violations". -- https://platform.claude.com/docs/en/build-with-claude/structured-outputs
- Limit: the page text I read does not cover refusal or max_tokens cases. Check stop reason before parsing. (Not read: last 14k chars.)
- [MEASURED, snippet only] Constrained decoding supports limited JSON schema types; it does not raise answer quality. -- https://docs.together.ai/learn/structured-outputs
- Not found: a source on retry counts. Treat "retry once, then record as ungraded, never as pass or fail" as my practice, not a cited rule.

## B. Options for this situation

Facts used: 3 tuning cases x 3 runs. Score 0.82, target 0.9. Baseline 0.39.
Grader malformed 3 of ~40 (7.5%). One statement 0/3 both arms.
Others pass 1-2 of 3. Unseen set exists, 5 runs per config.

### B1. Run the unseen verdict now, decide by it
- For: Only a set not used in tuning shows overfit (A1). The score has been tuned 3 times on 3 cases. The 0.64->0.82 climb is exactly where fiddling inflates it.
- For: It costs one run. It does not use a 4th loop. Loops stay at 3.
- For: Result is the number the owner needs anyway.
- Against: It spends the held-out set. If the result is then used to tune again, the set is no longer unseen (A1: "touch once").
- Against: Grader noise (malformed replies, run-to-run variance) shows up in the verdict too. Fix the malformed handling first or the verdict has holes.
- Note: This is spending the one look. Decide beforehand what each outcome means.

### B2. A 4th loop on discriminating items only
- For: The "1-2 of 3" statements move with the skill. They are the ones the skill can change.
- Against: Breaks the owner's 3-loop cap unless the owner agrees.
- Against: With 9 trials per statement, a 1/3 vs 2/3 change is inside noise (A1: wide intervals; A2: judge volatility). More tuning on 3 cases raises overfit risk (A1).
- Against: Later gains are costlier (A4).
- Needs owner approval. Not mine to start.

### B3. Review and rewrite the 0/3-both statement
- For: 0% for every system "is most often a signal of a broken task" (A3). Asking the answer to split 6 of 9 items by "on main or not" may be unclear, or wrongly keyed, or a fact the agent cannot see.
- For: It is a read-only check first: read 3 transcripts, check the key. No new loop needed.
- For: Rewriting it also changes the denominator, so the 0.9 bar means something else afterward. Record old and new score.
- Against: Changing the statement after seeing results is a form of tuning the test. It must be done on the tuning set only, with the change logged, and never against unseen cases.
- Against: If the statement is valid and the skill truly cannot do it, removing it hides a real gap.

### B4. Lower or keep 0.9
- For lowering: Both SRE and Google sources say perfect is the wrong target and the last gains cost most (A4).
- For lowering: 0.9 was set before knowing if the 0/3 statement can pass at all. If it stays 0, the ceiling is below 1 by that one statement.
- For keeping: A lowered bar chosen after seeing 0.82 is a moving target. Set the new bar from the unseen result and a cost reason, not from the tuning score.
- Against both: no source gives the right number. It is the owner's call.

### B5. Grader hygiene (small, needs no loop)
- For: Use schema output so malformed replies stop (A5). Count any remaining ones as "ungraded", re-grade, and report how many.
- For: Re-grade the same saved outputs 3 times to measure grader self-agreement (A2). This costs only grader calls, not agent runs.
- Against: Small extra work. The 3 malformed replies may have shifted 0.82 slightly; size unknown.

## C. Recommendation

Do B5 first, then B1, then ask the owner.
Concretely:
1. Fix the grader output (schema mode) and re-grade the saved tuning outputs 3 times. Read the 0/3 statement's transcripts and key (B3, read-only; no edit yet).
2. Write down, before looking, what unseen scores mean: ship, one more targeted loop, or change target.
3. Run the unseen verdict once, 5 runs per config.
4. Bring the unseen number plus the 0/3 finding to the owner.

The one deciding reason: only the unseen set can tell whether 0.82 is real or tuned-in, and every other option (4th loop, rewrite, lower the bar) depends on that answer. [PRACTICE: Tom Silver; Google SRE "objective metric"]

Do not start a 4th loop or rewrite statements before the owner answers.

## D. What remains unknown
- Grader noise on this grader. Is a 0.07 gap (0.82 vs 0.9) larger than run-to-run variance? Not measured. (A2 shows wide spread on other tasks; one paper shows tight.)
- Whether the 0/3 statement is broken or the skill truly fails. Needs transcript read.
- How many tuning statements there are. Few statements = each one moves the score a lot.
- Whether the unseen set has the same kind of cases as the tuning set. If not, a gap may be case type, not overfit.
- Whether 3 malformed replies were dropped or scored as fail.
- No source gave a loop count, a dev/test look frequency, or a retry count. The 3-loop cap is the owner's rule, not a research result.
- The ~11-trial claim, the 24-vs-120 example, and the Arize claim come from snippets, not pages I could read.

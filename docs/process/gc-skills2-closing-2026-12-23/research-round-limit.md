GC-SKILLS2 r1: published practice on review-round limits, minor leftovers, re-review scope, escalation, evaluation-set review
Date of research: 2026-12-07. Method: web search, then each page opened and read. Quotes are exact (under 25 words).
Labels: [MEASURED] = result from a study. [PRACTICE] = stated rule or opinion by the publisher.

1. WHAT THE SOURCES AGREE ON
- Approve when the change is a clear improvement; do not wait for perfection. [PRACTICE]
  Google, "The Standard of Code Review" (Google eng-practices): "reviewers should favor approving a CL once it is in a state where it definitely improves the overall code health"
  https://google.github.io/eng-practices/review/reviewer/standard.html
- Minor leftovers are approved together with the comments, not sent for another round. [PRACTICE]
  Google, "How to write code review comments / Speed of Code Reviews": "a reviewer should give LGTM/Approval even though they are also leaving unresolved comments on the CL."
  Condition quoted there: "The reviewer is confident that the developer will appropriately address all the reviewer's remaining comments."
  https://google.github.io/eng-practices/review/reviewer/speed.html
- Microsoft's own tool has the same vote. Azure Repos docs (Microsoft Learn, page dated 2026-09): "Approve with suggestions: Approves the proposed changes with optional suggestions for improvement."
  The blocking vote is separate: "Wait for author: Asks the author to review the reviewer comments." [PRACTICE]
  https://learn.microsoft.com/en-us/azure/devops/repos/git/review-pull-requests
- Findings are classed by severity, and only the serious class blocks. [PRACTICE]
  NASA Software Engineering Handbook, SWE-119 page: "The moderator ensures that all major defects have been resolved."
  Minor is defined there as a defect "which, if not fixed, would not cause a malfunction".
  https://swehb.nasa.gov/x/BQT7
  Wiegers, "Improving Quality Through Software Inspections": "classify defects as major (some product failure is expected) or minor."
  https://www.cs.hmc.edu/~markk/SWE_copies/inspects.html
- Fixes are verified by someone other than the author, but verification is lighter than a new review. [PRACTICE]
  Wiegers (same page): "the moderator is responsible for following up with the author."
  Lecture slide "Resolve and Follow-up" (UCI, ICS 121; URL path suggests Fall 1999; secondary): "All fixes must be checked to ensure that no new faults have been introduced"
  https://ics.uci.edu/~dfredmil/ics121-FQ99/lecture/five/tsld021.htm
- A fresh full re-review is triggered by how much material changed, not by a round count. [PRACTICE]
  Wiegers (same page): "If a significant fraction (say, 10 percent) of the work product was modified, an additional inspection may be required."
  UCI slide (secondary): "If more than 5 % of the material inspected has been reworked, the team reconvenes for a 100 % reinspection"
  NASA SWE-119: "Re-review/inspection should be chosen when a large number of defects has been found"
- Deferred cleanup needs a tracked item, and it decays if left loose. [PRACTICE]
  Google, "Handling pushback": "Letting people “clean things up later” is a common way for codebases to degenerate."
  Same page: "the developer should file a bug for the cleanup and assign it to themselves so that it doesn't get lost."
  https://google.github.io/eng-practices/review/reviewer/pushback.html
- Do not stall on disagreement. Google, "Standard": "Don’t let a CL sit around because the author and the reviewer can’t come to an agreement."

2. WHERE THE SOURCES DIFFER
- Later cleanup. Google pushback page says cleanup of new complexity happens before merge: "If a CL introduces new complexity, it must be cleaned up before submission unless it is an emergency."
  But Google's speed page allows LGTM with unresolved minor comments. The split: new problems in the change are fixed first; minor polish may follow. [PRACTICE]
- Nits. Google: prefix "Nit: " "to let the author know that it’s just a point of polish". Wiegers/NASA use major/minor with a gate on majors. Google uses a label on each comment, the inspection literature uses a class on each defect. Neither gives a number cap on nits.
- Re-inspection threshold. Wiegers says 10 percent modified (may be required); the UCI slide says 5 percent (reconvene fully). Neither is derived from a measured study in the pages I read. The numbers differ and are rules of thumb.
- Agreement thresholds for evaluation data. Artstein and Poesio (Computational Linguistics, survey): "We therefore feel that if a threshold needs to be set, 0.8 is a good value."
  Same paper: "we doubt that a single cutoff point is appropriate for all purposes." Their text also describes 0.67 as allowing "tentative conclusions".
  https://www.cl.cam.ac.uk/teaching/1516/R216/Artstein.pdf (publication year not visible in the extracted text; not confirmed here)
- What review finds. Bacchelli and Bird (ICSE 2013, Microsoft): "reviews are less about defects than expected". [MEASURED: observation, interviews, survey, manual classification of comments]
  Defect comments "comprising one-eighth of the total in our sample". Reviewers need to understand the change, which argues for a reviewer who sees the whole change.
  https://web.eecs.umich.edu/~weimerw/2018-481/readings/codereview.pdf
  Bosu, Greiler, Bird (MSR 2015, Microsoft): "the more files that are in a change, the lower the proportion of comments" (the abstract text as returned ends there; useful share falls with change size). [MEASURED, about 1.5 million comments in five projects, per search summary]
  https://www.microsoft.com/en-us/research/?p=168510
- Size and time of one check. SmartBear/Cisco: "developers should review no more than 200 to 400 lines of code (LOC) at a time." and "a review of 200-400 LOC over 60 to 90 minutes should yield 70-90% defect discovery." [MEASURED, vendor-published case study; I did not find independent replication]
  SmartBear also advises: "Authors should annotate code before the review occurs because annotations guide the reviewer through the changes". [PRACTICE]
  https://smartbear.com/learn/code-review/best-practices-for-peer-code-review/

3. GAPS (explicit)
- Cap on the number of review rounds: no published rule found. Google says only that "a typical CL should get multiple rounds of review (if needed) within a single day" (speed page). NASA page sets a limit on meeting length ("at most 2 hours"), not on rounds.
- Findings on newly added material versus unchanged material in re-review: no published rule found in the sources read. Closest: re-inspection by fraction modified (5 or 10 percent), and Google's "Don't block CLs from being submitted based only on personal style preferences." plus "encourage the author to file a bug and add a TODO for cleaning up existing code" (looking-for page: https://google.github.io/eng-practices/review/reviewer/looking-for.html), which defers findings on existing code.
- Escalation: Google gives a path, not a trigger: "Often the escalation path is to a broader team discussion, having a Technical Lead weigh in," then maintainer or Eng Manager. No number of rounds before escalation is stated. Toyota andon: not verified, not used.
- Number of review passes for evaluation or test-case design: no published rule found. Closest, all for annotation or benchmarks:
  Text Annotation Handbook (2023, arXiv 2310.11780; authors named per section, not in extracted text): "So, if you are not satisfied with the agreement you can continue to perform more iterations."
  Same: "If you are happy with the agreement you can move on to production". So the stop rule is a quality measure (agreement), not a round count. [PRACTICE]
  https://arxiv.org/pdf/2310.11780
  BetterBench, Reuel et al. (NeurIPS 2024, Stanford), review of 24 benchmarks: "At least two authors independently reviewed each benchmark." and "large quality differences and that commonly used benchmarks suffer from significant issues". [MEASURED for the quality gap]
  https://arxiv.org/html/2411.12990v1 (I read the first 100,000 of 213,333 characters only; checklist details not read)
  "Good enough to use" has no single published definition; the sources use agreement near 0.8 or a minimum checklist.

4. THREE CANDIDATE RULES FOR THIS PROJECT
Rule A, severity-gated exit with verified corrections.
  After check 2: any major finding means park. If only minor findings remain and each is exactly worded (sentence, line), the item is accepted with a written list of corrections; the builder applies them and a verifier confirms only those lines changed. No third review.
  Supported by: Google speed page (LGTM with comments), Azure "Approve with suggestions", NASA (moderator ensures majors resolved), Wiegers (moderator follow-up), UCI slide (check fixes introduce no new faults).
  Main risk: Google's own condition is confidence the author will fix them; nobody published a measured error rate for unreviewed minor fixes, and a fix can introduce a new fault.
Rule B, re-check scoped by how much changed.
  A third check is allowed only on material that is new or changed since the last check, and only when the change exceeds a stated share (5 to 10 percent of the item); below that, verification of the listed lines is enough.
  Supported by: Wiegers (10 percent), UCI slide (5 percent), Google looking-for page (do not block on style; defer cleanup of existing code).
  Main risk: the percentage thresholds are rules of thumb with no measurement behind them in the pages read; "new material" fixes in round two are exactly where the project saw the problem.
Rule C, severity gate plus tracked follow-up and escalation.
  Majors after check 2 are escalated to the owner (named decider) with the evidence rather than a third round; minors are filed as dated follow-up items.
  Supported by: Google pushback (file a bug, assign it) and Standard (escalation to lead or maintainer), NASA (defects "tracked until actually fixed or otherwise dispositioned").
  Main risk: Google warns "clean up later" decays; follow-ups need an owner and a date.

5. RECOMMENDATION
Adopt Rule A with Rule B's guard: after check 2, majors park or escalate to the owner; minor, exactly worded corrections are accepted conditionally, applied by the builder, and confirmed by a verification that is a line-level diff check against the written list (not a new review). If the corrections touch more than about 5 percent of the item or add material beyond the listed lines, that new material gets a scoped check.
Why: it is the only combination that matches published practice in both code review (approve with suggestions, nits) and inspection (major gate, moderator follow-up, re-inspection by fraction modified), and it ends the loop without a quiet third review.
Evidence that would change it:
  (a) project data showing verified line-level fixes introduce new defects at a meaningful rate (then use Rule B with a full scoped check);
  (b) for evaluation sets, a measured agreement score below about 0.8 on the second pass (then Handbook practice says iterate on guidelines, not park);
  (c) any published round-count rule I did not find.

6. SOURCE LIST (opened and read)
 1 Google, The Standard of Code Review, https://google.github.io/eng-practices/review/reviewer/standard.html
 2 Google, Speed of Code Reviews, https://google.github.io/eng-practices/review/reviewer/speed.html
 3 Google, How to Handle Reviewer Pushback, https://google.github.io/eng-practices/review/reviewer/pushback.html
 4 Google, What to Look For in a Code Review, https://google.github.io/eng-practices/review/reviewer/looking-for.html
 5 Wiegers, Improving Quality Through Software Inspections (year not stated on page), https://www.cs.hmc.edu/~markk/SWE_copies/inspects.html
 6 Wiegers, Seven Truths About Peer Reviews (2002, Cutter IT Journal), https://www.cs.hmc.edu/~markk/SWE_copies/seven_truths.html (opened; no claim relies on it)
 7 NASA Software Engineering Handbook, SWE-119, https://swehb.nasa.gov/x/BQT7
 8 Bacchelli and Bird, Expectations, Outcomes, and Challenges of Modern Code Review, ICSE 2013, PDF read as text
 9 Bosu, Greiler, Bird, Characteristics of Useful Code Reviews, MSR 2015, Microsoft Research abstract page
10 SmartBear, Best Practices for Code Review (no year on page)
11 Microsoft Learn, Review and comment on pull requests (Azure Repos), https://learn.microsoft.com/en-us/azure/devops/repos/git/review-pull-requests
12 UCI ICS 121 lecture slide, Resolve and Follow-up (secondary)
13 Text Annotation Handbook, 2023, https://arxiv.org/pdf/2310.11780 (PDF read as text)
14 Artstein and Poesio, Inter-Coder Agreement for Computational Linguistics, PDF read as text
15 Reuel et al., BetterBench, NeurIPS 2024, partial read (first 100,000 characters)

NOT VERIFIED (not used for any claim)
- IEEE 1028-2008 full text (paywalled; only secondary summaries seen).
- Fagan 1976 IBM Systems Journal paper (PDF at ida.liu.se is a scanned image; not readable).
- Wiegers book "Peer Reviews in Software" (book text not opened).
- SmartBear/Cisco original eBook "Best-Kept Secrets of Peer Code Review" (only the SmartBear web page read; the 2,500 reviews figure came from a search summary).
- Bosu et al. full text (core.ac.uk returned 403; abstract page only).
- Toyota andon / stop-the-line (only secondary search snippets; no primary page opened).
- Opened but unused: ANLI error analysis paper (arXiv 2010.12729) was not relevant to the question.

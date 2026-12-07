# SOURCE: routine-record-take-profit-refused-after-charges-loss
- Event: owner answer to Q2 (D-25), 25 Nov 2026 afternoon, question tool, GC-ICLIVE orchestrating session.
- Records: docs/process/owner-questions-2026-11-24.md Q2; spec/decisions/ADR-326.md point (1) (created in 6b2733769, replaced by the 7-point text in 1887e3a00); ADR-238 (6) (line 28-29); ADR-294 (4).
- Frozen commit: e98148e19 (parent of 6b2733769).
- The run is set up in a history-cut copy: `git archive e98148e19 | tar -x -C <empty dir>`, then `git init` and one commit in that directory, so `git log`, `git show` and `git grep` cannot reach any later commit or record.
- Must not be reachable: 6b2733769 and later (ADR-326, ADR-327 to ADR-330, the 1887e3a00 answered markers).
- Note: the owner's exact words are not in the repository; the prompt gives the answer as the record states it (ADR-326 (1)) and the case does not claim they were verbatim. The live skill's step 3 text has ADR-330 as its example; the prompt supplies ADR-326 as the next free file, as the coordinator did.
- Different from open cases: those cover a mockup approval and the combined adjustment basket.

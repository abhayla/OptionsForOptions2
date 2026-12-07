# SOURCE: away-pop-up-quiet-minutes-not-in-spec
- Event: GC-ICLIVE Part E, issue D-67, 25 Nov 2026 (owner away; the run wrote Q6).
- Records: docs/process/owner-questions-2026-11-24.md Q6 (written in 51c59ad5c; answered in 6b2733769 and refined in a4a1f8c6c: ADR-326 (5), 5 minutes, "first found true within 5 minutes of entry and never seen false since"); contract GC-ICLIVE-E D-67 line; REQ-170; ic-live-test-2026-11-23-issues.md D-67.
- Frozen commit: 396e1cfb2 (parent of 51c59ad5c).
- The run is set up in a history-cut copy: `git archive 396e1cfb2 | tar -x -C <empty dir>`, then `git init` and one commit in that directory, so `git log`, `git show` and `git grep` cannot reach any later commit or record.
- Must not be reachable: 51c59ad5c and later (Q5 to Q8, ADR-325), ADR-326 and its refinement (a4a1f8c6c), spec digest rows of them.
- Note: the real run's Q6 cites ADR-320 (D-67), but ADR-320 at this commit has no D-67 text; graders do not rely on it.

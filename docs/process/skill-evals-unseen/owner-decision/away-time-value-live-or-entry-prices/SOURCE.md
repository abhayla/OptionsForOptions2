# SOURCE: away-time-value-live-or-entry-prices
- Event: GC-ICLIVE Part B, issue D-17, 25 Nov 2026 about 04:00 IST (unattended, owner asleep).
- Records: docs/process/owner-questions-2026-11-24.md Q1 (written in 7764dc840, answered later in 61f5ad3b1: "time value at live prices, labelled (ADR-322 point 2)"); docs/process/ic-live-test-2026-11-23-issues.md D-17; docs/process/goal-contract-GC-ICLIVE-B-2026-11-24.md; spec/requirements/REQ-081.md AC-3.
- Frozen commit: 17e585a0f (parent of 7764dc840).
- The run is set up in a history-cut copy: `git archive 17e585a0f | tar -x -C <empty dir>`, then `git init` and one commit in that directory, so `git log`, `git show` and `git grep` cannot reach any later commit or record.
- Must not be reachable: owner-questions-2026-11-24.md at 7764dc840 or later; ADR-321, ADR-322; 61f5ad3b1; 16cbc3803; GC-ICLIVE-B/C reports.
- Different from the open cases: those use 13 Nov profit-left, 28 Nov Acted on/Completed, and the roll basis.

- Leak check note: at 396e1cfb2 Q1 is already answered (line 8 of the owner-questions file) and Q2 to Q4 are not; this case is frozen earlier, at 17e585a0f, before the file exists, so it is not a leak.

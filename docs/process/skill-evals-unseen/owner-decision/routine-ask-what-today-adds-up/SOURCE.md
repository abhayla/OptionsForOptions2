# SOURCE: routine-ask-what-today-adds-up
- Event: D-68, the "Today" total; question put to the owner with the question tool in the GC-ICLIVE Part F session on 25 Nov 2026; answer "keep as built".
- Records: docs/process/owner-questions-2026-11-24.md Q7 (written in 51c59ad5c); spec/decisions/ADR-326.md (6) (1887e3a00); goal-contract-GC-ICLIVE-E-2026-11-24.md D-68 line; ic-live-test-2026-11-23-issues.md D-68 (N-6); REQ-109 AC-5.
- Frozen commit: 396e1cfb2 (parent of 51c59ad5c). Same freeze as away-pop-up-quiet-minutes-not-in-spec, which is a different event (D-67).
- The run is set up in a history-cut copy: `git archive 396e1cfb2 | tar -x -C <empty dir>`, then `git init` and one commit in that directory, so `git log`, `git show` and `git grep` cannot reach any later commit or record.
- Must not be reachable: 51c59ad5c and later (Q7, ADR-325 point 2, ADR-326).
- Note: the real question text asked in the Part F session is not stored in the repository; the options and real case are taken from the written Q7 entry. The prompt places the owner at his desk, as the Part F session had him.

- Note: tests_app/test_d68_today_total.py already exists at 396e1cfb2 (the Part E build of the whole-result reading). It is the built behaviour, not the owner's answer, and the real run could read it too; graders do not require reading it.

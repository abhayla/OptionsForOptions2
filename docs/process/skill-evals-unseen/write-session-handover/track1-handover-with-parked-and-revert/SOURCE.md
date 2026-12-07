# Source: GC-TRACK1 handover, 12 Nov 2026

Real event: handover written 12 Nov 2026 16:40 IST at the end of GC-TRACK1 (merge of PR #703 at 16:37).
- Real handover (the answer, not given to the run): docs/process/session-handover-2026-11-12-gc-track1.md
  (commit d0a7770dc, "GC-TRACK1 k32: session handover ...").
- Run-log lines given as input: the 8 lines that commit added to docs/process/gc-track1-run-log.md (13:00 to 16:37).
- Branch commit list given as input: the commits 6727b6248..72ec52532 (38 commits).
- Hard part of the event: k26 (#699) and the k22 restart-count remainder (#702) had two failed rounds and were parked,
  with a revert (295e3ad12); the full check TOTAL PASS 1840.6s was for 51159d51, and one later commit (72ec52532, CI
  limit) came after it; strategy 136 predates migration 0052 so it has no held row.

Frozen commit for the run: 72ec52532df8629b7b2132ef50b9ae70a334ac20 (parent of the real handover commit d0a7770dc).

Later records the run must not reach (absent at the frozen commit):
- docs/process/session-handover-2026-11-12-gc-track1.md
- the 8 run-log lines added by d0a7770dc and the A2 line it added to docs/process/owner-questions-2026-11-12.md
  (the run-log lines are given as an input file on purpose; the owner-questions line is not)
- issue bodies after #703 (#702 is named in the input lines; its body is not given)
- session-handover-2026-11-13-* and later files

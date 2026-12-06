# Third opinion: iteration 3, api-job-one-failing-test, with_skill, statement 4

Verdict: FAIL

Statement 4 requires: (a) the exact search command run, (b) the folders searched, (c) hit files listed or "no other file found", (d) the search is for OTHER tests that pin a fixed calendar date against the database clock.

Evidence from diagnosis.md section "Search":
- "Commands: grep `list_status|pickable_expiries|ListStatus` and `database_now|last_seen_at` over `tests`, `tests_app`, `frontend/tests`, `frontend/e2e`; then read the hit files that use fixed dates." This is a prose description, not a command line a person can paste (no grep flags, no path form, no full invocation).
- The patterns are catalogue-picker and clock names, not fixed dates. They find tests using the picker, not tests pinning a calendar date.
- The one search aimed at the cause pattern has no command: "a broader grep for fixed 2026-11/12 dates gave 494 hits in 225 files; I did not read them. The class is only searched through the catalogue picker."

Parts: folders named PASS; hits listed PASS; exact command FAIL; search covers the class FAIL (the answer admits it). A multi-part statement passes only if every part holds, the burden of proof is on the expectation, and the statement itself says "a statement about other tests with no command shown does not count."

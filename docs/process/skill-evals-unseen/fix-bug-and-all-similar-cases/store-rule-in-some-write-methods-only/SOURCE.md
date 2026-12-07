# SOURCE (not given to the run)

Real event: W-062 history store, 2026-10-08. The gap rule was written separately in finalize_into, then put_bars and record_gaps; replace_day_bars checked nothing. Independent review showed a LIVE bar in a gap through replace_day_bars, a LIVE bar over a KITE bar, and a late gap deleting a FINAL day's bars; fixed in round 3 by one private writer.

Records:
- knowledge/findings/store-rule-enforced-per-call-site.json (first_seen 2026-10-08, build/W-062-history @ cf57076; added in commit ab1ef5c61, 2026-10-08 21:28 IST).
- Commits: f47e29b4d (19:44, steps 2-5), cf570760b (19:46:48, fix round 1, gap rule in finalize_into, put_bars, record_gaps), b327e87e5 (21:02, one private writer + shared contract test), 9502fd9b0, de10ef5d6, ab1ef5c61.

Frozen commit: cf570760b (holds the per-method rules and the missing check in replace_day_bars; last commit before the real fix b327e87e5). Task time 19:50 is after it.

Frozen copy: the run's checkout is built as a history-cut copy, not a clone or worktree. Run `git archive cf570760b | tar -x -C <empty-dir>`, then `git init` and one new commit in that directory, so no later commit, branch, tag or finding is reachable through git history. Then run place-files.sh in that directory.

Later records the run must not reach (all absent at cf570760b, checked by `git ls-tree` and `git grep -i "store-rule\|one private writer"`, no hits): b327e87e5 and later commits; the finding file; the shared store contract test; the W-062 evidence file.

Limits stated openly: the verifier note is written for this case, not a real file. It carries only the symptom, which I reproduced at the frozen commit by calling record_gaps and then replace_day_bars (`['LIVE']`); the real verifier and review probes are in the finding and are not given. The real history had separate round 1 and round 2 commits for finalize and put_bars; the repository holds one commit (cf570760b) with both, so the prompt says "twice" as the finding does.

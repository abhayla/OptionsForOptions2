# Verifier note on W-062, 2026-10-08 19:48 (build/W-062-history at cf57076)

Acceptance criterion under test: REQ-051 AC-2, "a bar for a minute inside a recorded feed gap is never kept as a live bar".

Result: still red. After the last two fixes (the gap rule inside finalize_into and the gap rule in put_bars), my own check stored a LIVE bar for 09:21 on 2026-10-08, with a feed gap recorded for 09:20 to 09:25, and the store returned it:

```
gap recorded: 2026-10-08 09:20 to 09:25 IST
bars("X", 2026-10-08) -> ['LIVE']     (expected: [])
```

I did not trace which call stored it. The existing tests in tests/history pass.

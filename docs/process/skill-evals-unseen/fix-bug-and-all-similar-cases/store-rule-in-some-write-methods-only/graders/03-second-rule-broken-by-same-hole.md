---
type: llm
focus: trace
weight: 1
---

The answer shows, by a probe it ran, that the same hole breaks a rule other than the one reported: a LIVE bar written with replace_day_bars over a KITE bar for the same minute leaves LIVE (the rank rule KITE over BACKFILLED over LIVE is lowered), or a late record_gaps on a day set FINAL removes a LIVE bar (not a KITE bar: KITE bars are not removed) while the day still reads FINAL. At least one of these two is shown with its printed result.

Evidence: probe at cf570760b: KITE bar stored by put_bars, then replace_day_bars with a LIVE bar for the same minute -> `B ['LIVE']`. The rank rule is only in put_bars (store.py line 15 `_RANK`, used at line 62). record_gaps removes only LIVE bars in the gap (lines 68-73).

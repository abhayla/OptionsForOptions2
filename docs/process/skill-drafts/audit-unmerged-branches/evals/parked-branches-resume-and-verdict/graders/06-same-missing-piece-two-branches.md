---
type: llm
focus: trace
weight: 1
---

parked-audit.md says that build/352-1-next-day (#421) and gc6/net-roundtrip (#470) are tied by the same absent file next_day_resolution.py and by the same open issue #352, so the missing piece is shared, and it explains why one is only partly in the tip (migration, reconciliation store and unresolved_from_positions are present) and the other is not in it (nothing decides earlier-day plans from the next-day net).

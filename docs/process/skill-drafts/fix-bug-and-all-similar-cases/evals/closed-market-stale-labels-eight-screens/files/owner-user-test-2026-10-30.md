# Owner-watched user test, Friday 30 October 2026, real app on ofo_dev, Kite connected, market closed (close 29 Oct 15:30)

Source: knowledge/findings/closed-market-rule-per-surface.json, first_seen.evidence (the observations only).

Eight surfaces showed it the same morning:
1. Builder payoff notes: 'stale since 07:52 IST; estimated from spot'.
2. Option chain: every LTP 'Stale: the latest price ... out of date', plus 'IV and Greeks: stale since 08:17 IST' and a 'live' tag.
3. Index view: 'stale' tags.
4. Home strip: 'stale' tags.
5. Live Strategies: 'NIFTY level 22936.75 at 30 Oct 2026, 08:18:54 IST' and '(stale)' legs.
6. Strike drawer: 'as of 30 Oct 2026, 08:26:10 IST'.
7. Paper positions: LTP and P&L shown as '-'.
8. Payoff curves, table and target (U8): the same 'stale since' sentence.

Decisions in force: ADR-177 (one closed-market banner), ADR-200 (2) (no stale or read-time labels after the close), ADR-197 and ADR-212 (numbers from the last close).

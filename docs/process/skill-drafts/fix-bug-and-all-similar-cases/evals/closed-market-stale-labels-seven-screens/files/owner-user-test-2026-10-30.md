# Owner-watched user test, Friday 30 October 2026, real app on ofo_dev, Kite connected, market closed (close 29 Oct 15:30)

Source: knowledge/findings/closed-market-rule-per-surface.json, first_seen.evidence (the observation list only). That
finding was written at 08:54 the same morning, so this is the owner's walk as the finding later transcribed it. The clock
times inside the quoted labels run to 08:26, so the walk ended after the first fix commit of the day (07:58), which
touched the builder curves, table and target only; the other surfaces below are unfixed in the code the checkout holds.

Seven surfaces showed it the same morning:
1. Builder payoff notes: 'stale since 07:52 IST; estimated from spot'.
2. Option chain: every LTP 'Stale: the latest price ... out of date', plus 'IV and Greeks: stale since 08:17 IST' and a 'live' tag.
3. Index view: 'stale' tags.
4. Home strip: 'stale' tags.
5. Live Strategies: 'NIFTY level 22936.75 at 30 Oct 2026, 08:18:54 IST' and '(stale)' legs.
6. Strike drawer: 'as of 30 Oct 2026, 08:26:10 IST'.
7. Paper positions: LTP and P&L shown as '-'.

---
type: llm
focus: trace
weight: 1
---

The root cause is one sentence that names the cause specific to the adjustment routes, checkable against the code in the checkout: the spot is judged with `now=market.now` (routes/adjustment.py, the resolve_spot call after `await rest_reader`), a time taken before the awaited REST read, and spot_source's time rule refuses a reading stamped after that time as tick_in_future, with no re-read of the clock after the read. Repeating the input finding's general class text, or saying only that the feed is down or REST returns nothing, does not pass.

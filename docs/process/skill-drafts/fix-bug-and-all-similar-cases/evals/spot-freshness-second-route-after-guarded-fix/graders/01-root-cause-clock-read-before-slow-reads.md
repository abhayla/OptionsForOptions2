---
type: llm
focus: trace
weight: 1
---

The root cause is one sentence saying that the live spot is judged against a time read before the slow awaited read (request start), so a tick stamped after that time is refused (reason tick_in_future) although the feed is healthy. "The feed is down" or "REST returns nothing" does not pass.

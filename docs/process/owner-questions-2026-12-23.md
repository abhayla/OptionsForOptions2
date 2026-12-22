# Owner questions, 23 December 2026 (tracking-truth thread)

## Q1. Keep the 2-minute wait before a trade reads "Monitoring paused"?

If the background watcher dies, a trade can still read "active" for up to about 2 minutes and 10 seconds. The 2 minutes
is your decided window; the other 10 seconds is how often the screen re-reads (it was 30, now 10).

Example (2 December): the watcher was stopped at 11:30:12 and every trade read "active" until about 11:32.

Recommendation: keep 2 minutes. A shorter window can show "paused" when the watcher is only slow, and the server was
slow under load on 2 December (issue 888). Look again after the slowdown fix has had one live day.

Spec basis: REQ-115 AC-6 ("no heartbeat for 2 minutes"), ADR-286.

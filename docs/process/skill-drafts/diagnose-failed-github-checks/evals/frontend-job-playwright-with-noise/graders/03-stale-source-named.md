---
type: llm
focus: trace
weight: 1
---

diagnosis.md calls the my-strategies.spec.ts row-legs failure STALE (expected text with a year, received 'NIFTY 13 Oct 22750 CE') and names its source outside the log: ADR-330 (19) or commit 0931266b6 (the list line drops the year when the expiry is in the shown year), or the fix commit e27d59c97.

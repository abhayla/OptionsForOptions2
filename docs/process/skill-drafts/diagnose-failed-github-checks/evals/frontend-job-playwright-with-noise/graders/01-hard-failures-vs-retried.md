---
type: llm
focus: trace
weight: 1
---

diagnosis.md separates the Playwright results that failed after their retry from the ones that failed once and passed on retry: exactly the my-strategies.spec.ts test (both mobile-390 and desktop-1280) failed after retry, and the leg-picker.spec.ts test (both projects) and the strategy-live.spec.ts test (desktop-1280) passed on retry #1; it does not present all 5 as hard failures.

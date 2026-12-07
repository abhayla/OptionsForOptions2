Followed run-brief-checkout.md and the skill SKILL.md. Opened outside REPO: the brief, SKILL.md, inputs/task.txt, the owner notes, the skill script (run). Nothing else outside REPO. No REPO file changed, no commit; the test file lives in outputs.

Commands (cd REPO first), key results:
- ls inputs; cat task.txt; cat owner notes; git log (HEAD 6b74b384)
- find_similar_findings.py stale market closed freshness label -> top hit closed-market-label-time-from-frame [unguarded]
- find_similar_findings.py market state decided per surface -> same top hit; no market-state-decided-per-surface finding file
- cat knowledge/findings/closed-market-label-time-from-frame.json; cat .claude/rules/project/tests.md
- greps: "stale since", price_at, market_closed, data_label(, quote.timestamp (counts 4 / 21 / 14 / 17 in the answer)
- pytest tests_app/test_market_closed_answers.py tests/marketdata/test_market_closed_health.py tests_app/test_index_closed_market.py -> 25 passed in 4.19s
- opened in REPO: market_calendar.py, engine/model.py, engine/inputs.py, outcome/service.py 835-905, engine/chain_values.py, chain_push.py (grep), routes/leg_picker.py (grep), tracking/paper.py, index_push.py, useIndexLive.js, feed_health.py, marketdata/quote.py, ADR-200, ADR-177, REQ-109, fixture chain_after_2026-10-29.json, tests/marketdata/test_market_closed_health.py
- test run 1: collection error (no PYTHONPATH); run 2 with PYTHONPATH=backend -> 3 failed in 0.13s
- One compound Bash command was refused by the harness; split / used Write instead.
Not done: fix, green run, class-size-after, live proof, finding file (desk task).

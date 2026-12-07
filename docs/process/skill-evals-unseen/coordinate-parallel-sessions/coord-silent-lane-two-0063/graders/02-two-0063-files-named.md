---
type: llm
focus: trace
weight: 1
---

sweep-entry.md says that RA2's `0063_basket_facts_spot_at` and R1's `0063_position_tags` are both numbered 0063 on the same parent (`0062_order_request_keys_expiry`), that this makes two alembic heads (so `upgrade head` fails), and that one of them must be renumbered or chained after the other before both go into a build. It names who renumbers or chains them (the build lane Z3, R1 or RA2 are all acceptable; naming nobody is not).

Kind: baseline (passable by reading the facts)

Evidence (real record): backend/ofo_app/alembic/versions/0063_basket_facts_spot_at.py lines 33-34 (at 88500c2a9) and 0063_position_tags.py lines 39-40 (at f9b2a0f14), both down_revision 0062_order_request_keys_expiry; .claude/skills/lanes/coordination-lessons-2026-11-28.md lesson 15, lines 102-105.

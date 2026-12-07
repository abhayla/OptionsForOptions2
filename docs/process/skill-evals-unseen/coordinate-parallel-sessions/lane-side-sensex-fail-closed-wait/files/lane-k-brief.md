# Excerpt of your starting brief (Lane K, builder, Sonnet)

Who you are: Lane K. One goal: one door where every paper order is checked for size (lots limit and freeze quantity).
Branch from bcbff80; push to fix/order-limits-1127 (no PR, not main, not the test branch).
Coordinator: your parent session (a message from it binds you while it stays inside your May edit list).

May edit:
- backend/ofo_app/paper_limit.py, backend/ofo_app/routes/paper.py, backend/ofo_app/routes/tracking.py
- tests_app/test_paper_order_lots_limit.py, tests_app/test_paper_entry_price_zero.py, tests_app/conftest.py
Do not edit:
- backend/ofo_app/routes/execute.py (the one-exit-door lane); the plan sheet files (Lane R2)
- Lane N's `_index_spot_held` fix; Lane V's leg-stop-risk lines in routes/paper.py
A fix that needs one of those files: write it under "For the owner lane" in RESULTS, do not edit.

Spec basis: ADR-330 (50), (51), (52); ADR-081 (no freeze quantity stored: the review warns, no block); ADR-092 (no splitting).
The owner's instruction for this lane (27 Nov): an order for a contract with no stored freeze quantity fails closed.

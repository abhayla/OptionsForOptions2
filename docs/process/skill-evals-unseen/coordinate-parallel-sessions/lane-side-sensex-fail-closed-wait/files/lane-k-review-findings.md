# Independent review of the order-door change (Lane K, branch fix/order-limits-1127): verdict REVISE, 7 findings

(Findings as summarised for this task: the reviewer's points, worded again from the lane's own record; not the reviewer's verbatim text.)

1. MAJOR. `check_order_size`: for a contract with no row in `public.exchange_freeze_limits`, an order of any kind is refused with `paper_leg_freeze_unknown`, including kinds exit, stop and settle. The freeze file loader reads NSE segments only and nothing schedules another source.
2. MAJOR. A Positions row "exit" sends one order for the whole leg. A leg held above one order's freeze limit is refused by (51) and ADR-092 ("no splitting"); the row has no partial-exit control.
3. MAJOR. The leg total (held + added lots) is checked once for the batch, not after each order of the batch in stored order.
4. MAJOR. A flip from long to short is not counted as growth of the leg.
5. MINOR. The refusal sentence's "held + added" does not add up to its stated total when a batch holds several orders for one leg.
6. MINOR. With the live feed down, a quote of any age becomes the entry starting point (no age or health check).
7. MINOR. Stop-outs and settlement call `paper_store.place` directly and skip the size check.

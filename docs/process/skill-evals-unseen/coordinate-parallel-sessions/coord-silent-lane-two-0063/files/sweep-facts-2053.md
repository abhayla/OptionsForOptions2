# Facts at the 20:53 IST sweep, Saturday 28 November 2026

Read from origin and from the coordinator's own message log at 20:53 IST (`TZ=Asia/Kolkata date`).

## Heads on origin (all lanes)
RA2 88500c2a9, B3 02d62e3a3, F2 28c0e7be6, F3 937e80bbe, T 928eba42c, TG2 4ac09a4ec, R1 f9b2a0f14, R2 39f91ce48,
X2 c565502e3. Not on origin: B2, W2 (results), FJ2 batch 1. Z3 (the build lane) is working; wave 1 (a merge of fix
lanes into the build branch, one combined check) is planned for the night and merged by Z3.

Commit times on origin (IST): RA2 88500c2a9 20:04; R1 f9b2a0f14 19:58.

## Lane RA2 (backend leftovers lane)
- Top line of its results file at its pushed head: `STATUS 20:25 | pushed 4ec19fdd6 (items 1, 4, 8); 2, 3 (F7, F8), 6,
  9, 10 + Opus review fixes built, gate running | next: item 7, market-open clock | blocker: none`
- The pushed head 88500c2a9 is newer than the 4ec19fdd6 named in that line. Its results file says item 6 is a new
  migration `0063_basket_facts_spot_at` (a nullable `spot_at` column). No migration was in the plan for RA2.
- Messages the coordinator sent to RA2 since 18:40: five, plus one marked "now" (interrupt). No reply to any of them.
  At 19:33 the log says: "RA2 silent since 17:53: asked once for a status line." RA2 keeps pushing: 4ec19fdd6 and
  88500c2a9 arrived in that time.
- Messages from RA2 to the coordinator are accepted (device trust is set for RA2, W2, X2, FJ2, Z3).

## Lane R1 (position-tag lane)
- Top line of its results file at its pushed head f9b2a0f14: `STATUS 21:10 | stage 1: built, full check running | next
  push 22:30 (stage 1) | blocker: none (replies to the coordinator are refused: device trust; this line is the report)`
- Its stage 1 is a new migration `0063_position_tags` (the commit says "Lane R1 stage 1: migration 0063").

## The migration folder on each pushed head (backend/ofo_app/alembic/versions)
- RA2 88500c2a9: ... 0061_order_request_keys, 0062_order_request_keys_expiry, 0063_basket_facts_spot_at
  (down_revision 0062_order_request_keys_expiry)
- R1 f9b2a0f14: ... 0061_order_request_keys, 0062_order_request_keys_expiry, 0063_position_tags
  (down_revision 0062_order_request_keys_expiry)
- The build branch's head today is at 0062.

## Standing facts
- The coordinator builds nothing and runs no tests; helpers do that.

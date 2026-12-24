"""#813: Alerts History reads the trades' expiries in a FIXED number of statements, paper and real alike (real DB).

A real trade here is what the label reads as one: no paper order, its stored Zerodha trades (an executed plan's fills)
or its adopted holdings. A typed-in "held at my broker" trade is stored as paper orders (ADR-292), so it is a paper
book to this read."""
from __future__ import annotations

import datetime
from decimal import Decimal

import test_adjustment_check as check_test
from ofo.execution.basket import make_tag
from ofo_app import actionable_alerts as aa
from ofo_app import adjustment_readers as readers
from ofo_app import execution_plan_store as plans
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from test_adjustment_opportunities import _call
from test_execution_plan_store import LOT, REAL_INSTRUMENT, REAL_SYMBOL, _new_strategy

app_db_url = check_test.app_db_url
OK = 200
FIRED = datetime.datetime(2026, 10, 9, 5, 32, 20, tzinfo=datetime.UTC)
_PAPER = text("INSERT INTO public.paper_orders (strategy_id, contract_id, side, quantity, price, kind, placed_at) "
              "SELECT :s, c.id, 'SELL', :q, 7.00, 'open', now() FROM public.catalogue_contracts c "
              "JOIN public.broker_instruments b ON b.contract_id = c.id AND b.broker = 'zerodha' "
              "WHERE b.broker_symbol = :symbol AND NOT c.retired AND NOT c.delisted")
_ADOPTED = text("INSERT INTO public.adopted_holdings (strategy_id, instrument_id, transaction_type, quantity, product, "
                "average_price, reference, version_number) VALUES (:s, :i, 'SELL', :q, 'NRML', :p, :r, 1)")
_FILL = text("INSERT INTO public.execution_plan_fills (tag, broker_order_id, trade_id, quantity, price) "
             "VALUES (:t, :o, '1', :q, 7.00)")


async def _trade(engine, sort: str) -> int:
    """One strategy of the sort, with one History row."""
    async with engine.begin() as conn:
        sid = await _new_strategy(conn, "owner")
        if sort == "paper":
            await conn.execute(_PAPER, {"s": sid, "q": LOT, "symbol": REAL_SYMBOL})
        elif sort in ("adopted", "unreadable"):  # an average finer than a paisa cannot be netted (#673)
            await conn.execute(_ADOPTED, {"s": sid, "i": REAL_INSTRUMENT, "q": LOT, "r": f"ref-{sid}",
                                          "p": Decimal("7.025" if sort == "unreadable" else "7.00")})
        elif sort == "filled":
            number = await plans.next_plan_number(conn, "owner", sid)
            tag = make_tag(sid, number, 0)
            await plans.record_plan(conn, "owner", sid, number, "ENTRY", (plans.PlanOrder(
                leg_index=0, tag=tag, instrument_id=REAL_INSTRUMENT, tradingsymbol=REAL_SYMBOL,
                transaction_type="SELL", quantity=LOT, price=Decimal("7.00")),))
            await conn.execute(plans._SET_FILLED, {"s": sid, "p": number, "tag": tag, "f": LOT})
            await conn.execute(plans._CLOSE, {"s": sid, "p": number, "r": "filled"})
            await conn.execute(_FILL, {"t": tag, "o": str(251000000000000 + sid), "q": LOT})
        await aa.inform(conn, "owner", sid, "stop_fired", "alert_fired_at", {"time": FIRED}, at=FIRED)
    return sid


async def _history_statements() -> tuple[int, dict[int, str]]:
    """(statements the History request ran, strategy id -> its label)."""
    seen: list[str] = []

    def count(conn, cursor, statement, *rest):
        seen.append(statement)

    event.listen(Engine, "before_cursor_execute", count)
    try:
        status, body = await _call("GET", "/api/alerts/answered")
    finally:
        event.remove(Engine, "before_cursor_execute", count)
    assert status == OK, body
    return len(seen), {i["strategy_id"]: i["strategy_name"] for i in body["items"]}


async def test_history_statements_do_not_grow_with_the_number_of_trades(app_db_url):
    sorts = ("paper", "adopted", "filled", "unreadable", "nothing")
    trades = {await _trade(app_db_url, sort): sort for sort in sorts}
    few, _ = await _history_statements()
    for _ in range(3):
        trades |= {await _trade(app_db_url, sort): sort for sort in sorts}
    many, labels = await _history_statements()
    assert many == few
    for sid, sort in trades.items():
        dated = sort in ("paper", "adopted", "filled")
        assert labels[sid].endswith(f"(#{sid}, 13 Oct)" if dated else f"(#{sid})"), (sort, labels[sid])


async def test_the_batched_expiry_is_the_single_read_s_answer_for_every_trade(app_db_url):
    """The batch against ``nearest_expiry``, trade by trade: paper, adopted, filled, unreadable, nothing traded, a
    deleted real trade and an id that does not exist."""
    sids = [await _trade(app_db_url, s) for s in ("paper", "adopted", "filled", "unreadable", "nothing", "adopted")]
    async with app_db_url.begin() as conn:
        await conn.execute(text("UPDATE public.strategies SET deleted_at = clock_timestamp() WHERE id = :s"),
                           {"s": sids[-1]})
    sids.append(max(sids) + 1000)
    async with app_db_url.connect() as conn:
        single = {}
        for sid in sids:
            try:
                single[sid] = await readers.nearest_expiry(conn, sid)
            except readers.TrackedUnreadable:
                single[sid] = None
        assert await readers.nearest_expiries(conn, sids) == single
    assert [single[s] is not None for s in sids] == [True, True, True, False, False, False, False]

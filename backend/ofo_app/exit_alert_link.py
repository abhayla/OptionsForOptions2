"""Which alert a closing paper exit was started from (issue 822; table of migration 0072).

The link is written only by the order door, when its own request answered the alert
(``actionable_alerts.answer_by_exit`` said so); nothing here works it out from times. No link reads as today:
"your exit"."""
from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

log = logging.getLogger(__name__)
_INSERT = text("INSERT INTO public.paper_exit_alert_links (order_id, strategy_id, alert_id) "
               "VALUES (:order_id, :strategy_id, :alert_id)")
#: the alert kinds that are the trade's own plan speaking (``ofo.alerts``)
_FOLLOWED_PLAN = text(
    "SELECT 1 FROM public.paper_exit_alert_links AS l JOIN public.adjustment_suggestions AS g ON g.id = l.alert_id "
    "WHERE l.order_id = :order_id AND l.strategy_id = :strategy_id AND g.kind IN "
    "('plan_loss_stop', 'plan_profit_target', 'plan_rupee_loss', 'plan_rupee_profit', 'plan_time_exit')")


async def record(conn: Any, strategy_id: int, alert_id: int, order_ids: Sequence[int]) -> None:
    """In the exit's own transaction, inside a savepoint: a link that cannot be stored never undoes the exit."""
    try:
        async with conn.begin_nested():
            for order_id in order_ids:
                await conn.execute(_INSERT, {"order_id": order_id, "strategy_id": strategy_id, "alert_id": alert_id})
    except SQLAlchemyError:
        log.error("exit alert link of strategy %s not stored", strategy_id, exc_info=True)


async def followed_plan_alert(conn: Any, strategy_id: int, order_id: int) -> bool:
    return (await conn.execute(_FOLLOWED_PLAN, {"order_id": order_id, "strategy_id": strategy_id})).first() is not None

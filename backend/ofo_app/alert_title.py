"""ADR-330 (19)(b): the ONE function that words the strategy part of every alert title and alert list row.

Spec basis (quoted): "Alert titles and lists carry the trade's number and expiry beside the name, as in 'Short Iron
Condor (#172, 1 Dec)'." The expiry is the NEAREST among the strategy's open legs (Lane P's rule,
``adjustment_readers.nearest_expiry``, paper or real book); no open leg, or a book that cannot be read, prints only the
number ('(#172)'); a strategy with no name shows 'Strategy <id>'. The year is not printed. Text only.

Issue 759: a new alert row keeps the label it fired with (``stored``, first timeline entry ``title``, which the guard
never lets change); ``of_alerts`` shows that one, and works it out when read only for a row that has none.
"""
from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from ofo.errors.explanations import ExplanationText, render_explanation, restore_explanation
from ofo.strategy import stored_form as sf
from sqlalchemy import text

log = logging.getLogger(__name__)
_NAME = text("SELECT name FROM public.strategies WHERE id = :id AND user_ref = :user_ref AND deleted_at IS NULL")
_TEMPLATES = ("alert_strategy_label", "alert_strategy_label_no_expiry")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


async def labels(conn: Any, rows: Sequence[tuple[int, str | None]],
                 unread: set[int] | None = None) -> dict[int, ExplanationText]:
    """strategy id -> "<name> (#<id>, <nearest open-leg expiry as D Mon>)" for (id, stored name) pairs, one batched
    read for the paper trades (W-13), one read each only for a real book: the ONE label of every alert list and title
    (Active, History, the paper alert records).
    Lane J merge 26 Nov: Lane P's second push built the same label in routes/alerts.py; the two are one here, with
    Lane P's rule (the NEAREST expiry among the open legs, paper or real book: adjustment_readers.nearest_expiry) and
    its failure rule. Answer states: stated -> with the expiry; no open leg / book unreadable / not found -> "(#<id>)"
    only, never a guessed date; any failure reading ONE trade -> that row "(#<id>)", logged, the list still answers, and
    its id is added to ``unread`` when the caller gives one."""
    from ofo_app import adjustment_readers as readers  # noqa: PLC0415 - it imports the route modules
    out: dict[int, ExplanationText] = {}
    pairs = dict(rows)
    batch: dict[int, Any] = {}
    try:  # W-13: ONE batched read for every paper trade (two statements whatever the count)
        async with conn.begin_nested():
            batch = await readers.nearest_expiries(conn, list(pairs))
    except Exception:  # noqa: BLE001 - never stop the list: every trade falls back to its own read below
        log.warning("alert label: the batched expiry read failed; each trade is read alone", exc_info=True)
    for sid, name in pairs.items():
        shown = sf.shown_name(name) if name else render_explanation("alert_title_unnamed", id=sid)
        expiry = batch.get(sid)
        if sid not in batch:  # a real book, not this user's, nothing traded, or the batch failed: one read for it
            try:
                async with conn.begin_nested():  # a failed statement rolls back to here
                    expiry = await readers.nearest_expiry(conn, sid)
            except Exception:  # noqa: BLE001 - a label never stops Active, History or the bell (ADR-330 (3)(4))
                if unread is not None:
                    unread.add(sid)
                log.warning("alert label: the expiry of strategy %s could not be read; its number is shown alone", sid,
                            exc_info=True)
        out[sid] = (render_explanation("alert_strategy_label_no_expiry", name=shown, number=sid) if expiry is None
                    else render_explanation("alert_strategy_label", name=shown, number=sid, day=expiry.day,
                                            month=_MONTHS[expiry.month - 1]))
    return out


async def stored(conn: Any, user_ref: str, strategy_id: int) -> str | None:
    """The label to keep on an alert row that is firing now. None (a read failed, the expiry's included, or not this
    user's trade): the row keeps no title and is worded when read, as before; an alert is never lost for its title."""
    try:
        async with conn.begin_nested():
            row = (await conn.execute(_NAME, {"id": strategy_id, "user_ref": user_ref})).one_or_none()
            if row is None:
                return None
            unread: set[int] = set()
            label = (await labels(conn, [(strategy_id, row.name)], unread))[strategy_id]
            return None if unread else str(label)
    except Exception:  # noqa: BLE001 - the same rule as ``labels``: a label never stops an alert
        log.warning("alert label of strategy %s not stored", strategy_id, exc_info=True)
        return None


def _kept(title: str | None) -> ExplanationText | None:
    for template_id in _TEMPLATES if title is not None else ():
        try:
            return restore_explanation(template_id, title)
        except ValueError:
            continue
    return None


async def of_alerts(conn: Any, rows: Sequence[Any]) -> dict[int, ExplanationText]:
    """alert id -> its title: the stored one, else (a row from before issue 759) ``labels`` of its trade now."""
    out = {a.id: kept for a in rows if (kept := _kept(a.title)) is not None}
    rest = [a for a in rows if a.id not in out]
    now = await labels(conn, [(a.strategy_id, a.strategy_name) for a in rest])
    return out | {a.id: now[a.strategy_id] for a in rest}

"""ADR-358, "Give a new trade my active playbook": with the user's setting on, the first paper basket of a trade saves
the user's active playbook of the trade's type, unchanged, as the trade's plan, when that basket by itself is the
complete entry (``is_complete_entry``); a trade built leg by leg gets no plan, as with the setting off.

Spec basis: ADR-295 (1) and ADR-330 (9), (11): nothing is saved on the user's behalf unless he asked for it, and only a
strategy's own plan applies. The narrowest reading of "a new trade": the first paper basket placed while the setting is
on. Never a held position typed in (ADR-292), a real (broker) book, or a later basket; an existing plan is never
overwritten. A playbook the user's own save would refuse (ADR-331 (3), alerts over the roll setting) is not attached.
The setting is off by default, and every failure (unreadable setting, type not known, refused playbook, database) leaves
the trade with no plan, which the screens say ("nothing is watched"); it never stops the order.
"""
from __future__ import annotations

import logging
from collections.abc import Sequence
from fractions import Fraction
from typing import Any, Final

from ofo.adjustment.preferences import ATTACH_ACTIVE_PLAYBOOK

from ofo_app import playbook_store, tracked_contracts, user_preferences_store

log = logging.getLogger(__name__)
_ON: Final = 2  # registry.json choice "On"


def is_complete_entry(saved: Any, book: Sequence[Any]) -> bool:
    """True when this first basket by itself is the whole trade as built: every saved leg on its side, in the saved
    ratio, and nothing else. A single leg never counts: it is also the first leg of anything built leg by leg. A plan
    given to a part would refuse the later legs at its adjustment maximum and leave a sold leg without its wing."""
    wanted: dict[tuple[int, str], int] = {}
    for cid, leg in zip(saved.contract_ids, saved.definition.legs, strict=True):
        wanted[cid, leg.action.value] = wanted.get((cid, leg.action.value), 0) + leg.quantity
    placed: dict[tuple[int, str], int] = {}
    for row in book:
        key = (row.order.contract_id, row.order.side)
        placed[key] = placed.get(key, 0) + row.order.quantity
    if len(wanted) < 2 or placed.keys() != wanted.keys():
        return False
    return len({Fraction(placed[k], wanted[k]) for k in wanted}) == 1


async def attach_to_new_trade(db: Any, user_ref: str, saved: Any, book: Sequence[Any], ctx: Any) -> None:
    """Called inside the first fill's transaction with the book it stored (the caller commits); its own writes are in a
    savepoint."""
    strategy_id = saved.id
    if await user_preferences_store.value_or_default(db, user_ref, ATTACH_ACTIVE_PLAYBOOK) != _ON:
        return
    if not is_complete_entry(saved.saved, book):
        return
    from ofo_app import adjustment_check as check  # noqa: PLC0415 - it imports the route layer
    from ofo_app.adjustment_readers import entry_position_of  # noqa: PLC0415 - as above
    from ofo_app import roll_setting_check  # noqa: PLC0415 - as above
    try:
        async with db.begin_nested():
            if await playbook_store.plan_for(db, user_ref, strategy_id) is not None:
                return
            found = {c.contract_id: c for c in await tracked_contracts.resolve(
                db, sorted({o.order.contract_id for o in book}))}
            entry = entry_position_of(book, found)
            stype = None if entry is None else check.strategy_type(entry, None, check.listed_of(ctx))
            if stype is None:
                log.warning("strategy %s: no playbook attached, its type is not known", strategy_id)
                return
            chosen = await playbook_store.active_for(db, user_ref, stype)
            if await roll_setting_check.playbook_conflicts(db, user_ref, chosen.body):  # never a route import here
                log.warning("strategy %s: no playbook attached, its alerts clash with the roll setting", strategy_id)
                return
            await playbook_store.accept_plan(db, user_ref, strategy_id, chosen.id)
    except Exception:  # noqa: BLE001 - the order is never stopped by the plan
        log.warning("strategy %s: the active playbook could not be attached", strategy_id, exc_info=True)

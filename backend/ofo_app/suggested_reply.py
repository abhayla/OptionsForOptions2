"""The "Suggested for you" block of the approaches reply (ADR-248, ADR-249, ADR-365; the rule: ``ofo.adjustment.suggested``).

``ask`` reads what the block needs beside the Compare's own inputs, before the request gives its database connection
back: the order in force (plan, else user, else admin default) and whether a tested-side alert of the trade is open.
``block`` words the answer. Answer states, one sentence each and no card: no index price; prices not live (ADR-272); no
saved plan (REQ-161, ADR-330 (11): no suggestions); the plan or its playbook could not be read; the order setting could
not be read; nothing inside the limits."""
from __future__ import annotations

import dataclasses
from collections.abc import Awaitable, Callable, Mapping, Sequence
from decimal import Decimal
from typing import Any

from ofo import settings as registry_mod
from ofo.adjustment import liquidity, suggested
from ofo.adjustment import preferences as prefs
from ofo.adjustment.approaches import ApproachLegs, Config
from ofo.adjustment.compare import Column, Context
from ofo.errors.explanations import ExplanationText, approach_about_id, approach_name_id, render_explanation
from ofo.settings import layers

from ofo_app import settings_in_force

#: approach id -> the user's number that shapes it beside the roll setting: (registry key, its field in ``Config``)
_NUMBERS = {"A-11": (prefs.IRON_FLY_MIN_DAYS, "iron_fly_min_days_left"),
            "A-25": (prefs.PARTIAL_CLOSE_PERCENT, "partial_close_percent"),
            "A-26": (prefs.UNTESTED_DECAY_PERCENT, "untested_decay_percent"),
            "A-29": (prefs.REDUCE_DIVISOR, "reduce_divisor")}


@dataclasses.dataclass(frozen=True)
class Ask:
    """``refused``: the template that says why no card is worked out; else the order in force and the alert state."""

    refused: str | None
    code: int | None = None
    source: str | None = None
    alert_open: bool | None = None


async def ask(strategy_id: int, plan: layers.Layer, user_values: Mapping[str, Decimal] | None,
              tested_alert: Callable[[int], Awaitable[bool | None]]) -> Ask:
    if plan is None:
        return Ask("adjust_sug_no_plan")
    if isinstance(plan, layers.Unreadable):
        return Ask("adjust_sug_plan_unreadable")
    order = settings_in_force.setting_of(layers.SUGGESTION_ORDER, user_values, plan)
    if order.value is None or int(order.value) not in suggested.ORDERS:
        return Ask("adjust_sug_order_unreadable")
    return Ask(None, int(order.value), order.source, await tested_alert(strategy_id))


def _source(code: str | None) -> ExplanationText:
    return render_explanation(f"adjust_roll_source_{code}")


def _registry(text: str) -> ExplanationText:
    return render_explanation("settings_registry_text", text=text)


def _setting(key: str, value: ExplanationText, whose: ExplanationText) -> ExplanationText:
    return render_explanation("adjust_sug_shape_setting", label=registry_mod.setting(key).label, value=value,
                              whose=whose)


def _shaped_by(built: ApproachLegs, item: Mapping[str, Any], asked: Ask, config: Config,
               limits: liquidity.Limits | None, user_values: Mapping[str, Decimal] | None) -> list[ExplanationText]:
    """The settings and plan limits behind one card (ADR-249): the order always; the rest only where it took part."""
    words = dict(registry_mod.setting(prefs.SUGGESTION_ORDER).choices)[Decimal(asked.code or 0)]
    out = [_setting(prefs.SUGGESTION_ORDER, _registry(words), _source(asked.source))]
    if item.get("setting_words") is not None:
        out.append(item["setting_words"])
    if built.id in _NUMBERS:
        key, field = _NUMBERS[built.id]
        own = getattr(user_values, "own", None)
        if isinstance(own, Mapping):  # whose number it is must be known to be said
            whose = render_explanation(f"adjust_roll_value_{'user' if key in own else 'default'}")
            out.append(_setting(key, render_explanation("adjust_cmp_value", value=getattr(config, field)), whose))
    if built.id == "A-27":
        out.append(render_explanation("adjust_sug_shape_buyback"))
    if limits is not None and built.kind == "roll" and limits.debit_state == liquidity.SET:
        out.append(render_explanation("adjust_sug_shape_debit"))
    held = {t.tradingsymbol for t in built.closed}
    if limits is not None and any(t.tradingsymbol not in held for t in built.trades):  # it opens a new contract
        if limits.oi_state == liquidity.SET:
            out.append(render_explanation("adjust_sug_shape_oi", value=limits.oi_below))
        if limits.spread_state == liquidity.SET:
            out.append(render_explanation("adjust_sug_shape_spread", value=limits.spread_pct_above))
    return out


def _row(r: suggested.Row) -> dict[str, Any]:
    return {"id": r.id, "label": r.label, "text": r.text, "unavailable_reason": r.reason,
            "order_note": render_explanation("adjust_sug_orders") if r.orders else None,
            "at_index_zero": r.at_index_zero}


def block(asked: Ask, reply: Mapping[str, Any], columns: Sequence[Column], built: Sequence[ApproachLegs],  # noqa: PLR0913 - the reply's own parts
          view: tuple[Context, Column] | None, config: Config,
          user_values: Mapping[str, Decimal] | None) -> dict[str, Any]:
    """``reply``: the approaches reply so far (the approaches with their flags, prices, the limit's withheld list)."""
    out: dict[str, Any] = {"title": render_explanation("adjust_sug_title"),
                           "intro": render_explanation("adjust_sug_intro"),
                           "shaped_title": render_explanation("adjust_sug_shaped_title"),
                           "not_offered_title": render_explanation("adjust_sug_not_offered_title")}
    why = "adjust_sug_no_spot" if view is None else "adjust_sug_stale" if reply["prices"]["stale"] else \
        asked.refused or ("adjust_sug_plan_unreadable" if reply.get("limits_reason") is not None else None)
    if why is not None or view is None or asked.code is None:
        return out | {"message": render_explanation(why or "adjust_sug_order_unreadable")}
    ctx, before_col = view
    items = {a["id"]: a for a in reply["approaches"]}
    by_id = {b.id: b for b in built}
    got = suggested.suggest(columns, [b for b in built if b.refusal_message is not None], ctx, before_col, asked.code,
                            {a: i.get("liquidity_flags", ()) for a, i in items.items()}, asked.alert_open)
    cards = [{"id": c.id, "name": render_explanation(approach_name_id(c.id)),
              "explanation": render_explanation(approach_about_id(c.id)), "rows": [_row(r) for r in c.rows],
              "shaped_by": _shaped_by(by_id[c.id], items[c.id], asked, config, ctx.limits, user_values),
              "notes": list(by_id[c.id].warning_messages)} for c in got.cards]
    held = [{"id": n.id, "name": render_explanation(approach_name_id(n.id)), "reason": n.reason}
            for n in got.not_offered]
    held += [{k: n[k] for k in ("id", "name", "reason")} for n in reply["not_offered"]
             if suggested.is_candidate(n["id"])]  # ADR-297: withheld at the plan's adjustment maximum
    return out | {
        "order_text": suggested.order_words(asked.code, ctx, _source(asked.source)),
        "message": None if cards else render_explanation("adjust_sug_none_pass"), "cards": cards,
        "more_text": render_explanation("adjust_sug_more", count=got.more) if got.more else None,
        "rest_text": render_explanation("adjust_sug_rest"), "not_offered": held}

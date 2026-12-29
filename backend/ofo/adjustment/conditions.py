"""One open alert for each condition (ADR-371): a rule joined by "or" is judged, told and answered per condition.

A CONDITION is one trigger (its limit comes from the plan's body, so every rule naming it has the same limit) or one
"and" rule's set of triggers. ``split`` turns a plan body into one rule per condition; ``playbook_eval.evaluate`` runs
it, so the gate, the rule memory and the stored record all key on the condition. The plan body itself is never changed.

A condition's rule id: a rule of the plan that is that one trigger alone keeps its own id; else ``cond.<trigger>``
(the time exit: ``plan.time_exit``, its stand-in since ADR-351). ``cond.`` is reserved (``playbook_store``).

``covered`` = the rule ids with an OPEN alert. Such a rule is kept as it is: an alert stored before ADR-371 under an
"or" rule records only the first of its true conditions, so it covers that rule until the user answers it. It covers
that rule ONLY: a condition with a rule of its own, or named by another "or" rule, is still judged.

The rule every part of this module keeps: a warning the code before ADR-371 gave is never lost. Pure: stdlib only.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Final

TRIGGER_TIME_EXIT: Final = "T-10b"
#: ADR-351: the rule id of the time exit when no rule of the plan is the time exit alone
MISSED_EXIT_RULE: Final = "plan.time_exit"
PREFIX: Final = "cond."


def _rules(body: object) -> list[tuple[Mapping, str, tuple[str, ...]]]:
    """(rule, "any_of" / "all_of", its distinct members) of every readable rule."""
    rules = body.get("rules") if isinstance(body, Mapping) else None
    out = []
    for rule in rules if isinstance(rules, list) else ():
        op = "all_of" if isinstance(rule, Mapping) and "all_of" in rule else "any_of"
        members = rule.get(op) if isinstance(rule, Mapping) else None
        if isinstance(members, list) and members and all(isinstance(m, str) for m in members) \
                and isinstance(rule.get("id"), str):
            out.append((rule, op, tuple(dict.fromkeys(members))))
    return out


def _key(op: str, members: tuple[str, ...]) -> frozenset[str] | str:
    """What makes two conditions the same: the trigger, or the set of an "and" rule."""
    return members[0] if len(members) == 1 else frozenset(members)


def _own_ids(rules: list) -> dict:
    """condition -> the ids of the plan's rules that ARE that condition ("A or B" rules are none)."""
    out: dict = {}
    for rule, op, members in rules:
        if op == "all_of" or len(members) == 1:
            out.setdefault(_key(op, members), []).append(rule["id"])
    return out


def _part_id(trigger: str, covered: frozenset[str], taken: set[str]) -> str:
    usual = MISSED_EXIT_RULE if trigger == TRIGGER_TIME_EXIT else f"{PREFIX}{trigger}"
    # an open alert under the trigger's own id (its single rule was since removed) keeps that id
    return trigger if trigger in covered and trigger not in taken else usual


def split(body: Mapping, covered: frozenset[str] = frozenset()) -> Mapping:
    """``body`` with one rule per condition. Unchanged body when there is nothing to split."""
    rules = _rules(body)
    own = _own_ids(rules)
    taken = {rule["id"] for rule, _, _ in rules}
    done: set = set()
    out: list = []
    for rule, op, members in rules:
        if rule["id"] in covered:
            out.append(rule)
        elif op == "all_of" or len(members) == 1:
            key = _key(op, members)
            if key in done or any(i in covered for i in own[key]):
                continue  # the same condition again, or one an open alert already covers
            done.add(key)
            # its alert opened before this rule of its own was added: the same id stays
            opened = f"{PREFIX}{members[0]}"
            out.append({"id": opened, "any_of": [members[0]]} if len(members) == 1 and opened in covered else rule)
        else:
            for trigger in members:
                if trigger in done or trigger in own:
                    continue
                done.add(trigger)
                out.append({"id": _part_id(trigger, covered, taken), "any_of": [trigger]})
    if len(out) == len(rules) and all(a is b for a, (b, _, _) in zip(out, rules, strict=True)):
        return body
    return {**body, "rules": out}


def inherits(body: object, covered: frozenset[str] = frozenset()) -> dict[str, tuple[str, ...]]:
    """condition rule id -> the "or" rules that alone judged it before: their answered record and "already true"
    memory may count for it, so nothing is told a second time. No entry for a condition with a rule of its own (that
    rule tells for itself) or for the time exit (``raise_time_exit`` tells each date-time once). A ``covered`` rule is
    still judged as itself, so it hands nothing over."""
    rules = _rules(body)
    own = _own_ids(rules)
    taken = {rule["id"] for rule, _, _ in rules}
    out: dict[str, tuple[str, ...]] = {}
    for rule, op, members in rules:
        if op == "any_of" and len(members) > 1 and rule["id"] not in covered:
            for trigger in members:
                if trigger != TRIGGER_TIME_EXIT and trigger not in own:
                    part = _part_id(trigger, covered, taken)
                    out[part] = (*out.get(part, ()), rule["id"])
    return out


def cap_groups(body: object) -> dict[str, str]:
    """condition rule id -> the "or" rule it counts under for the daily limit (the first that names it). A condition
    with a rule of its own counts by itself."""
    rules = _rules(body)
    own = _own_ids(rules)
    out: dict[str, str] = {}
    for rule, op, members in rules:
        if op == "any_of" and len(members) > 1:
            for trigger in members:
                if trigger not in own:
                    for part in (_part_id(trigger, frozenset(), set()), trigger):
                        out.setdefault(part, rule["id"])
            out.setdefault(rule["id"], rule["id"])
    return out

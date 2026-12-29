"""The background worker's last check of each strategy, typed, for the screen to read (REQ-165 AC-6, phase 1 of 2).

AC-6: the screen's adjustment check reads the workers' latest result and its time and never runs a second, different
check. This module is the store between the two; one capability, one module (as ``monitoring_state`` and
``rule_readings``). Redis, the heartbeat's own store (no migration). Nothing here evaluates anything.

- STORED: the evaluator's answer as typed values (results with members and reason codes, checked values, cleared rule
  ids, limits, stage, withheld code) and the figures of the check's state that the reply words are built from (profit
  before and after charges, max profit, the T-19 approach and cost). Never a rendered sentence, never a record or a
  suggestion id (the reader takes those from the database, ADR-237 (6) / ADR-309), never the rule memory.
  Money and every other exact number is text (ADR-008): a float is refused.
- WHEN: ``at`` (the check's own time, with its zone) and ``every`` (the check interval in force, seconds).
- WHAT IT WAS WORKED OUT FROM: ``fingerprint``, a hash of the inputs that change the verdict and do not move with the
  market. A result whose fingerprint is not the reader's own (plan edited, a leg changed, a setting changed) is not
  this strategy's current check and is not returned.

Answer states of ``read``: the stored result, or None when it is missing, the store cannot answer, it is not our shape,
its time has no zone, its time is more than ``HEARTBEAT_SKEW_S`` ahead of the reader, or the fingerprint differs.
An old result is returned with its own time (``TTL_S``, so the last check before a close stays readable); whether the
worker is alive is judged separately (``monitoring_state``), so a caller never shows this result as current on its own:
while the worker says it is watching, the caller also drops a result that is ``too_old``.
"""
from __future__ import annotations

import dataclasses
import datetime
import hashlib
import json
import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final

from ofo import settings as registry
from ofo.adjustment import playbook_eval as pe
from ofo.engine.metrics import UNLIMITED
from ofo.settings import calc

from ofo_app import feed_bus

log = logging.getLogger(__name__)

TTL_S: Final = 4 * 86_400  # a Friday close stays readable after a Monday holiday
#: while the worker says it is watching, it rewrites a trade's result at least every max(its interval, the IST minute);
#: a result older than this many intervals, and never less than the floor, is not the current check (``too_old``)
STALE_INTERVALS: Final = 3
STALE_FLOOR_S: Final = 300
_VERSION: Final = 4  # of the stored shape AND the fingerprint: a change to either bumps it (old results are refused)

#: the admin settings the check reads from its settings mapping (``background.market_inputs``, ``state_from_market``;
#: the screen's ``MarketContext``). The adjustment preferences travel in the user's values, not here
ADMIN_KEYS: Final = (
    registry.RISK_FREE_RATE, calc.FORWARD_QUALITY_WIDTH, calc.FORWARD_STRIKES_NEAR, calc.FORWARD_MIN_STRIKES,
    calc.FEED_STALE_SECONDS, calc.FEED_RECONNECT_SECONDS, calc.INDEX_QUOTE_MAX_AGE_SECONDS, calc.CARRY_GAP_PERCENT,
    calc.SITUATION_NET_DELTA_PER_LOT, calc.SITUATION_BIG_WIN_PERCENT,
)


def key(strategy_id: int) -> str:
    return f"{feed_bus.KEY_PREFIX}:background:check:{int(strategy_id)}"


@dataclass(frozen=True)
class Figures:
    """The fields of ``playbook_eval.StrategyState`` that the reply is worded from, under the same names, so
    ``adjustment_check.target_of`` and the routes' ``cheapest`` read this as they read the state."""

    pnl: Decimal | None
    pnl_after: Decimal | None
    pnl_after_reason: str | None
    max_profit: Decimal | str | None  # Decimal, ``playbook_eval.UNLIMITED`` or None
    adjustment_approach: str | None
    adjustment_cost: Decimal | None
    adjustment_unpriced: int
    max_profit_at_zero: bool = False  # #692: max_profit is only the value with the index at 0 (words only)
    expiry: datetime.date | None = None  # item 88: the day a watched time rule is worded with


@dataclass(frozen=True)
class CheckResult:
    """One stored check. ``evaluation``: the evaluator's answer with an empty ``memory`` and no ``notes``; its
    ``values`` carry no ``carry`` figures (only the worker's own record writing reads those)."""

    at: datetime.datetime
    every: Decimal  # seconds
    fingerprint: str
    evaluation: pe.Evaluation
    figures: Figures


def too_old(at: datetime.datetime, every: Decimal, now: datetime.datetime) -> bool:
    """True when a check made ``at`` cannot be the current one of a trade the worker says it is watching."""
    age = Decimal((now - at) // datetime.timedelta(microseconds=1)) / 1_000_000
    return age > max(STALE_INTERVALS * every, Decimal(STALE_FLOOR_S))


# ---- the fingerprint -------------------------------------------------------------------------------------------------

def _canon(x: Any) -> Any:  # noqa: PLR0911 - one form per type
    """``x`` as JSON-ready data that is the same in every process. Equal numbers read the same ("100" = "100.00");
    an unknown type or a float raises (never a hash of an address or of a rounded number)."""
    if x is None or isinstance(x, (bool, str)):
        return x
    if x is UNLIMITED:
        return {"unlimited": True}
    if isinstance(x, int):
        return {"n": str(x)}
    if isinstance(x, Decimal):
        return {"n": format(x.normalize(), "f")}
    if isinstance(x, datetime.datetime):
        return {"t": x.astimezone(datetime.UTC).isoformat() if x.utcoffset() is not None else x.isoformat()}
    if isinstance(x, datetime.date):
        return {"d": x.isoformat()}
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {f.name: _canon(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, Mapping):
        return {"m": sorted([str(k), _canon(v)] for k, v in x.items())}
    if isinstance(x, (list, tuple)):
        return [_canon(v) for v in x]
    raise TypeError(f"not a fingerprint input: {type(x).__name__}")


def _legs(legs: Iterable[Any]) -> list[Any]:
    return sorted((_canon([x.tradingsymbol, x.side, x.type, x.strike, x.expiry, x.lots, x.lot, x.entry])
                   for x in legs), key=lambda leg: json.dumps(leg, sort_keys=True))


def fingerprint(*, resolved: Any, tracked: Any, entry_facts: Any,  # noqa: PLR0913 - one per input
                user_values: Mapping[str, Decimal] | None, prefs: Any, admin: Mapping[str, Decimal],
                watches: Iterable[Any], rates: Any) -> str:
    """The hash of everything that changes the verdict and does not move with the market; every argument is REQUIRED.

    - ``resolved``: ``adjustment_check.Resolved`` (source, the body as resolved, ``saved_before_adr247``; the strategy
      settings layer is read from the body);
    - ``tracked``: ``routes.adjustment.Tracked`` (underlying, legs with their own lot size, booked, charges paid,
      adjustments used, entry
      time, stop base, gone contract, the expired legs that wait for their settlement price);
    - ``entry_facts``: ``adjustment_readers.entry_facts_in``'s answer;
    - ``user_values``: the user's values as ``user_preferences_store.values_for`` gives them (None: no user read);
    - ``prefs``: the user's ``preferences.Preferences`` (only ``approach`` and ``gap_until`` reach the check);
    - ``admin``: the settings in force; only ``ADMIN_KEYS`` are read, so the whole mapping may be passed;
    - ``watches``: the user's active ``level_watch.LevelWatch`` rows of this strategy;
    - ``rates``: the ``charges.ChargeRates`` in force (None: none readable).
    Left out on purpose: prices, spot, margin and the market's regime figures (they move between checks; ``at`` says
    how old they are), today's date, and the stop base's own time."""
    position = tracked.position
    stop = getattr(tracked, "stop_base", None)
    body = {
        "v": _VERSION,
        "resolved": None if resolved is None else _canon(resolved),
        "underlying": position.underlying,
        "legs": _legs(position.legs), "waiting": _legs(getattr(tracked, "expired_waiting", ())),  # ADR-362
        "booked": _canon(tracked.booked), "paid": _canon([tracked.paid_charges, tracked.paid_exact]),
        "adjustments_used": _canon(tracked.adjustments_used), "entered_at": _canon(tracked.entered_at),
        "real_book": tracked.real_book, "contract_gone": tracked.contract_gone,
        "stop_base": None if stop is None else _canon([stop.max_loss, stop.credit]),
        "entry_facts": _canon(entry_facts),
        "user_values": _canon(user_values), "own_values": _canon(getattr(user_values, "own", None)),
        "approach": _canon(prefs.approach), "gap_until": prefs.gap_until,
        "admin": [[k, _canon(admin.get(k))] for k in ADMIN_KEYS],
        "watches": sorted([w.direction, _canon(w.level)["n"]] for w in watches),
        "rates": _canon(rates),
    }
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def safe_fingerprint(**inputs: Any) -> str | None:
    """``fingerprint``, or None when an input cannot be hashed exactly (logged by type only). None never matches a
    stored result and is never written: the screen then says the strategy is not checked."""
    try:
        return fingerprint(**inputs)
    except Exception as exc:  # noqa: BLE001 - never stops a check cycle or a screen read
        log.warning("check inputs could not be fingerprinted: %s", type(exc).__name__)
        return None


# ---- the stored form ---------------------------------------------------------------------------------------------
# A value keeps its type: a Decimal is {"D": text}, a date {"date": ...}; text, whole numbers, true / false and null are
# themselves. Anything else (a float above all) is refused.

def _pack(x: Any) -> Any:
    if x is None or isinstance(x, (bool, int, str)):
        return x
    if isinstance(x, Decimal):
        if not x.is_finite():
            raise ValueError("a stored number must be finite")
        return {"D": str(x)}
    if isinstance(x, datetime.datetime):
        return {"datetime": x.isoformat()}
    if isinstance(x, datetime.date):
        return {"date": x.isoformat()}
    if isinstance(x, datetime.time):
        return {"time": x.isoformat()}
    if isinstance(x, (list, tuple)):
        return [_pack(v) for v in x]
    raise TypeError(f"not a storable value: {type(x).__name__}")


pack = _pack  # the monitoring snapshot carries its reasons' values in the same form

_TYPED: Final = {"D": Decimal, "datetime": datetime.datetime.fromisoformat, "date": datetime.date.fromisoformat,
                 "time": datetime.time.fromisoformat}


def _unpack(x: Any) -> Any:
    """The value back; a list reads as a tuple (every stored sequence is one). Raises on anything not ``_pack``'s."""
    if x is None or isinstance(x, (bool, int, str)):
        return x
    if isinstance(x, list):
        return tuple(_unpack(v) for v in x)
    if isinstance(x, dict) and len(x) == 1:
        (kind, text), = x.items()
        if isinstance(text, str):
            got = _TYPED[kind](text)
            if not isinstance(got, Decimal) or got.is_finite():
                return got
    raise ValueError("not a stored value")


unpack = _unpack

_HIT: Final = ("trigger_id", "value", "threshold", "cmp", "fired", "beyond", "side", "passed_on")
_RESULTS: Final = {
    "flag": (pe.Flag, ("rule_id", "trigger_id", "stage_name", "value", "threshold", "cmp", "members", "beyond")),
    "not_checked": (pe.NotChecked, ("rule_id", "trigger_id", "code", "slots")),
    "already_true": (pe.AlreadyTrue, ("rule_id", "trigger_id", "value", "threshold", "code", "cmp", "beyond", "after")),
}
_VALUE: Final = ("rule_id", "trigger_id", "value", "threshold", "cmp", "fired", "members", "later", "yes_no",
                 "approaches", "beyond", "hits")
_LIMIT: Final = ("rule_id", "trigger_id", "threshold", "amount", "later", "tightened_by", "state", "reason", "slots",
                 "after")
_FIGURES: Final = tuple(f.name for f in dataclasses.fields(Figures))


def _fields(obj: Any, names: tuple[str, ...]) -> dict[str, Any]:
    return {n: _pack(getattr(obj, n)) for n in names}


def _value_body(v: pe.RuleValue) -> dict[str, Any]:
    """One checked value; ``hits`` (item 88: the watched lines are worded from them) as rows of their own."""
    return {**{n: _pack(getattr(v, n)) for n in _VALUE if n != "hits"}, "hits": [_fields(h, _HIT) for h in v.hits]}


def _result_body(r: pe.Result) -> dict[str, Any]:
    for kind, (cls, names) in _RESULTS.items():
        if type(r) is cls:  # exactly: a subclass (the screen's held flag) is not the evaluator's answer
            out = {"kind": kind, **{n: _pack(getattr(r, n)) for n in names if n != "members"}}
            if kind == "flag":
                out["members"] = [_fields(h, _HIT) for h in r.members]
            return out
    raise TypeError(f"not an evaluator result: {type(r).__name__}")


def encode(at: datetime.datetime, every: Decimal, fingerprint: str, evaluation: pe.Evaluation, state: Any) -> str:
    """The stored text of one check; ``state`` is the ``StrategyState`` evaluated (or a ``Figures``). Raises on a time
    without a zone or a value that cannot be stored exactly."""
    if at.utcoffset() is None:
        raise ValueError("a check time must carry a time zone")
    if not isinstance(every, Decimal) or not every.is_finite() or every < 0:
        raise ValueError("the check interval must be a Decimal of seconds")
    figures = {n: _pack(getattr(state, n)) for n in _FIGURES}
    return json.dumps({
        "v": _VERSION, "at": at.isoformat(), "every": str(every), "fingerprint": fingerprint,
        "stage_name": evaluation.stage_name, "stage_index": evaluation.stage_index, "withheld": evaluation.withheld,
        "clear": list(evaluation.clear),
        "results": [_result_body(r) for r in evaluation.results],
        "values": [_value_body(v) for v in evaluation.values],
        "limits": [_fields(x, _LIMIT) for x in evaluation.limits],
        "figures": figures})


def _build(cls: Any, row: Any, names: tuple[str, ...], **given: Any) -> Any:
    """``cls`` from a stored row holding exactly ``names``; the identifiers must be text."""
    got = {n: given[n] if n in given else _unpack(row[n]) for n in names}
    for n in ("rule_id", "trigger_id"):
        if n in got and not isinstance(got[n], str):
            raise ValueError(f"{n} is not text")
    return cls(**got)


def _result(row: Any) -> pe.Result:
    cls, names = _RESULTS[row["kind"]]
    given = {"members": tuple(_build(pe.Hit, h, _HIT) for h in row["members"])} if cls is pe.Flag else {}
    return _build(cls, row, names, **given)


def _hits(row: Any) -> tuple[pe.Hit, ...]:
    return tuple(_build(pe.Hit, h, _HIT) for h in row["hits"])


def decode(raw: Any) -> CheckResult | None:
    """The stored check, or None when it is not our shape (missing, not text, another version, a bad row, a time with
    no zone): one bad value and none of it is trusted."""
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    try:
        body = json.loads(text) if isinstance(text, str) else None
        if not isinstance(body, dict) or body.get("v") != _VERSION:
            return None
        at = datetime.datetime.fromisoformat(body["at"])
        every = Decimal(body["every"]) if isinstance(body["every"], str) else None
        stamp = body["fingerprint"]
        stage_name, stage_index, withheld = body["stage_name"], body["stage_index"], body["withheld"]
        clear = body["clear"]
        if at.utcoffset() is None or every is None or not every.is_finite() or not isinstance(stamp, str) \
                or not isinstance(stage_name, str | None) or not isinstance(stage_index, int | None) \
                or not isinstance(withheld, str | None) \
                or not isinstance(clear, list) or not all(isinstance(x, str) for x in clear):
            return None
        evaluation = pe.Evaluation(
            stage_name, stage_index, tuple(_result(r) for r in body["results"]), {}, tuple(clear), withheld,
            values=tuple(_build(pe.RuleValue, v, _VALUE, hits=_hits(v)) for v in body["values"]),
            limits=tuple(_build(pe.LimitNow, x, _LIMIT) for x in body["limits"]))
        figures = Figures(**{n: _unpack(body["figures"][n]) for n in _FIGURES})
    except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError, RecursionError):
        return None
    return CheckResult(at, every, stamp, evaluation, figures)


async def write(client: Any, strategy_id: int, *, at: datetime.datetime, every: Decimal,  # noqa: PLR0913
                fingerprint: str, evaluation: pe.Evaluation, state: Any) -> bool:
    """The worker's one write. True when stored. Never raises: a value that cannot be stored or a store that cannot
    answer is logged by type only, and the reader then finds the older result (with its own time) or none."""
    if client is None:
        return False
    try:
        await client.set(key(strategy_id), encode(at, every, fingerprint, evaluation, state), ex=TTL_S)
    except Exception as exc:  # noqa: BLE001 - never stops a check cycle
        log.warning("check result of strategy %s not written: %s", strategy_id, type(exc).__name__)
        return False
    return True


async def read(client: Any, strategy_id: int, now: datetime.datetime, fingerprint: str) -> CheckResult | None:
    """The worker's last check of the strategy as worked out from the reader's own inputs (``fingerprint``), else None
    (module docstring). ``now`` carries a time zone. Never raises for the stored data or the store."""
    if client is None:
        return None
    try:
        raw = await client.get(key(strategy_id))
    except Exception as exc:  # noqa: BLE001 - a store that cannot answer is "no result", never a result
        log.warning("check result of strategy %s not read: %s", strategy_id, type(exc).__name__)
        return None
    found = decode(raw)
    if found is None or found.fingerprint != fingerprint \
            or (found.at - now).total_seconds() > feed_bus.HEARTBEAT_SKEW_S:
        return None
    return found

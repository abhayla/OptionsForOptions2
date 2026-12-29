"""DEV/TEST-ONLY scenario mode (GC-ADJ1 step 1b, W-196; goal contract GC-ADJ1 "Running the app").

With ``APP_ENV`` exactly ``development`` or ``test`` and ``OFO_SCENARIO=<ADJ-id>`` the API serves that scenario of the
adjustment library (``tests/fixtures/adjust_scenarios/<id>.json``): its option chain, index spot, clock, data state
and broker answers. The market goes through the SAME parsers the real Kite path uses: the scenario becomes Zerodha
instrument-list rows (``ofo.instruments.parser.parse_instruments_rows``) and Kite binary full / index packets fed to a
``KiteProvider`` (``ofo.marketdata.kite_frames.parse_frame``), exactly as ``replay_mode`` feeds recorded frames; the
broker margin answer is the scenario's Kite JSON reply read by the real ``KiteMargin`` client through its transport
seam (fixture shape of ``tests/fixtures/kite_margins``); the broker quote answer is a Kite ``/quote`` JSON reply (shape
of ``tests/fixtures/kite_quotes``).

Unlike ``pinned_clock`` / ``replay_mode`` (test only), this mode is allowed in ``development`` too: the owner looks at
the scenario screens on ofo_dev. Any other ``APP_ENV`` (production, staging, unset, a case or space variant) refuses
the setting at start-up, twice: ``config.Settings`` validator and ``require_dev_or_test`` here (called by
``main.create_app`` before anything is served). An empty or blank ``OFO_SCENARIO`` is "not set".

ONE reader: ``_raw()`` is the only code that reads ``OFO_SCENARIO`` (finding setting-read-from-two-sources; a repo test
greps for the name). ``config.Settings`` declares the field only to refuse it.

No order path in this mode: ``refuse_orders`` (409, catalogue ``scenario_no_orders``) runs first on every route that
posts a basket, places, modifies or cancels (``order_path_switch.require_order_path`` asks it first; the paper order
and trigger routes carry it as a route dependency). ``main.create_app`` also refuses to start in scenario mode when a
mutating route is in neither ``ORDER_ROUTES`` nor ``NON_ORDER_ROUTES`` (fail closed on a new route).

Answer states of each scenario source (standing item d):
- id: stated + matches ``ADJ-[0-9]{2}[a-e]?`` and is a file in the fixture folder -> served; absent / blank -> mode off;
  malformed (``../x``, ``ADJ-02.json``) or not found -> ``ScenarioRefused`` at start-up (no file outside the folder is
  ever opened).
- clock: stated -> the one answer clock and the provider clock; absent / not ISO -> ``ScenarioRefused``.
- chain rows: listed -> an instrument row + a full packet; ``listed: false`` -> no instrument row (the strike is not
  in the instrument list, ADJ-20d); ``ltp`` null on a listed row -> instrument row, no packet (unpriced); empty chain ->
  no contracts (the chain answers with none, never an error).
- data_state.feed: ``ok`` -> packets received ``age_seconds`` before the clock; ``stale`` -> the same, so the feed's
  own health rule reads them stale (ADJ-19); ``missing`` -> no index packet (spot absent from the feed, ADJ-24a/b);
  any other value -> ``ScenarioRefused``.
- data_state.rest (REST index quote, ``rest_index_quote``): ``ok`` -> a Kite success reply with the spot; ``failed`` ->
  a Kite NetworkException error reply; anything else -> ``ScenarioRefused``.
- broker.margin: ``stated`` / ``empty`` -> the reply as HTTP 200 (empty data -> the real client's "no figure");
  ``failed`` -> HTTP 504 with the error reply (the client's "unavailable"); other -> ``ScenarioRefused``.
- broker.quote legs: ``stated`` -> in the ``/quote`` data; ``not found`` -> absent from data (what Kite does for an
  unknown symbol); other -> ``ScenarioRefused``.
- low_oi: carried as the scenario states it (``stated`` / ``unknown``) in ``low_oi_state`` for the adjustment route.

Known bypasses (out of the threat model: dev must not be protected from a developer editing code):
- a route that reads ``datetime.now`` itself instead of ``outcome.get_answer_clock`` / the context clock shows the real
  time; listed in the work report. The stored catalogue routes ``/api/catalogue/*`` still show the real catalogue,
  not the scenario's contracts, and judge list currency on the DATABASE clock (a real-world fact); only their shown
  days-left and default expiry follow the scenario clock (``catalogue.get_shown_now``, #681).
- the chain / index sockets and the strategy socket serve the scenario snapshot, not a moving market.
"""
from __future__ import annotations

import datetime
import functools
import json
import logging
import os
import pathlib
import re
import struct
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from fastapi import Depends
from ofo.engine import adjust_money
from ofo.instruments.models import BSE_FO, BSE_INDEX, INDEX_ROWS, NSE_FO, NSE_INDEX
from ofo.instruments.parser import parse_instruments_rows
from ofo.marketdata.kite_provider import KiteProvider
from ofo.timeutil import IST

ENV_NAME = "OFO_SCENARIO"
OPEN_ENVIRONMENTS = frozenset({"development", "test"})
FIXTURES = pathlib.Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures" / "adjust_scenarios"
PATHS = FIXTURES.parent / "adjust_paths"  # path scenarios (IC e2e paper contract decision 1): PATH-NN/frame-KKK.json
_ID = re.compile(r"ADJ-[0-9]{2}[a-e]?|PATH-[0-9]{2}")
_PATH_ID = re.compile(r"PATH-[0-9]{2}")
TEMPLATE = "scenario_no_orders"

#: (method, path) of every route that posts a basket to the BROKER: always refused in scenario mode (refuse_orders).
REAL_ORDER_ROUTES: frozenset[tuple[str, str]] = frozenset({
    ("POST", "/strategies/{strategy_id}/execute"),
    ("POST", "/strategies/{strategy_id}/execution/return"),
})
#: (method, path) of every PAPER order route (places, modifies or cancels a paper order or trigger, paper exit). In
#: scenario mode allowed ONLY on a strategy whose stored ``scenario_id`` equals the current scenario
#: (``scenario_guard.guard_paper_order``, an allow-list: anything else is 409 ``scenario_no_orders``).
PAPER_ORDER_ROUTES: frozenset[tuple[str, str]] = frozenset({
    ("POST", "/paper/strategies/{strategy_id}/orders"),
    ("POST", "/paper/strategies/{strategy_id}/triggers"),
    ("DELETE", "/paper/strategies/{strategy_id}/triggers/{trigger_id}"),
    ("POST", "/paper/strategies/{strategy_id}/triggers/{trigger_id}/keep"),  # D-03 Keep this level: re-arms a trigger
    ("POST", "/strategies/{strategy_id}/tracking/exit"),  # places paper exit orders (paper_store.place)
})
#: Every order route, real or paper (derived; read by the start-up classification).
ORDER_ROUTES: frozenset[tuple[str, str]] = REAL_ORDER_ROUTES | PAPER_ORDER_ROUTES
#: Every other mutating route, each one checked: none of them prepares, places, modifies or cancels an order.
NON_ORDER_ROUTES: frozenset[tuple[str, str]] = frozenset({
    ("POST", "/api/broker/disconnect"),  # ends the broker session
    ("POST", "/api/scenario/frame"),  # IC e2e decision 2: moves the test market's frame index (dev/test data, no order)
    ("POST", "/api/playbooks"),  # GC-ADJ2 2: create / save as new (a playbook is data, no order)
    ("POST", "/api/playbooks/{playbook_id}/duplicate"),
    ("PATCH", "/api/playbooks/{playbook_id}"),
    ("PUT", "/api/playbooks/{playbook_id}"),
    ("DELETE", "/api/playbooks/{playbook_id}"),
    ("POST", "/api/playbooks/{playbook_id}/activate"),
    ("POST", "/api/playbooks/test"),  # GC-ADJ2 3: Test an unsaved playbook (a read; writes nothing, no order)
    # GC-ADJ2 5: a suggestion's outcome (REQ-112) is a record, no order
    ("POST", "/api/adjustment-opportunities/{suggestion_id}/dismiss"),
    ("POST", "/api/adjustment-opportunities/{suggestion_id}/acted-on"),
    ("POST", "/api/alerts/{alert_id}/answer"),  # ADR-330 (3): an answer is a record, no order
    ("POST", "/api/strategies/leg-edit"),  # engine answer for one edited leg
    ("POST", "/api/strategies/outcome"),  # engine answer (a read)
    ("POST", "/api/strategies/{strategy_id}/adjustment-approaches"),  # REQ-155 engine answer, suggest-only (a read)
    ("POST", "/api/strategies/{strategy_id}/adjustment-plan"),  # GC-ADJ2 4: accept a plan (data, no order)
    ("PUT", "/api/strategies/{strategy_id}/adjustment-plan"),  # GC-ADJ2 4: edit the plan (data, no order)
    ("POST", "/api/strategies/{strategy_id}/adjustment-plan/reset"),  # P8: plan back to its playbook (data)
    ("PUT", "/api/strategies/{strategy_id}/adjustment-plan/rules"),  # issue 7: this trade's own rules (data, no order)
    ("PUT", "/api/strategies/{strategy_id}/alert-style"),  # GC-ALERT1 4: pin a strategy's alert style (data, no order)
    ("PUT", "/api/strategies/{strategy_id}/monitoring-pause"),  # GC-IC1 4a A-38: pause adjustment checks (data)
    ("DELETE", "/api/strategies/{strategy_id}/monitoring-pause"),  # GC-IC1 4a A-38: clear the pause (data)
    ("PUT", "/api/strategies/{strategy_id}/level-watch/{direction}"),  # GC-IC1 4c A-37: set a watch (data)
    ("DELETE", "/api/strategies/{strategy_id}/level-watch/{direction}"),  # GC-IC1 4c A-37: clear a watch (data)
    ("POST", "/paper/alerts/read"),  # marks alerts read
    ("POST", "/api/strategies/planned-entry"),  # captures planned prices
    ("POST", "/api/strategies/load-template"),  # a ready-made shape into the builder
    ("POST", "/api/strategies/quick-pick"),  # a quick pick into the builder
    ("POST", "/strategies"),
    ("PATCH", "/strategies/{strategy_id}/name"),
    ("DELETE", "/strategies/{strategy_id}"),
    ("POST", "/strategies/bulk-delete"),  # ADR-330 (8): the single delete per id (app data, no order)
    ("POST", "/strategies/{strategy_id}/undelete"),
    ("PUT", "/strategies/{strategy_id}"),
    ("POST", "/strategies/{strategy_id}/restore/{seq}"),
    ("POST", "/strategies/{strategy_id}/versions/{number}/confirm"),
    ("POST", "/api/settings/charges"),  # GC-SET 2: the admin sets the charge rates (app data in the dev DB, no order)
    ("POST", "/api/settings/{key}"),  # GC-SET 2: the admin sets one setting (app data, no order, no market data)
    ("PUT", "/api/builder/draft"),  # REQ-154: keeps the user's unsaved legs (app data, no order)
    ("DELETE", "/api/builder/draft"),  # REQ-154: ends the unsaved strategy (app data, no order)
    ("PUT", "/api/builder/settings"),  # REQ-138 AC-2: Lots or Quantity (app data, no order)
    ("POST", "/api/adjustments/preferences/{key}"),  # REQ-168: the user sets a preference (app data, no order)
    ("POST", "/api/adjustments/preferences/{key}/reset"),  # REQ-168: the user resets one (app data, no order)
    ("POST", "/api/settings/{key}/reset"),  # GC-SET 2: the admin resets one setting (app data, no order)
    ("POST", "/api/settings/{key}/users-may-change"),  # ADR-264 (2): the admin switches "users may change" (app data)
    ("POST", "/api/system-playbooks/{strategy_type}/versions"),  # REQ-169: the admin saves a system playbook version
    ("POST", "/api/system-playbooks/{strategy_type}/versions/{version}/restore"),  # REQ-169: restore = a new version
    ("POST", "/api/system-playbooks/{strategy_type}/approve"),  # REQ-169: approve a Draft (app data, no order)
})
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

_SEGMENT_CODE = {"NFO": 2, "BFO": 4}  # Kite instrument_token low byte (ofo.marketdata.kite_frames.SEGMENT_DIVISOR)
_INDEX_SEGMENT_CODE = 9
_INDEX_OF = {"NIFTY": (NSE_INDEX, "NSE"), "SENSEX": (BSE_INDEX, "BSE")}
def _first_free_exchange_token(twins: Mapping[str, tuple[int, int]] | None) -> int:
    """The exchange-token counter start: above ``_FIRST_TOKEN`` and every twin's token (a token number, not money)."""
    return max(_FIRST_TOKEN, max((ex for _s, (_t, ex) in (twins or {}).items()), default=0))


def _times(units: int, rate: Decimal) -> float:
    """``units`` x ``rate`` as the exact decimal product, back to a JSON number (synthetic reply row only)."""
    return float(Decimal(units) * rate)


def _stand_in_margin(orders: Sequence[Mapping], strikes: Mapping[str, Decimal]) -> Decimal:
    """TEST DATA, not Zerodha's SPAN: the engine's ``stand_in_basket_margin`` of the request (a SELL leg's strike comes
    from the scenario's chain, 0 when unlisted; a BUY leg's figure is its limit price)."""
    return adjust_money.stand_in_basket_margin(
        (o["transaction_type"], strikes.get(o["tradingsymbol"], Decimal(0)) if o["transaction_type"] == "SELL"
         else Decimal(str(o["price"])), o["quantity"]) for o in orders)


def _empty_reply_for_basket(reply: Mapping, body: str | None) -> dict:
    """The EMPTY basket answer in Kite's shape: ``initial`` and ``final`` present, one row per order sent (symbol and
    exchange), and no total anywhere - what the real client reads as "no figure", not as an unreadable reply."""
    orders = json.loads(body or "[]")
    if not orders:  # a bare parser probe: the scenario's own empty reply stands
        return dict(reply)
    rows = [{"tradingsymbol": o["tradingsymbol"], "exchange": o["exchange"]} for o in orders]
    return {**reply, "data": {"initial": {}, "final": {}, "orders": rows}}


def _reply_for_basket(reply: Mapping, body: str | None, strikes: Mapping[str, Decimal] | None = None) -> dict:
    """Kite's basket-margin reply lists one row per order sent (symbol, exchange, option_premium, total); the
    scenario states only the basket figure, so the rows echo the request (an option BUY's premium row is the
    request's own quantity x limit, i.e. no top-up) and carry no other figure. The basket's initial and final
    totals are ``_stand_in_margin`` of the request (test data), so two baskets differ."""
    out = json.loads(json.dumps(reply))
    rows = []
    orders = json.loads(body or "[]", parse_float=Decimal)
    if not orders:  # no basket to price (a bare parser probe): the scenario's own stated figure stands
        return out
    out["data"]["initial"] = {"total": float(_stand_in_margin(orders, strikes or {}))}  # float-ok: synthetic reply
    out["data"]["final"] = dict(out["data"]["initial"])
    for order in orders:
        row = {"tradingsymbol": order["tradingsymbol"], "exchange": order["exchange"], "total": 0}
        if order.get("transaction_type") == "BUY":
            row["option_premium"] = _times(order["quantity"], order["price"])
        rows.append(row)
    out["data"]["orders"] = rows
    return out


_FIRST_TOKEN = 5_000_000  # synthetic exchange tokens: above every real one (BFO reaches ~1.1M); x256 stays in int32
_FEED_STATES = frozenset({"ok", "stale", "missing"})
_REST_STATES = frozenset({"ok", "failed"})


log = logging.getLogger(__name__)

#: READ-ONLY twin lookup: a scenario tradingsymbol that is also a live catalogue contract (same Zerodha symbol).
_TWIN_SQL = (
    "SELECT b.broker_symbol, b.broker_token, c.exchange_token, c.exchange_segment, c.expiry, c.strike, "
    "c.instrument_type FROM {contracts} AS c "
    "JOIN {broker_rows} AS b ON b.contract_id = c.id "
    "WHERE NOT c.retired AND NOT c.delisted AND b.broker = 'zerodha' "
    "AND b.broker_symbol = ANY(CAST(:symbols AS TEXT[]))")


class ScenarioRefused(RuntimeError):
    """Scenario mode was requested outside APP_ENV development/test, or names no valid scenario."""


def _raw() -> str:
    """THE one read of OFO_SCENARIO (blank = not set)."""
    return os.environ.get(ENV_NAME, "").strip()


def scenario_requested() -> bool:
    return bool(_raw())


def require_dev_or_test(app_env: str | None) -> None:
    if app_env not in OPEN_ENVIRONMENTS:
        raise ScenarioRefused(f"{ENV_NAME} is a development/test-only setting: it needs APP_ENV=development or test")


def require_no_live_market(live_requested: bool) -> None:
    """Start-up refusal (API and worker): scenario test data and the real Kite feed (LIVE_MARKET) never run together."""
    if live_requested:
        raise ScenarioRefused(f"{ENV_NAME} cannot run with LIVE_MARKET on: test data and the real market never mix")


def current_id() -> str | None:
    """The scenario id the process runs under (the marker the server writes on a new strategy), or None when the mode
    is off. No load and no environment check here: start-up already refused a bad setting."""
    return _raw() or None


_ALIAS = re.compile(r"[a-z][a-z_]{0,15}")
SCOPE_PARAM = "scope_scenario_id"


def in_scope(marker: str | None, mode: str | None) -> bool:
    """THE isolation rule (IC e2e decision 4), one place: live mode (``mode`` None) owns only real strategies (marker
    None); scenario mode owns only the strategies of its own scenario. Every background / monitor / settlement /
    reconcile reader goes through this or ``scope_clause`` (its SQL twin)."""
    return marker is None if mode is None else marker == mode


def scope_clause(alias: str) -> tuple[str, dict[str, str]]:
    """The SQL twin of ``in_scope`` for the process mode, on the strategies row ``alias``: live ->
    ``<alias>.scenario_id IS NULL``; scenario -> ``<alias>.scenario_id = :scope_scenario_id`` with its bound value.
    ``alias`` is a constant SQL alias (refused otherwise, so no request text ever reaches the SQL)."""
    if not _ALIAS.fullmatch(alias):
        raise ValueError(f"not a SQL alias: {alias!r}")
    sid = current_id()
    if sid is None:
        return f"{alias}.scenario_id IS NULL", {}
    return f"{alias}.scenario_id = :{SCOPE_PARAM}", {SCOPE_PARAM: sid}


def is_path(scenario_id: str) -> bool:
    return bool(_PATH_ID.fullmatch(scenario_id))


def last_frame(scenario_id: str) -> int:
    """The last frame index of a path scenario (0 for a one-snapshot ADJ scenario)."""
    if not is_path(scenario_id):
        return 0
    spec = PATHS / f"{scenario_id}.json"
    if not spec.is_file():
        raise ScenarioRefused(f"{ENV_NAME}: no such path scenario in the library")
    return len(json.loads(spec.read_text(encoding="utf-8"))["frames"]) - 1


def frame_path(scenario_id: str, frame: int) -> pathlib.Path:
    """The generated snapshot of frame ``frame`` of a path scenario; refuses a frame outside 0..last."""
    if not _PATH_ID.fullmatch(scenario_id):
        raise ScenarioRefused(f"{ENV_NAME}: {scenario_id!r} is not a path scenario")
    if not isinstance(frame, int) or isinstance(frame, bool) or frame < 0:
        raise ScenarioRefused(f"{ENV_NAME}: frame {frame!r} is not a frame index")
    folder = PATHS / scenario_id
    path = folder / f"frame-{frame:03d}.json"
    if path.resolve().parent != folder.resolve() or not path.is_file():
        raise ScenarioRefused(f"{ENV_NAME}: {scenario_id} has no frame {frame}")
    return path


def scenario_path(scenario_id: str) -> pathlib.Path:
    """The fixture file of a scenario id; refuses anything but ``ADJ-nn`` (+ one letter a-e) or ``PATH-nn`` naming a
    file there (a path scenario starts at its frame 0)."""
    if not _ID.fullmatch(scenario_id):
        raise ScenarioRefused(f"{ENV_NAME} must look like ADJ-02, ADJ-20a or PATH-01")
    if is_path(scenario_id):
        return frame_path(scenario_id, 0)
    path = FIXTURES / f"{scenario_id}.json"
    if path.resolve().parent != FIXTURES or not path.is_file():
        raise ScenarioRefused(f"{ENV_NAME}: no such scenario in the library")
    return path


def read(scenario_id: str, frame: int | None = None, **json_kw: Any) -> dict:
    """THE one read of a scenario fixture file: the scenario's own file, or frame ``frame`` of a path scenario. Every
    reader goes through here (tests_app/test_scenario_catalogue_guard.py), so a fixture change lands once."""
    path = scenario_path(scenario_id) if frame is None else frame_path(scenario_id, frame)
    return json.loads(path.read_text(encoding="utf-8"), **json_kw)


@functools.cache
def library_numbers() -> dict[tuple[str, str], int]:
    """One synthetic token number per ``(exchange, tradingsymbol)`` across the WHOLE library (every ADJ file and every
    path's frame 0; later frames list nothing new), so no two scenarios give one token to two symbols and one test
    database holds every scenario's instrument list at once, nothing ever delisted and re-listed
    (knowledge/findings/fixture-dates-expire-with-the-clock.json)."""
    keys: set[tuple[str, str]] = set()
    for path in [*FIXTURES.glob("ADJ-*.json"), *PATHS.glob("PATH-*/frame-000.json")]:
        doc = json.loads(path.read_text(encoding="utf-8"))
        keys.update((doc.get("exchange", "NFO"), r["tradingsymbol"])
                    for c in doc["market"].get("chains") or [] for r in c["rows"])
    return {k: i for i, k in enumerate(sorted(keys), start=1)}


def _at(text: object) -> datetime.datetime:
    try:
        at = datetime.datetime.fromisoformat(str(text))
    except ValueError:
        raise ScenarioRefused("scenario clock is not an ISO time") from None
    if at.tzinfo is None:
        raise ScenarioRefused("scenario clock has no offset")
    return at


def instrument_id(lc: Any) -> str:
    """The platform's instrument id of a contract: ``<exchange_segment>:<exchange_token>``."""
    return f"{lc.contract.exchange_segment}:{lc.contract.exchange_token}"


def _paise(value: object) -> int:
    return int(Decimal(str(value)).scaleb(2).to_integral_value())  # rupees -> integer paise, as Kite sends them


def _full_packet(token: int, row: Mapping[str, Any], ts: int) -> bytes:
    """A Kite full-mode packet (184 bytes, layout of ofo.marketdata.kite_frames): ltp, OI, exchange time, one depth
    level per side (bid / ask; a missing side is price 0 = absent, F-29)."""
    ltp = _paise(row["ltp"])
    head = struct.pack(">i10i", token, ltp, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    tail = struct.pack(">iiiii", ts, int(row.get("oi") or 0), 0, 0, ts)
    levels = b""
    for side in ("bid", "ask"):
        quoted = row.get(side) is not None
        levels += struct.pack(">iihh", 650 if quoted else 0, _paise(row[side]) if quoted else 0,
                              5 if quoted else 0, 0)
        levels += struct.pack(">iihh", 0, 0, 0, 0) * 4
    return head + tail + levels


def _index_packet(token: int, spot: object, ts: int, market: dict | None = None) -> bytes:
    """A Kite index packet (32 bytes: ltp, high, low, open, close, change, exchange time). ``market``: the scenario's
    ``day_open`` / ``prev_close`` go in the open / close fields (GC-IC1 5b: the index's day values reach the check
    through the real decoder and ``QuoteBook.latest_day_stats``); null -> 0 (absent)."""
    m = market or {}

    def field(key: str) -> int:
        return 0 if m.get(key) is None else _paise(m[key])
    return struct.pack(">i6ii", token, _paise(spot), 0, 0, field("day_open"), field("prev_close"), 0, ts)


def _frame(packets: list[bytes]) -> bytes:
    out = len(packets).to_bytes(2, "big")
    for p in packets:
        out += len(p).to_bytes(2, "big") + p
    return out


@dataclass
class Scenario:
    """One loaded scenario: its parsed contracts, fed provider and broker answers."""

    scenario_id: str
    data: dict
    clock_at: datetime.datetime
    provider: KiteProvider
    rows_by_id: dict[str, dict]  # instrument_id -> the scenario chain row (low-OI state, listed, tradable)
    frame: int = 0  # the path frame the provider holds (0 for a one-snapshot scenario)
    clock_box: list[datetime.datetime] | None = None  # the provider's clock reads this box (moved with the frame)

    def clock(self) -> datetime.datetime:
        return self.clock_at

    def move_to(self, frame: int) -> None:
        """Feeds frame ``frame`` of a path scenario through the provider's real frame parser (every priced chain row
        and the index, received at the frame's own clock) and moves the scenario's clock to it. Same frame -> no-op."""
        if frame == self.frame:
            return
        data = read(self.scenario_id, frame)
        at = _at((data.get("clock") or {}).get("ist"))
        master = self.provider.instrument_master()
        token_of = {lc.broker_refs[0].broker_symbol: int(lc.broker_refs[0].broker_token) for lc in master}
        id_of = {lc.broker_refs[0].broker_symbol: instrument_id(lc) for lc in master}
        state = data.get("data_state") or {}
        received = at - datetime.timedelta(seconds=int(state.get("age_seconds") or 0))
        ts = int(received.timestamp())
        packets, rows_by_id = [], {}
        for chain in data["market"].get("chains") or []:
            for row in chain["rows"]:
                sym = row["tradingsymbol"]
                if sym in token_of and row.get("ltp") is not None:
                    packets.append(_full_packet(token_of[sym], row, ts))
                    rows_by_id[id_of[sym]] = row
        if state.get("feed", "ok") != "missing":
            index = next(lc for lc in master if lc.contract.expiry is None)
            packets.append(_index_packet(int(index.broker_refs[0].broker_token), data["market"]["spot"], ts,
                                         data["market"]))
        if self.clock_box is not None:
            self.clock_box[0] = at
        self.provider.on_frame(_frame(packets), received)  # the real frame parser
        self.data, self.clock_at, self.rows_by_id, self.frame = data, at, rows_by_id, frame

    @property
    def rate(self) -> Decimal:
        return Decimal(str(self.data["market"].get("rate") or "0.065"))

    @property
    def data_state(self) -> dict:
        return dict(self.data.get("data_state") or {})

    def banner(self) -> str:
        return f"Scenario {self.scenario_id} - test data, not the market"

    def low_oi_state(self, instrument_id: str) -> str | None:
        row = self.rows_by_id.get(instrument_id)
        return None if row is None else (row.get("low_oi") or {}).get("state")

    # ---- broker answers in Kite's own reply shapes ------------------------------------------------------------
    def margin_transport(self, method: str, url: str, headers: dict[str, str], body: str | None) -> tuple[int, str]:
        """``KiteMargin``'s transport seam: the scenario's margin reply as Kite sends it."""
        margin = self.data["broker"]["margin"]
        state = margin.get("state")
        if method == "GET":  # the available-funds call (/user/margins): answered normally in every state
            return 200, json.dumps(margin["funds_reply"])
        if state == "stated":
            return 200, json.dumps(_reply_for_basket(margin["reply"], body, self._strikes()))
        if state == "empty":  # Zerodha answered in full and stated no figure: the rows echo the request, no total
            return 200, json.dumps(_empty_reply_for_basket(margin["reply"], body))
        if state == "failed":
            return 504, json.dumps(margin["reply"])
        raise ScenarioRefused(f"unknown margin state {state!r}")

    def _strikes(self) -> dict[str, Decimal]:
        return {r["tradingsymbol"]: Decimal(str(r["strike"])) for c in self.data["market"]["chains"]
                for r in c["rows"]}

    def quote_reply(self) -> dict:
        """Kite ``GET /quote`` reply for the position's legs; a ``not found`` leg is absent from ``data``."""
        data: dict[str, dict] = {}
        exchange = self.data.get("exchange", "NFO")
        for leg in self.data["broker"]["quote"]["legs"]:
            state = leg.get("state")
            if state == "not found":
                continue
            if state != "stated":
                raise ScenarioRefused(f"unknown quote leg state {state!r}")
            data[f"{exchange}:{leg['tradingsymbol']}"] = {
                "last_price": leg["last_price"], "timestamp": leg["timestamp"], "depth": leg["depth"]}
        return {"status": "success", "data": data}

    def rest_index_quote(self) -> tuple[int, dict]:
        """Kite ``GET /quote?i=NSE:NIFTY 50`` (REST index spot, F-76) as (HTTP status, reply)."""
        state = self.data_state.get("rest", "ok")
        if state == "failed":
            return 504, {"status": "error", "error_type": "NetworkException", "message": "Gateway timed out",
                         "data": None}
        if state != "ok":
            raise ScenarioRefused(f"unknown REST state {state!r}")
        underlying = self.data["underlying"]
        segment, exchange = _INDEX_OF[underlying]
        name = next(n for (s, _t), (n, _u) in INDEX_ROWS.items() if s == segment)
        stamp = self.clock_at.strftime("%Y-%m-%d %H:%M:%S")
        return 200, {"status": "success", "data": {f"{exchange}:{name}": {
            "last_price": float(Decimal(str(self.data["market"]["spot"]))),  # float-ok: Kite's own JSON shape
            "timestamp": stamp}}}

    # ---- ADR-280 market-wide inputs (GC-ICTRACK task 26): transports for the live clients (``regime_inputs``) ------
    def vix_transport(self, method: str, url: str, headers: dict[str, str], body: str | None) -> tuple[int, str]:
        """``KiteReads``' transport for the India VIX quote: ``market.vix`` = {last, prev_close} -> Kite's quote object
        (``last_price``, ``ohlc.close``); absent -> the name is not in the reply (not found). Other reads: refused."""
        from ofo_app.kite_period_reads import VIX_QUOTE  # noqa: PLC0415
        from ofo_app.kite_reads import index_quote_path  # noqa: PLC0415
        if method != "GET" or not url.endswith(index_quote_path(VIX_QUOTE)):
            return 400, '{"status": "error", "error_type": "InputException", "message": "not in the scenario"}'
        vix = self.data["market"].get("vix")
        data = "{}" if vix is None else (f'{{{json.dumps(VIX_QUOTE)}: {{"last_price": {_num(vix.get("last"))}, '
                                         f'"ohlc": {{"close": {_num(vix.get("prev_close"))}}}}}}}')
        return 200, f'{{"status": "success", "data": {data}}}'

    def day_candles_transport(self, url: str, headers: dict[str, str], *, keys: Mapping[str, str]) -> tuple[int, str]:
        """``KiteHistory``'s transport for ``/instruments/historical/<token>/day``: ``market.daily`` =
        {"underlying": [...], "vix": [...]} of [date, high, low, close]; ``keys`` = Kite token -> that key (the reader
        names the tokens); served inside the asked range; a key absent -> no candles (the reader answers not found)."""
        m = _DAY_URL.search(url)
        if m is None:
            return 400, ""
        token, start, end = m.group(1), datetime.date.fromisoformat(m.group(2)), datetime.date.fromisoformat(m.group(3))
        key = keys.get(token)
        rows = (self.data["market"].get("daily") or {}).get(key) or []
        candles = [f'["{d}T00:00:00+0530", {_num(c)}, {_num(h)}, {_num(lo)}, {_num(c)}, 0]'
                   for d, h, lo, c in rows if start <= datetime.date.fromisoformat(d) <= end]
        return 200, f'{{"status": "success", "data": {{"candles": [{", ".join(candles)}]}}}}'


_DAY_URL = re.compile(r"/instruments/historical/(\d+)/day\?from=(\d{4}-\d{2}-\d{2})&to=(\d{4}-\d{2}-\d{2})")


def _num(value: Any) -> str:
    """A scenario number written as JSON number text, exactly (never through a float); None -> ``null``."""
    if value is None:
        return "null"
    number = Decimal(str(value))
    if not number.is_finite():
        raise ScenarioRefused(f"not a number {value!r}")
    return str(number)


_DB_TIMEOUT_SECONDS = 5  # connect and statement: a dead database must not stall start-up for asyncpg's 60 s
_TWIN_DATABASES = ("ofo_dev", "ofo_test")
_SEGMENT_OF = {"NFO": NSE_FO, "BFO": BSE_FO}


async def _read_twins(symbols: list[str]) -> list[Any]:
    from sqlalchemy import text  # noqa: PLC0415 - only in scenario mode
    from sqlalchemy.ext.asyncio import create_async_engine  # noqa: PLC0415
    from sqlalchemy.pool import NullPool  # noqa: PLC0415

    from ofo_app.catalogue_store import BROKER_ROWS, CONTRACTS  # noqa: PLC0415
    from ofo_app.config import get_settings  # noqa: PLC0415

    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool,  # own loop, own engine, no pool
                                 connect_args={"timeout": _DB_TIMEOUT_SECONDS,
                                               "command_timeout": _DB_TIMEOUT_SECONDS})
    try:
        async with engine.connect() as conn:
            sql = text(_TWIN_SQL.format(contracts=CONTRACTS, broker_rows=BROKER_ROWS))
            return list((await conn.execute(sql, {"symbols": symbols})).all())
    finally:
        await engine.dispose()


def _database_name() -> str | None:
    from sqlalchemy.engine import make_url  # noqa: PLC0415

    from ofo_app.config import get_settings  # noqa: PLC0415

    try:
        return make_url(get_settings().DATABASE_URL).database
    except Exception:  # noqa: BLE001 - an unreadable URL is "not a dev database"
        return None


def match_twins(rows: list[Any], wanted: list[tuple[str, str, Any, Any, str]]) -> dict[str, tuple[int, int]]:
    """The twin of each wanted ``(tradingsymbol, exchange, expiry, strike, type)``: the ONE catalogue row that agrees on
    symbol, exchange segment, expiry, strike and option type. Two matching rows -> no twin for that symbol (warned)."""
    found: dict[str, list[tuple[int, int]]] = {}
    for symbol, exchange, expiry, strike, kind in wanted:
        for r in rows:
            if (r.broker_symbol == symbol and r.exchange_segment == _SEGMENT_OF[exchange]
                    and str(r.expiry) == str(expiry) and Decimal(str(r.strike)) == Decimal(str(strike))
                    and r.instrument_type == kind):
                found.setdefault(symbol, []).append((int(r.broker_token), int(r.exchange_token)))
    out = {}
    for symbol, matches in found.items():
        if len(matches) == 1:
            out[symbol] = matches[0]
        else:
            log.warning("scenario: %d active catalogue rows match %s; it keeps a synthetic token", len(matches), symbol)
    return out


def catalogue_twins(wanted: list[tuple[str, str, Any, Any, str]]) -> dict[str, tuple[int, int]]:
    """``{tradingsymbol: (instrument_token, exchange_token)}`` of the scenario contracts that are live catalogue
    contracts (one read-only SELECT, ofo_dev / ofo_test only). An unreadable catalogue -> {} (all synthetic, warned)."""
    import asyncio  # noqa: PLC0415
    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

    if not wanted:
        return {}
    if _database_name() not in _TWIN_DATABASES:
        log.warning("scenario: DATABASE_URL is not %s; all contracts get synthetic tokens",
                    " or ".join(_TWIN_DATABASES))
        return {}
    symbols = sorted({w[0] for w in wanted})
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:  # a fresh thread: create_app may already be inside a loop
            rows = pool.submit(lambda: asyncio.run(_read_twins(symbols))).result()
    except Exception as exc:  # noqa: BLE001 - no database / no catalogue tables: synthetic tokens, said in the log
        log.warning("scenario: catalogue not read (%s: %s); all contracts get synthetic tokens",
                    type(exc).__name__, str(exc)[:120])
        return {}
    found = match_twins(rows, wanted)
    log.debug("scenario: %d of %d contracts served under the catalogue's own token, the rest synthetic",
              len(found), len(symbols))
    return found


def check_no_repeated_token(rows: list[dict]) -> None:
    """Fail closed: no instrument token, and no exchange token within one exchange, may repeat across the rows."""
    for key in ("instrument_token", "exchange_token"):
        seen: dict[tuple[str, str], str] = {}
        for r in rows:
            ident = (r["exchange"] if key == "exchange_token" else "", r[key])
            if ident in seen:
                raise ScenarioRefused(f"scenario token collision: {key} {r[key]} is carried by both "
                                      f"{seen[ident]} and {r['tradingsymbol']}")
            seen[ident] = r["tradingsymbol"]


def _instrument_rows(scn: dict, twins: Mapping[str, tuple[int, int]] | None = None,
                     ) -> tuple[list[dict], list[tuple[int, dict]], int]:
    """Zerodha instrument-list rows (the real CSV columns) for the index and every LISTED chain row, the (token, row)
    pairs that get a packet, and the index token."""
    underlying, exchange = scn["underlying"], scn.get("exchange", "NFO")
    segment, index_exchange = _INDEX_OF[underlying]
    index_token_ex = next(t for (s, t) in INDEX_ROWS if s == segment)
    index_name = INDEX_ROWS[(segment, index_token_ex)][0]
    index_token = index_token_ex * 256 + _INDEX_SEGMENT_CODE
    rows = [{"instrument_token": str(index_token), "exchange_token": str(index_token_ex), "tradingsymbol": index_name,
             "name": index_name, "last_price": "0", "expiry": "", "strike": "0", "tick_size": "0", "lot_size": "0",
             "instrument_type": "EQ", "segment": "INDICES", "exchange": index_exchange}]
    priced: list[tuple[int, dict]] = []
    code = _SEGMENT_CODE[exchange]
    base = _first_free_exchange_token(twins)  # synthetic ones start above every twin
    numbers = library_numbers()
    extra = len(numbers)  # a chain row outside the library (a test's own dict) numbers after it
    for chain in scn["market"].get("chains") or []:
        for row in chain["rows"]:
            key = (exchange, row["tradingsymbol"])
            if key not in numbers:
                extra += 1
            n = base + numbers.get(key, extra)
            if not row.get("listed", True):
                continue  # not in the instrument list (ADJ-20d)
            token, ex_token = (twins or {}).get(row["tradingsymbol"], (n * 256 + code, n))
            rows.append({"instrument_token": str(token), "exchange_token": str(ex_token),
                         "tradingsymbol": row["tradingsymbol"], "name": underlying, "last_price": "0",
                         "expiry": chain["expiry"], "strike": str(row["strike"]), "tick_size": str(scn["tick"]),
                         # an expiry can state its own lot size (the exchange changes it from one expiry on)
                         "lot_size": str(chain.get("lot", scn["lot"])), "instrument_type": row["type"],
                         "segment": f"{exchange}-OPT", "exchange": exchange})
            if row.get("ltp") is not None:
                priced.append((token, row))
    check_no_repeated_token(rows)
    return rows, priced, index_token


def load(scenario_id: str) -> Scenario:
    """Loads and feeds one scenario (no environment read here: ``current`` passes the id)."""
    scn = read(scenario_id)
    clock_at = _at((scn.get("clock") or {}).get("ist"))
    state = scn.get("data_state") or {}
    feed = state.get("feed", "ok")
    if feed not in _FEED_STATES:
        raise ScenarioRefused(f"unknown feed state {feed!r}")
    if state.get("rest", "ok") not in _REST_STATES:
        raise ScenarioRefused(f"unknown REST state {state.get('rest')!r}")
    wanted = [(r["tradingsymbol"], scn.get("exchange", "NFO"), c["expiry"], r["strike"], r["type"])
              for c in scn["market"].get("chains") or [] for r in c["rows"] if r.get("listed", True)]
    rows, priced, index_token = _instrument_rows(scn, catalogue_twins(wanted))
    listed = list(parse_instruments_rows(rows))  # the real instrument-list parser
    box = [clock_at]  # a path scenario moves it with its frame (``Scenario.move_to``)
    provider = KiteProvider(listed, clock=lambda: box[0])
    provider.subscribe([instrument_id(lc) for lc in listed])
    received = clock_at - datetime.timedelta(seconds=int(state.get("age_seconds") or 0))
    ts = int(received.timestamp())
    provider.on_connected(received)
    packets = [_full_packet(token, row, ts) for token, row in priced]
    if feed != "missing":
        packets.append(_index_packet(index_token, scn["market"]["spot"], ts, scn["market"]))
    if packets:
        provider.on_frame(_frame(packets), received)  # the real frame parser
    by_token = {int(lc.broker_refs[0].broker_token): lc for lc in listed}
    rows_by_id = {instrument_id(by_token[t]): r for t, r in priced}
    return Scenario(scenario_id, scn, clock_at, provider, rows_by_id, 0, box)


_loaded: dict[str, Scenario] = {}  # the one loaded scenario, by id


def current() -> Scenario | None:
    """The running app's scenario, or None when the mode is off. Refuses outside APP_ENV development/test."""
    if not scenario_requested():
        return None
    from ofo_app.config import app_env  # noqa: PLC0415 - late: keep this module import-light

    require_dev_or_test(app_env())
    sid = _raw()
    if sid not in _loaded:
        _loaded.clear()
        _loaded[sid] = load(sid)
    return _loaded[sid]


def scenario_flag() -> str | None:
    """The id the banner shows, or None. Never raises (a read-only status answer); start-up already refused."""
    try:
        scn = current()
    except ScenarioRefused:
        return None
    return None if scn is None else scn.scenario_id


def refuse_orders() -> None:
    """The order refusal (409, catalogue ``scenario_no_orders``) while scenario mode is on; runs before the endpoint's
    own dependencies, so no Kite call and no database write happen."""
    if scenario_requested():
        from ofo_app.errors import Failure  # noqa: PLC0415 - late, like order_path_switch
        from ofo_app.strategy_refused import StrategyRefused  # noqa: PLC0415

        raise StrategyRefused(TEMPLATE, Failure.CONFLICT)


def overrides(scn: Scenario) -> dict[Any, Any]:
    """The dependency overrides (main.create_app installs them) wiring the scenario at the seams the replay
    mode and the tests use: the market context (outcome, chain, indices,
    leg picker, planned entry, tracking all depend on ``outcome.get_market_context``), the answer clock, the stored
    catalogue readers of the chain and leg picker, the margin source, and the shared live feed (sockets)."""
    from ofo.marketdata.fanout import FanOut  # noqa: PLC0415 - only in scenario mode

    from ofo_app.catalogue_picker import PickableContract  # noqa: PLC0415
    from ofo_app.chain_push import ChainCatalogue  # noqa: PLC0415
    from ofo_app.kite_margin import KiteMargin  # noqa: PLC0415
    from ofo_app.live_push import LiveFeed, no_listener  # noqa: PLC0415
    from ofo_app.outcome_margin import OutcomeMargin  # noqa: PLC0415
    from ofo_app.routes import catalogue, chain, leg_edit, leg_picker, live, outcome, planned_entry  # noqa: PLC0415

    ctx = outcome.MarketContext(scn.provider, scn.clock, scn.rate)

    async def scenario_context(read_settings=Depends(outcome.get_request_settings_reader)):  # noqa: B008 - FastAPI dependency
        """The scenario stands in for live, so it prices with the ``pricing.risk_free_rate`` setting in force at each
        request (the scenario's own rate is only the starting value); same helper as the live dependency. A store that
        cannot answer fails closed. Replay mode and unit-test overrides keep their own rate. (No annotation on the
        parameter: this module's postponed annotations cannot see the function-local ``outcome`` import.)"""
        return await outcome.with_rate_in_force(ctx, read_settings)

    feed = LiveFeed(ctx, FanOut(scn.provider))
    # The scenario sends its one frame once (``load``), so it holds every contract it subscribed on the fan-out for
    # the app's life: a socket letting go never brings a contract's subscriber count to zero, so the fan-out never
    # unsubscribes it under the scenario (that parked its quote and the feed bus's drain dropped it for good: every
    # Compare approach then answered "has no price" until a restart, GC-SET 2026-11-01).
    feed.fanout.subscribe(no_listener, [instrument_id(lc) for lc in scn.provider.instrument_master()], max_queue=1)
    contracts: list[Any] = []
    permissions: dict[str, str] = {}
    for lc in scn.provider.instrument_master():
        c = lc.contract
        if c.expiry is None:
            continue  # the index row
        iid = instrument_id(lc)
        contracts.append(PickableContract(contract_id=c.exchange_token, instrument_id=iid,
                                          exchange_segment=c.exchange_segment, exchange_token=c.exchange_token,
                                          instrument_type=c.instrument_type, expiry=c.expiry, strike=c.strike,
                                          lot_size=c.lot_size, symbol=lc.broker_refs[0].broker_symbol))
        row = scn.rows_by_id.get(iid)
        permissions[iid] = "permitted" if row is None or row.get("tradable", True) else "restricted"
    expiries = tuple(sorted({c.expiry for c in contracts}))

    async def chain_reader(underlying: str, expiry: datetime.date) -> ChainCatalogue:
        if underlying != scn.data["underlying"]:
            return ChainCatalogue(expiries=(), contracts=())
        options = tuple(c for c in contracts if c.expiry == expiry)
        return ChainCatalogue(expiries=expiries, contracts=options,
                              permissions={c.instrument_id: permissions[c.instrument_id] for c in options})

    async def futures_reader(underlying: str) -> leg_picker.FuturesCatalogue:
        own = underlying == scn.data["underlying"]
        return leg_picker.FuturesCatalogue(option_expiries=expiries if own else (), futures=())

    async def open_client() -> KiteMargin:
        return KiteMargin(api_key="scenario", access_token="scenario",  # noqa: S106 - no real token: the
                          transport=scn.margin_transport)  # scenario transport never reaches Kite

    async def shown_now(_db: Any, _today: datetime.date) -> datetime.datetime:
        return scn.clock()

    async def shown_date() -> datetime.date:
        return scn.clock().astimezone(IST).date()

    margin = OutcomeMargin(lambda: ("scenario", scn.scenario_id), open_client, clock=scn.clock)
    live.set_replay_feed(lambda: feed)
    return {
        outcome.get_market_context: scenario_context,
        outcome.get_answer_clock: lambda: scn.clock,
        outcome.get_streaming: lambda: None,
        catalogue.get_shown_now: lambda: shown_now,  # #681: days-left from the scenario clock; list currency stays real
        leg_edit.get_edit_shown_date: shown_date,  # #685 item 1: the leg rows' days-left, same clock as the picker
        outcome.get_margin_source: lambda: margin,
        chain.get_chain_reader: lambda: chain_reader,
        leg_picker.get_picker_reader: lambda: chain_reader,
        leg_picker.get_futures_reader: lambda: futures_reader,
        leg_picker.get_feed: lambda: feed,
        planned_entry.get_live_feed: lambda: feed,
    }


FRAMES_TABLE = "public.scenario_frames"
_READ_FRAME = f"SELECT frame FROM {FRAMES_TABLE} WHERE scenario_id = :sid"  # noqa: S608 constant table name
_WRITE_FRAME = (f"INSERT INTO {FRAMES_TABLE} (scenario_id, frame, moved_at) "  # noqa: S608 constant table name
                "VALUES (:sid, :frame, clock_timestamp()) "
                "ON CONFLICT (scenario_id) DO UPDATE SET frame = EXCLUDED.frame, moved_at = EXCLUDED.moved_at")


async def read_frame(conn: Any, scenario_id: str) -> int:
    """The shared frame index of a scenario (API and worker read it on every check). Answer states: a stored frame in
    0..last -> it; no row -> frame 0; a stored frame outside 0..last -> ``ScenarioRefused`` (never a guess); an
    unreadable table -> the database error is raised (the check does not run)."""
    from sqlalchemy import text  # noqa: PLC0415
    row = (await conn.execute(text(_READ_FRAME), {"sid": scenario_id})).first()
    frame = 0 if row is None else int(row[0])
    last = last_frame(scenario_id)
    if not 0 <= frame <= last:
        raise ScenarioRefused(f"{ENV_NAME}: stored frame {frame} is outside 0..{last}")
    return frame


async def write_frame(conn: Any, scenario_id: str, frame: int) -> None:
    """Moves the shared frame index (the dev/test frame route and the tests). The caller commits."""
    from sqlalchemy import text  # noqa: PLC0415
    await conn.execute(text(_WRITE_FRAME), {"sid": scenario_id, "frame": frame})


async def sync_frame(conn: Any, scn: Scenario) -> int:
    """Moves ``scn`` to the stored frame (a one-snapshot scenario never moves). The frame now held."""
    if is_path(scn.scenario_id):
        scn.move_to(await read_frame(conn, scn.scenario_id))
    return scn.frame


def _calls(dependant: Any) -> set[Any]:
    out: set[Any] = set()
    for dep in getattr(dependant, "dependencies", None) or ():
        if dep.call is not None:
            out.add(dep.call)
        out |= _calls(dep)
    return out


#: The guards by module + name: this module never imports the order path (the order-closure scan), only names it.
_REQUIRE_ORDER_PATH = ("ofo_app.order_path_switch", "require_order_path")
_GUARD_PAPER_ORDER = ("ofo_app.scenario_guard", "guard_paper_order")
#: Lane B2: the unknown-outcome block (``ofo_app.order_outcome``): every order route but the Return door (it records an
#: outcome) carries it, so a second order cannot follow an order whose result is not known, whatever its key or body.
_GUARD_PAPER_OUTCOME = ("ofo_app.order_outcome", "guard_paper_outcome")
_GUARD_REAL_OUTCOME = ("ofo_app.order_outcome", "guard_real_outcome")
_RETURN_DOOR = ("POST", "/strategies/{strategy_id}/execution/return")


def _name(fn: Any) -> tuple[str, str]:
    return (getattr(fn, "__module__", ""), getattr(fn, "__qualname__", ""))


def misguarded_order_routes(routes: list[Any]) -> list[tuple[str, str]]:
    """Every order route whose guard is not wired (fail closed at start-up in scenario mode): a REAL route without
    ``refuse_orders`` (directly or through ``order_path_switch.require_order_path``), a PAPER route without
    ``scenario_guard.guard_paper_order``, or a route listed in a set that the app does not serve."""
    seen: set[tuple[str, str]] = set()
    out = []
    for r in routes:
        for m in sorted(getattr(r, "methods", None) or ()):
            key = (m, getattr(r, "path", ""))
            names = {_name(c) for c in _calls(getattr(r, "dependant", None))}
            if key in REAL_ORDER_ROUTES:
                seen.add(key)
                if not names & {_name(refuse_orders), _REQUIRE_ORDER_PATH} or (
                        key != _RETURN_DOOR and _GUARD_REAL_OUTCOME not in names):
                    out.append(key)
            elif key in PAPER_ORDER_ROUTES:
                seen.add(key)
                if _GUARD_PAPER_ORDER not in names or _GUARD_PAPER_OUTCOME not in names:
                    out.append(key)
    out.extend(sorted(ORDER_ROUTES - seen))
    return out


def unclassified_mutating_routes(routes: list[Any]) -> list[tuple[str, str]]:
    """Every (method, path) of a mutating HTTP route in neither ORDER_ROUTES nor NON_ORDER_ROUTES."""
    out = []
    for r in routes:
        for m in sorted(getattr(r, "methods", None) or ()):
            key = (m, getattr(r, "path", ""))
            if m in MUTATING_METHODS and key not in ORDER_ROUTES and key not in NON_ORDER_ROUTES:
                out.append(key)
    return out

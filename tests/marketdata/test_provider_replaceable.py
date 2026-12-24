"""REQ-048 AC-3: a provider can be replaced without changing product-domain logic.

A second, fake provider stands in for Kite and the same domain consumers (fan-out, feed health) run unchanged; no
module outside the Kite adapter imports the Kite modules."""
import ast
import datetime
import pathlib
from decimal import Decimal

import pytest
from ofo.marketdata.fanout import FanOut
from ofo.marketdata.feed_health import FeedState, QuoteBook
from ofo.marketdata.provider import MarketDataProvider, NotSupported, ProviderStatus
from ofo.marketdata.quote import NormalizedQuote, SourceMetadata
from ofo.rules.inputs import DataHealth
from ofo.settings import calc, defaults
WINDOWS = calc.feed_windows(defaults())  # the registry's windows, passed explicitly (REQ-167 AC-4)

pytestmark = pytest.mark.repo_scan

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
T0 = datetime.datetime(2026, 10, 8, 9, 20, 0, tzinfo=IST)
BACKEND = pathlib.Path(__file__).resolve().parent.parent.parent / "backend"


class FakeProvider(MarketDataProvider):
    def __init__(self):
        self.listener = None
        self.subscribed = []
        self.feed = FeedState(windows=WINDOWS)
        self.book = QuoteBook(self.feed)

    def subscribe(self, instrument_ids):
        self.subscribed += list(instrument_ids)

    def unsubscribe(self, instrument_ids): ...
    def live_quote_stream(self, listener): self.listener = listener
    def option_chain_snapshot(self, underlying, expiry): return []
    def instrument_master(self): return []
    def underlying_quote(self, underlying): return None
    def futures_quote(self, underlying, expiry): raise NotSupported
    def historical(self, instrument_id, start, end): raise NotSupported
    def status(self): return ProviderStatus(self.feed.health(T0), self.feed.connected)
    def source_metadata(self): return SourceMetadata(provider="fake", feed_id="fake-1")

    def push(self, instrument_id: str, ltp: str, at: datetime.datetime):
        self.feed.on_data(at)
        q = NormalizedQuote(
            instrument_id=instrument_id, underlying="NIFTY", exchange="NSE", segment="INDEX", instrument_type=None,
            expiry=None, strike=None, ltp=Decimal(ltp), bid=None, ask=None, volume=None, oi=None, oi_change=None,
            iv=None, delta=None, gamma=None, theta=None, vega=None, timestamp=at, source=self.source_metadata(),
            health=DataHealth.AVAILABLE)
        self.book.update(q)
        self.listener(q)


def test_fanout_and_feed_health_run_unchanged_on_a_second_provider():
    fake = FakeProvider()
    fan = FanOut(fake)
    got = []
    fan.subscribe(got.append, ["X:1"])
    fan.subscribe(got.append, ["X:1"])
    assert fake.subscribed == ["X:1"]  # one vendor subscription for two subscribers
    fake.feed.on_connected(T0)
    fake.push("X:1", "100.50", T0)
    fan.pump()
    assert [q.ltp for q in got] == [Decimal("100.50")] * 2
    # the same health rule: 59 s with the feed live (activity every second) keeps the quiet contract available (an index
    # quote is judged by its own age past the ADR-330 (39) limit, 60 s: tests/marketdata/test_index_quote_age.py)
    for s in range(1, 60):
        fake.feed.on_activity(T0 + datetime.timedelta(seconds=s))
    assert fake.book.get("X:1", T0 + datetime.timedelta(seconds=59)).health is DataHealth.AVAILABLE


ADAPTER_FILES = {"kite_frames.py", "kite_provider.py", "kite_ws.py"}  # the market-data Kite adapter (by name)
#: The broker-login Kite adapter (W-058), by path relative to backend/. REQ-063 AC-1: "Broker, market-data and
#: payment integrations each sit behind an adapter." Each entry is part of that adapter, not domain code.
BROKER_ADAPTER_PATHS = {
    "ofo/broker/kite_auth.py": "the Kite login port itself (login URL, checksum, KiteAuthPort) - REQ-063 AC-1",
    "ofo/broker/__init__.py": "re-exports the Kite login port for the adapter's callers - REQ-063 AC-1",
    "ofo_app/kite_client.py": "the HTTP implementation of the Kite login port - REQ-063 AC-1",
    "ofo_app/routes/broker.py": "composition root wiring the Kite login port to its HTTP client - REQ-063 AC-1",
    "ofo_app/scenario_mode.py": "dev/test-only composition root: feeds the Kite market-data provider from an "
                               "adjustment-library scenario through the real frame parser (GC-ADJ1 1b) - REQ-063 AC-1",
    "ofo_app/replay_mode.py": "test-only composition root: feeds the Kite market-data provider from the recorded "
                              "frames for the outcome route (APP_ENV=test only, W-064) - REQ-063 AC-1",
    "ofo_app/execute_replay.py": "test-only composition root (the Execute/return twin of replay_mode.py): builds the "
                                 "Kite read and margin clients on a recorded-files transport and the Kite market-data "
                                 "provider on the recorded depth frame (APP_ENV=test only, W-101) - REQ-063 AC-1",
    "ofo_app/broker_token_store.py": "the broker adapter's token store: ends a session on Kite's TokenException "
                                     "(adapter error type) - REQ-063 AC-1",
    "ofo_app/live_market.py": "live composition root: wires the Kite market-data provider and socket to the owner's "
                              "stored session (W-065; the live twin of replay_mode.py) - REQ-063 AC-1",
    "ofo_app/history_finalize.py": "composition root of the after-close job: wires Kite's historical candle client to "
                                   "the history store (W-067, ADR-066/067) - REQ-063 AC-1",
    # W-080 round 6: the Kite network doors and the modules that make an allow-listed Kite call through them
    # (ofo/broker/kite_endpoints.py, ALLOWED_CALLS / NETWORK_DOORS), all Kite adapter code.
    "ofo/broker/kite_http.py": "the urllib Kite door: checks every call against ALLOWED_CALLS - REQ-073 AC-4",
    "ofo_app/kite_http.py": "the httpx Kite door: its client classes check every request - REQ-073 AC-4",
    "ofo_app/kite_history.py": "Kite's minute-candle client, through the urllib door - REQ-073 AC-4",
    "ofo_app/daily_candles.py": "250-session day-candle cache over KiteHistory, the urllib door - REQ-073 AC-4",
    "ofo_app/kite_margin.py": "Kite's margin client, through the urllib door - REQ-073 AC-4",
    "ofo_app/regime_inputs.py": "ADR-280 margin / VIX / day candles through the Kite clients above - REQ-073 AC-4",
    "ofo_app/kite_reads.py": "Kite's orders/trades/positions read client, through the urllib door - REQ-073 AC-4",
    "ofo_app/kite_period_reads.py": "the per-user minimum-period reads (RD-063): calls the Kite read and margin "
                                    "clients through the one limiter's memo (REQ-118 AC-7) - REQ-063 AC-1",
    "ofo_app/routes/zerodha_account.py": "composition root of the Settings account block (RD-013): wires the Kite "
                                         "read and margin clients' errors to closed reason words (REQ-015 AC-13) "
                                         "- REQ-063 AC-1",
    "ofo_app/outcome_margin.py": "composition point of the outcome screen's Zerodha margin read (ADR-099): calls the "
                                 "Kite margin client for the planned basket, like live_market.py - REQ-063 AC-1",
    "ofo_app/paper_session_checks.py": "composition point of the paper door's circuit-band and margin checks "
                                       "(ADR-330 (67)): calls the Kite quote and margin clients, like "
                                       "outcome_margin.py - REQ-063 AC-1",
    "ofo_app/checked_basket.py": "the one production path to a Kite basket (W-081): wires build_basket to the Kite "
                                 "margin client's verdict (REQ-055 AC-1) - REQ-063 AC-1",
    "ofo_app/kite_replies.py": "the Kite orders/trades/positions reply adapter (W-091): turns Kite's reply rows into "
                               "the domain's fills, position lines and contract keys - REQ-063 AC-1",
    "ofo/instruments/downloader.py":"fetches Kite's instrument list through the urllib door - REQ-073 AC-4",
    "ofo_app/routes/execute.py": "composition root of the Execute route (W-095): wires the Kite read, margin and reply "
                                 "adapters to the gate and checked_basket, like routes/broker.py - REQ-063 AC-1",
    "ofo_app/routes/execution_return.py": "composition root of the return-from-Kite route (W-096): wires the owner's "
                                          "Kite read client and reply adapter to the return logic, like "
                                          "routes/execute.py - REQ-063 AC-1",
    "ofo_app/routes/positions.py": "composition root of the Positions read (W-111): wires the owner's Kite read client "
                                   "and positions/orders reply adapter to W-108's attribution, like "
                                   "routes/execution_return.py - REQ-063 AC-1",
    "ofo_app/kite_broker_reader.py": "the one Zerodha BrokerReader (W-131): glue over the Kite read and margin doors "
                                     "and the reply adapter; REQ-054 AC-2 keeps it the only broker - REQ-063 AC-1",
    "ofo_app/routes/broker_capabilities.py": "composition root of the broker-flags read (W-132, REQ-117): serves "
                                              "Zerodha's declared flags (ofo.broker.kite_flags) as on/off, like "
                                              "routes/positions.py - REQ-063 AC-1",
    "ofo_app/feed_main.py":"the market-data process (REQ-113): builds the one real KiteSocket over "
                              "the bus relay; REQ-063 AC-1 keeps the Kite door out of the API process",
    "ofo_app/price_history_source.py": "composition point of the Strategy Chart's candle read (GC-UI S5-1, B1): picks "
                                       "the Kite adapter's owner_minute_reader so strategy_price_history.py and its "
                                       "route stay vendor-free, like outcome_margin.py; also the paper "
                                       "settlement's index day-close reader (F-72) - REQ-063 AC-1",
    "ofo_app/return_book.py":"the return's Kite reply reader (W-096): today's Kite orders/trades rows -> the "
                              "strategy's book through kite_replies; execution_return.py stays Kite-free - "
                              "REQ-063 AC-1",
}


def _kite_importers(root: pathlib.Path, allowed_paths) -> list[str]:
    offenders = []
    for path in root.rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        if path.name in ADAPTER_FILES or rel in allowed_paths:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [(node.module or "")] + [f"{node.module}.{a.name}" for a in node.names]
            if any(n.split(".")[-1].startswith("kite_") or ".kite_" in n or n.startswith("kite_") for n in names):
                offenders.append(f"{rel}: {names}")
    return offenders


def test_nothing_outside_the_kite_adapter_imports_the_kite_modules():
    assert _kite_importers(BACKEND, BROKER_ADAPTER_PATHS) == []


def test_every_allowlisted_broker_adapter_file_exists_and_cites_req_063():
    for rel, reason in BROKER_ADAPTER_PATHS.items():
        assert (BACKEND / rel).is_file(), rel
        assert "REQ-063 AC-1" in reason or "REQ-073 AC-4" in reason


def test_the_import_scan_would_catch_a_leak(tmp_path):
    leak = tmp_path / "leaky.py"
    leak.write_text("from ofo.marketdata.kite_frames import parse_frame\n", encoding="utf-8")
    node = next(n for n in ast.walk(ast.parse(leak.read_text())) if isinstance(n, ast.ImportFrom))
    names = [(node.module or "")] + [f"{node.module}.{a.name}" for a in node.names]
    assert any(".kite_" in n for n in names)


def test_a_new_importer_of_the_broker_login_port_is_still_flagged(tmp_path):
    # the same scanner on a tree holding one allowlisted adapter file and one domain file importing the Kite port
    (tmp_path / "ofo_app" / "routes").mkdir(parents=True)
    (tmp_path / "ofo" / "strategy").mkdir(parents=True)
    (tmp_path / "ofo_app" / "routes" / "broker.py").write_text("from ofo.broker.kite_auth import login_url\n")
    (tmp_path / "ofo" / "strategy" / "leaky.py").write_text("from ofo.broker.kite_auth import checksum\n")
    (tmp_path / "ofo" / "strategy" / "broker.py").write_text("from ofo_app.kite_client import HttpKiteAuth\n")
    flagged = _kite_importers(tmp_path, BROKER_ADAPTER_PATHS)
    assert sorted(f.split(":")[0] for f in flagged) == ["ofo/strategy/broker.py", "ofo/strategy/leaky.py"]

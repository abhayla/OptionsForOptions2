"""Issue 701 item 17: a contract released while the market is closed keeps its last close readable (ADR-200 (2),
ADR-212, ADR-330 (36)): the builder's outcome read said "no live quote" after an exit released the hold (bus mode: the
next drain forgot the parked quote, and nothing re-sends it until the market opens). Never read once it is open."""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from marketdata._kite_fixture import all_instrument_ids, new_provider, replay
from ofo.marketdata.fanout import FanOut
from ofo.marketdata.kite_provider import IST
from ofo.settings import defaults as _d
from ofo_app.routes.outcome import MarketContext, OutcomeRequest, outcome_response
from outcome.test_same_engine import RATE, definition

CLOSED = datetime.datetime(2026, 10, 8, 16, 0, tzinfo=IST)  # Thursday, after the close
NEXT_OPEN = datetime.datetime(2026, 10, 9, 9, 15, 1, tzinfo=IST)


def _released_after_close():
    """A replayed session, then the market closes and the only holder (the paper read's) lets go: the bus's drain."""
    provider, clock, items = new_provider()
    fanout = FanOut(provider)
    handle = fanout.subscribe(lambda _q: None, all_instrument_ids(items))
    replay(provider, clock)
    plan = definition(provider).legs
    legs = [p.instrument_id for p in plan]
    clock.now = CLOSED
    held = {i: provider.book.get(i, CLOSED).ltp for i in legs}
    fanout.unsubscribe(handle)
    provider.drain_subscription_changes()
    return provider, clock, fanout, legs, held, plan


def _outcome(provider, clock, plan):
    legs = [{"instrument_id": p.instrument_id, "action": p.action.value, "lots": 1,
             "planned_entry": str(p.planned_entry),
             "captured_at": "2026-10-08T09:20:00+05:30"} for p in plan]
    req = OutcomeRequest.model_validate({"underlying": "NIFTY", "legs": legs, "view": "estimated_now"})
    ctx = MarketContext(provider, clock, RATE, None)
    return outcome_response(req, ctx, settings=_d()).model_dump_json()


def test_the_builder_read_after_a_release_in_a_closed_market_still_has_the_close():
    provider, clock, _fanout, legs, held, plan = _released_after_close()
    assert "no live quote" not in _outcome(provider, clock, plan)
    assert {i: provider.book.get(i, CLOSED).ltp for i in legs} == held


def test_a_new_holder_in_the_closed_market_reads_the_same_close():
    provider, clock, fanout, legs, held, plan = _released_after_close()
    fanout.subscribe(lambda _q: None, legs)  # the builder's socket
    assert "no live quote" not in _outcome(provider, clock, plan)
    assert {i: provider.book.get(i, CLOSED).ltp for i in legs} == held


def test_a_released_close_is_never_read_once_the_market_is_open():
    provider, clock, fanout, legs, _held, _plan = _released_after_close()
    fanout.subscribe(lambda _q: None, legs)
    for now in (NEXT_OPEN,):
        clock.now = now
        for i in legs:
            assert provider.book.get(i, now) is None
            assert provider.book.latest_depth(i, now) is None
            assert provider.book.latest_day_stats(i, now).stats is None
        assert not [q for q in provider.book.quotes(now) if q.instrument_id in legs]


def test_a_release_while_the_market_is_open_is_still_unreadable_after_the_close():
    """ADR-200 (2): a price from before the release is not the close: never served as it."""
    provider, clock, items = new_provider()
    fanout = FanOut(provider)
    handle = fanout.subscribe(lambda _q: None, all_instrument_ids(items))
    replay(provider, clock)
    legs = [p.instrument_id for p in definition(provider).legs]
    fanout.unsubscribe(handle)
    provider.drain_subscription_changes()
    clock.now = CLOSED
    assert all(provider.book.get(i, CLOSED) is None for i in legs)


def test_a_kept_close_is_not_served_as_the_close_of_a_later_day():
    provider, clock, _fanout, legs, _held, _plan = _released_after_close()
    friday_evening = datetime.datetime(2026, 10, 9, 16, 0, tzinfo=IST)
    clock.now = friday_evening
    assert all(provider.book.get(i, friday_evening) is None for i in legs)

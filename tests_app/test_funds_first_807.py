"""Issue 807: the approaches request reads the funds BEFORE the baskets only when it reads more than one basket.

A one-basket request (the Adjust drawer's "as it stands" read, inside the browser's 10 s) runs funds and basket
together, so it takes one call's time; with several baskets a failed funds read sends none of them.
"""
from __future__ import annotations

import datetime
import sys
import time
from http import HTTPStatus
from pathlib import Path

import pytest
from ofo.adjustment.approaches import NO_CHANGE
from ofo_app.kite_margin import BasketOrder, KiteMargin
from ofo_app.outcome_margin import OutcomeMargin, RequestFunds

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_adjustment_approaches_route import client_for, load, post

DELAY = 0.4
FAKE_ACCESS = "tok-NOT-REAL"


class SlowTransport:
    """Each call takes ``DELAY``; records (path kind, started, ended). ``funds_fail``: /user/margins answers 500."""

    def __init__(self, *, funds_fail: bool = False) -> None:
        self.funds_fail, self.calls = funds_fail, []

    def __call__(self, method, url, headers, body):
        kind = "funds" if url.endswith("/user/margins") else "basket"
        started = time.monotonic()
        time.sleep(DELAY)
        self.calls.append((kind, started, time.monotonic()))
        if kind == "funds" and self.funds_fail:
            return HTTPStatus.INTERNAL_SERVER_ERROR, "{}"
        return HTTPStatus.OK, '{"status": "success", "data": {"equity": {"enabled": true, "net": 671.5}}}'

    def kinds(self) -> list[str]:
        return [k for k, _s, _e in self.calls]


def margin_seam(transport):
    """The route's ``ApproachMargin`` shape (its request-wide ``funds``) over the real margin reader."""
    async def open_client():
        return KiteMargin(api_key="key", access_token=FAKE_ACCESS, transport=transport)

    source = OutcomeMargin(lambda: ("owner", b"s1"), open_client,
                           clock=lambda: datetime.datetime.now(datetime.UTC))
    funds = RequestFunds()

    async def read(legs):
        orders = tuple(BasketOrder("NFO", x.instrument_id.split(":")[1], x.action, "NRML", "LIMIT", x.lots * 65,
                                   x.planned_entry) for x in legs)
        return await source.margin_for(("owner", b"s1"), orders, funds)
    read.funds = funds
    return read


def run(approaches, *, funds_fail=False) -> SlowTransport:
    t = SlowTransport(funds_fail=funds_fail)
    r = post(client_for(load("ADJ-13"), margin=margin_seam(t)), body={"approaches": approaches})
    assert r.status_code == HTTPStatus.OK, r.text
    return t


def test_807_a_one_basket_request_runs_funds_and_basket_together() -> None:
    t = run([NO_CHANGE])
    assert sorted(t.kinds()) == ["basket", "funds"]
    span = max(e for _k, _s, e in t.calls) - min(s for _k, s, _e in t.calls)
    assert span < 1.5 * DELAY, f"took {span:.2f}s for two {DELAY}s calls"


# A-01: an approach ADJ-13 still builds (ADR-331 refuses its A-05: the moved leg would not be farther out)
@pytest.mark.parametrize("approaches", [None, ["A-01"]], ids=["all", "one approach and the current legs"])
def test_807_a_failed_funds_read_sends_no_basket_when_several_are_read(approaches) -> None:
    t = run(approaches, funds_fail=True)
    assert t.kinds() == ["funds"]

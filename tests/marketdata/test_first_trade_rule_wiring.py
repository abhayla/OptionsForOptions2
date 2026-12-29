"""ADR-353: which providers may build a quote book without the first-trade-of-the-day rule."""
from __future__ import annotations

import pathlib

import pytest

pytestmark = pytest.mark.repo_scan


def test_only_the_test_only_providers_build_a_book_without_the_rule():
    """The Zerodha feed (``live_market``, ``background``) takes the default (on); a new "off" must be added here."""
    backend = pathlib.Path(__file__).resolve().parents[2] / "backend"
    off = {p.name for p in backend.rglob("*.py") if "trade_time_required=False" in p.read_text(encoding="utf-8")}
    assert off == {"replay_mode.py", "execute_replay.py"}

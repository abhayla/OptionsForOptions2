"""Circuit-band check for a leg's limit price (W-078, ADR-080): the one function, kept in ``ofo.order_checks`` so
the paper order door can call it too (ADR-330 (67))."""
from __future__ import annotations

from ofo.order_checks import circuit_block

__all__ = ["circuit_block"]

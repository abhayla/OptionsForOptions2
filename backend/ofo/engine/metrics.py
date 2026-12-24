"""Strategy-level metrics from the exact at-expiry payoff (scenario-calculations.md §3).

Max profit, max loss and breakevens are strategy-level and computed from the payoff, never typed; legs carry
none (§3, T1 #98). For a single-expiry strategy the at-expiry payoff is piecewise linear in the underlying level
with kinks only at the option strikes, so it is fully determined by its exact value at each strike plus the slope
of the two tails. Nothing is sampled on a grid.

Conventions (orchestrator decision under ADR-045, spec basis REQ-033 AC-6 "computed from the payoff"):

- **Lower bound.** An index level cannot go below 0, so the payoff is evaluated at Market = 0 as well as at
  every strike; the downside is always finite and never reported as ``UNLIMITED`` (a SELL 23,000 PE at 80 x 75
  loses at most 1,719,000). Only the **upper tail** (beyond the highest strike) can be ``UNLIMITED``: max profit
  when its slope is positive, max loss when negative.
- **min_pnl / max_loss.** ``min_pnl`` is the signed lowest payoff (``UNLIMITED`` when unbounded below).
  ``max_loss`` is its positive magnitude when it is a loss, and 0 when the strategy cannot lose (then ``min_pnl``
  shows the guaranteed result). The §6 Iron Condor has ``min_pnl`` -8175 and ``max_loss`` 8175.
- **Breakevens** are every level > 0 where the payoff is zero: a sign change between points (interpolated
  exactly), a zero exactly at a strike, and a zero on the upper tail. A flat zero segment between strikes reports
  its two end points; a flat zero upper tail reports only its strike end point. Every derived level (breakeven,
  shifted or after-charges breakeven, loss-region edge) is rounded half-even to 0.01 points at its one producer,
  ``_to_decimal`` (REQ-155 AC-4, F-75: 22771.372 -> 22771.37); a level already on the step is exact.
- **Loss regions** (ADR-072) are the open intervals of the underlying where the payoff is below zero (exactly zero is
  not a loss), read from the same payoff: between consecutive knots (0, every strike, every exact zero) the payoff is
  linear, so its sign at the midpoint is its sign on the whole interval; the upper tail's sign is taken one point past
  the last knot. Signs are decided in exact fractions before any 0.01 rounding of a bound. Never inferred from the
  breakevens: a zero can be a touch or the end of a flat stretch. A single zero point between two loss intervals (a
  touch from below, always at a strike) does not split the region: it is carried as the region's "except" level
  (issue #172), so regions never touch. Likewise a profit or zero stretch between two loss regions that is narrower
  than the 0.01 display step (both edges round to one level) is carried as an "except" level - the stretch's
  highest-P&L knot, a strike - never merged away (W-066 round 8).
- **Multi-expiry** strategies have no exact at-expiry payoff and raise ``MultiExpiryError``.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from fractions import Fraction
from typing import Final

from ofo.engine import legs
from ofo.engine.legs import Instrument, Leg
from ofo.engine.strategy import Strategy
from ofo.money import HUNDREDTH


class _Unlimited:
    """Sentinel for a max profit or max loss with no bound."""

    _instance: _Unlimited | None = None

    def __new__(cls) -> _Unlimited:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "UNLIMITED"


UNLIMITED: Final = _Unlimited()


class MultiExpiryError(ValueError):
    """Exact at-expiry metrics were asked for a strategy whose legs expire on different dates."""


#: One expiry loss region: ``(lower, upper)``, or ``(lower, upper, excepts)`` when single zero points split the loss
#: inside it (``excepts`` = those levels, ascending, strictly inside; issue #172). None = an open end.
LossRegion = (tuple[Decimal | None, Decimal | None]
              | tuple[Decimal | None, Decimal | None, tuple[Decimal, ...]])


@dataclass(frozen=True)
class StrategyMetrics:
    max_profit: Decimal | _Unlimited
    min_pnl: Decimal | _Unlimited
    max_loss: Decimal | _Unlimited
    breakevens: tuple[Decimal, ...]
    #: Expiry loss regions (P&L below zero), ordered and never touching (ADR-072); see ``LossRegion``.
    loss_regions: tuple[LossRegion, ...] = ()
    #: #685 item 5c: the finite max profit is reached only at index 0 (unhedged long puts, short futures)
    max_profit_at_zero: bool = False


def _upper_tail_slope(leg: Leg) -> int:
    """Payoff slope (rupees per point) of one leg above every strike: calls and futures move, puts are flat.

    The sign comes from the engine's one P&L convention: the leg's P&L change when its long value rises by the
    long slope (1 for CE/FUT, 0 for PE), i.e. ``position_pnl(leg, slope) - position_pnl(leg, 0)``.
    """
    long_slope = Decimal(0) if leg.instrument is Instrument.PE else Decimal(1)
    change = legs.position_pnl(leg, long_slope) - legs.position_pnl(leg, Decimal(0))
    return int(change)


def _to_decimal(value: Fraction) -> Decimal:
    """The ONE producer of every derived level (breakevens, shifted and after-charges breakevens, loss-region edges and
    except levels): the exact level rounded HALF-EVEN to the 0.01 point step (REQ-155 AC-4, F-75; the §3 rule, and the
    same rounding ``engine.display.format_points`` prints with, so no shown level moves). A level already on the step
    is returned exactly as before, digits unchanged (``22000`` stays ``22000``, ``22860.45`` stays ``22860.45``), so
    every reply that carried it is byte-identical. Example: 22771.372 -> 22771.37; 22771.365 -> 22771.36; 22771.375
    -> 22771.38. Signs and regions are decided on the exact ``Fraction`` before this rounding."""
    with localcontext() as ctx:
        ctx.prec = 60
        result = Decimal(value.numerator) / Decimal(value.denominator)
        if Fraction(result) == value and result == result.quantize(HUNDREDTH):
            return result
        return result.quantize(HUNDREDTH, rounding=ROUND_HALF_EVEN)


def _breakeven_levels(zeros: list[Fraction]) -> tuple[Decimal, ...]:
    """The reported breakevens: each exact zero rounded by ``_to_decimal``, ascending. A zero that rounds to 0.00 is
    dropped (§3: breakevens only above 0). Two exact zeros that round to ONE level (a profit or loss stretch narrower
    than 0.01, e.g. 21999.99999 and 22000.00001) are reported once: the list names levels, and the stretch itself is
    carried by the loss regions as an "except" level or a single-level region (ADR-072, W-066 round 8)."""
    return tuple(dict.fromkeys(level for level in map(_to_decimal, zeros) if level > 0))


def _shown(level: Decimal) -> Decimal:
    """``level`` as the display prints it: rounded half-even to the 0.01 point step (engine.display.format_points)."""
    return level.quantize(HUNDREDTH, rounding=ROUND_HALF_EVEN)


def _breakevens(points: list[Decimal], values: list[Decimal], upper_slope: int) -> list[Fraction]:
    """Zeros of the payoff over [0, inf): at a point, between two points, or on the upper tail; levels > 0 only."""
    found: set[Fraction] = set()
    for i, (point, value) in enumerate(zip(points, values, strict=True)):
        if value == 0:
            found.add(Fraction(point))
        if i + 1 < len(points):
            nxt = values[i + 1]
            if (value < 0 < nxt) or (nxt < 0 < value):
                k0, k1 = Fraction(point), Fraction(points[i + 1])
                v0, v1 = Fraction(value), Fraction(nxt)
                found.add(k0 + (0 - v0) * (k1 - k0) / (v1 - v0))
    last = Fraction(points[-1])
    if upper_slope != 0:
        x = last - Fraction(values[-1]) / upper_slope
        if x > last:
            found.add(x)
    return sorted(x for x in found if x > 0)


def _loss_regions(points: list[Decimal], values: list[Decimal], upper_slope: int,
                  zeros: list[Fraction]) -> tuple[LossRegion, ...]:
    """The open intervals of [0, inf) where the payoff is below zero, merged across a knot whose own P&L is below zero
    or exactly zero (then the knot is carried as an "except" level of the region)."""
    pts = [Fraction(p) for p in points]
    vals = [Fraction(v) for v in values]

    def pnl(x: Fraction) -> Fraction:
        if x >= pts[-1]:
            return vals[-1] + upper_slope * (x - pts[-1])
        for i in range(len(pts) - 1):
            if pts[i] <= x <= pts[i + 1]:
                return vals[i] + (vals[i + 1] - vals[i]) * (x - pts[i]) / (pts[i + 1] - pts[i])
        raise AssertionError("unreachable: x lies inside [0, last strike]")

    knots = sorted(set(pts) | set(zeros))
    # one entry per interval: (lower, upper-or-None, is_loss); the last interval is the open upper tail
    intervals = [(knots[i], knots[i + 1], pnl((knots[i] + knots[i + 1]) / 2) < 0) for i in range(len(knots) - 1)]
    intervals.append((knots[-1], None, pnl(knots[-1] + 1) < 0))
    # one entry per region: [lower, upper, exact zero points inside it]. Two loss intervals meeting at a knot are ONE
    # region: merged plainly when the knot's own P&L is below zero, and with the knot as an "except" level when it is
    # exactly zero (a single zero point inside a loss; ADR-072, issue #172), never two touching regions.
    regions: list[list] = []
    for lo, hi, is_loss in intervals:
        if not is_loss:
            continue
        if regions and regions[-1][1] == lo:
            if pnl(lo) == 0:
                regions[-1][2].append(lo)
            regions[-1][1] = hi
        else:
            regions.append([None if lo == 0 and pnl(lo) < 0 else lo, hi, []])
    # Edges are shown rounded to 0.01, so two edges can round to one level: a region narrower than a paisa becomes a
    # single-level region (lower == upper, kept: ADR-072 names every loss region). Two regions whose edges PRINT as one
    # level (compared at the 0.01 display step, so an exact edge like 22,399.995 counts too) across a real (exact) gap
    # - a profit or zero stretch narrower than the display step - are never joined silently, nor listed as touching:
    # they become one region with the gap's best level as an "except" level (W-066 round 8, verifier's shape E). That
    # level is the knot of the gap with the highest P&L, so its own P&L is >= 0 (a positive gap peaks at a strike).
    out: list[list] = []
    prev_hi: Fraction | None = None
    for lo, hi, excepts in regions:
        d_lo = None if lo is None else _to_decimal(lo)
        d_hi = None if hi is None else _to_decimal(hi)
        d_ex = [_to_decimal(z) for z in excepts]
        if out and lo is not None and out[-1][1] is not None and _shown(d_lo) <= _shown(out[-1][1]):
            # the gap's ends are exact zeros (knots), so the best knot's P&L is >= 0 by construction
            best = max((k for k in knots if prev_hi <= k <= lo), key=lambda k: (pnl(k), -k))
            out[-1][1] = d_hi
            out[-1][2].append(_to_decimal(best))
            out[-1][2].extend(d_ex)
        else:
            out.append([d_lo, d_hi, d_ex])
        prev_hi = hi
    # An except level is a strike (a zero inside a loss is a kink) and each side of it is negative up to at least the
    # next strike, so it stays strictly inside its rounded region; the LevelRegions slot refuses it otherwise.
    return tuple((lo, hi, tuple(ex)) if ex else (lo, hi) for lo, hi, ex in out)


def loss_magnitude(worst: Decimal | _Unlimited) -> Decimal | _Unlimited:
    """THE one step from a signed worst result to a max loss (§3): its magnitude when below zero, else 0; UNLIMITED
    stays. Every flat amount (charges, booked P&L) goes into ``worst`` first: added to a max loss already floored at 0,
    it would read as a loss on a position whose worst result is still a profit (#948)."""
    if isinstance(worst, _Unlimited):
        return worst
    return -worst if worst < 0 else Decimal(0)


def strategy_metrics(strategy: Strategy) -> StrategyMetrics:
    """Exact max profit, min P&L, max loss and breakevens of a single-expiry strategy's at-expiry payoff."""
    if not strategy.is_single_expiry:
        raise MultiExpiryError(
            "exact at-expiry metrics need every leg on one expiry; this strategy has "
            f"{len({leg.expiry for leg in strategy.legs})} expiries (estimated metrics are a separate item)"
        )
    # The payoff on [0, inf) is linear between 0 and the strikes; its extremes lie at these points or on the
    # upper tail. Strikes are validated > 0, so 0 is always the first point.
    points = [Decimal(0)] + sorted({leg.strike for leg in strategy.legs if leg.is_option})
    values = [strategy.expiry_pnl_at(p) for p in points]
    upper_slope = sum(_upper_tail_slope(leg) for leg in strategy.legs)

    max_profit: Decimal | _Unlimited = UNLIMITED if upper_slope > 0 else max(values)
    min_pnl: Decimal | _Unlimited = UNLIMITED if upper_slope < 0 else min(values)
    zeros = _breakevens(points, values, upper_slope)
    breakevens = _breakeven_levels(zeros)
    return StrategyMetrics(max_profit=max_profit, min_pnl=min_pnl, max_loss=loss_magnitude(min_pnl),
                           breakevens=breakevens,
                           loss_regions=_loss_regions(points, values, upper_slope, zeros),
                           max_profit_at_zero=max_profit is not UNLIMITED and (len(values) > 1 or upper_slope < 0)
                           and all(values[0] > v for v in values[1:]))


def worst_after_charges(metrics: StrategyMetrics, charges: Decimal | None) -> Decimal | _Unlimited | None:
    """ADR-341: the signed worst result at expiry with the round-trip ``charges`` off, the figure a PLACED trade shows
    (+702.29 when even the worst case ends above zero). None when the charges were not priced: the worst result after
    them is then not known and is never given as a profit."""
    if charges is None:
        return None
    return metrics.min_pnl if isinstance(metrics.min_pnl, _Unlimited) else metrics.min_pnl - charges


def maximums_after_charges(metrics: StrategyMetrics, charges: Decimal | None
                           ) -> tuple[Decimal | _Unlimited, Decimal | _Unlimited]:
    """ADR-082 (2): (max profit, max loss) with the round-trip ``charges`` inside: both the best and the
    worst result move down by them. An UNLIMITED side stays UNLIMITED; ``charges`` None (not priced) leaves both as they
    are. Max profit is signed: below zero when the charges are more than the strategy can make. Max loss is 0 when the
    worst result is still not below zero after the charges (#948: worst +750 less 47.71 is no loss, not 47.71)."""
    if charges is None:
        return metrics.max_profit, metrics.max_loss
    return (metrics.max_profit if isinstance(metrics.max_profit, _Unlimited) else metrics.max_profit - charges,
            loss_magnitude(worst_after_charges(metrics, charges)))  # type: ignore[arg-type]


def profit_used_by_charges(max_profit: Decimal, charges: Decimal | None) -> Decimal | None:
    """#713: for a ``max_profit`` after ``charges`` (the figure shown) that is not above zero, the profit before them;
    None when a profit is left, the charges are not in the figure, or there was no profit before them either."""
    if max_profit > 0 or charges is None or max_profit + charges <= 0:
        return None
    return max_profit + charges


def profit_before_charges_shown_as_zero(max_profit: Decimal, charges: Decimal | None) -> tuple[bool, Decimal | None]:
    """ADR-364 (proposed): (whether ``max_profit`` is above zero yet shows as 0 in whole rupees (REQ-152 AC-3, half-up),
    the profit before ``charges`` then, None when they are not in the figure)."""
    shown_as_zero = 0 < max_profit < Decimal("0.5")
    return shown_as_zero, max_profit + charges if shown_as_zero and charges is not None else None


def pnl_percent_of_maximums(pnl: Decimal, metrics: StrategyMetrics) -> tuple[Decimal | None, Decimal | None]:
    """(``pnl`` as a percent of max profit, the loss as a positive percent of max loss), unrounded: the two rule inputs
    of ADR-011. A profit gives a negative percent of max loss, a loss a negative percent of max profit. None for a side
    that is UNLIMITED or not above zero: no percent of it exists."""
    profit, loss = metrics.max_profit, metrics.max_loss
    return (None if isinstance(profit, _Unlimited) or profit <= 0 else pnl * 100 / profit,
            None if isinstance(loss, _Unlimited) or loss <= 0 else -pnl * 100 / loss)


def loss_regions_after_charges(strategy: Strategy, charges: Decimal) -> tuple[LossRegion, ...]:
    """W-125 (REQ-082 AC-2): the loss regions of a single-expiry strategy's expiry P&L LESS ``charges`` (a flat amount
    taken off every level, ADR-082). Same region logic as ``strategy_metrics`` (a region is found by walking the pieces,
    never inferred from breakevens alone); ``charges`` of 0 gives ``strategy_metrics(strategy).loss_regions``."""
    if not strategy.is_single_expiry:
        raise MultiExpiryError("loss regions need every leg on one expiry")
    points = [Decimal(0), *sorted({leg.strike for leg in strategy.legs if leg.is_option})]
    values = [strategy.expiry_pnl_at(p) - charges for p in points]
    upper_slope = sum(_upper_tail_slope(leg) for leg in strategy.legs)
    return _loss_regions(points, values, upper_slope, _breakevens(points, values, upper_slope))


def breakevens_with_shift(strategy: Strategy, shift: Decimal) -> tuple[Decimal, ...]:
    """GC-TP R-19b: the at-expiry breakevens of a single-expiry strategy's P&L PLUS a flat ``shift`` (an exit's
    booked P&L / the book's cash). The same zero-finding as ``strategy_metrics`` (``_breakevens``), so a
    shift of 0 gives ``strategy_metrics(strategy).breakevens`` exactly."""
    if not strategy.is_single_expiry:
        raise MultiExpiryError("exact at-expiry breakevens need every leg on one expiry")
    points = [Decimal(0), *sorted({leg.strike for leg in strategy.legs if leg.is_option})]
    values = [strategy.expiry_pnl_at(p) + shift for p in points]
    upper_slope = sum(_upper_tail_slope(leg) for leg in strategy.legs)
    return _breakeven_levels(_breakevens(points, values, upper_slope))

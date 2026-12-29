"""A user's adjustment preferences as the pure adjustment functions take them (REQ-168 AC-1, AC-4; ADR-222 (6), (9)).

Spec basis: REQ-168 AC-1 lists the preferences (approach short-strike delta, roll distances, iron fly days, reduce
divisor, the alert distance with no playbook, the gap-at-open window, the Compare range, steps and move columns);
AC-4 "A change applies at the next check ... every alert line names the value it used"; ADR-222 (1) no number typed in
code: every value here comes from a values mapping the app layer built for ONE user (``user_preferences_store``).

``from_values`` is the one conversion; a missing key is a KeyError (``ofo.settings.value_of``), never a default. The
pure functions take the resulting values as REQUIRED parameters. Standard library and Decimal only.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from ofo.adjustment.approaches import Config
from ofo.settings import hhmm_text, value_of

PREFIX: Final = "adjustments."
SHORT_DELTA_WEEKLY: Final = "adjustments.short_delta_weekly"
SHORT_DELTA_MONTHLY: Final = "adjustments.short_delta_monthly"
ROLL_POINTS_NIFTY: Final = "adjustments.roll_points_nifty"
ROLL_POINTS_SENSEX: Final = "adjustments.roll_points_sensex"
ROLL_BASIS: Final = "adjustments.roll_basis"  # ADR-243 / ADR-331: 1 delta / 2 entry distance / 3 percent from spot
ROLL_PERCENT_WEEKLY: Final = "adjustments.roll_percent_weekly"  # ADR-331 (1)
ROLL_PERCENT_MONTHLY: Final = "adjustments.roll_percent_monthly"
IRON_FLY_MIN_DAYS: Final = "adjustments.iron_fly_min_days"
REDUCE_DIVISOR: Final = "adjustments.reduce_divisor"
PARTIAL_CLOSE_PERCENT: Final = "adjustments.partial_close_percent"  # ADR-238 (2)
UNTESTED_DECAY_PERCENT: Final = "adjustments.untested_decay_percent"  # ADR-238 (3)
NEAR_LEVEL_PERCENT: Final = "adjustments.near_level_percent"
GAP_AT_OPEN_UNTIL: Final = "adjustments.gap_at_open_until"
COMPARE_RANGE_PERCENT: Final = "adjustments.compare_range_percent"
COMPARE_STEPS: Final = "adjustments.compare_steps"
COMPARE_MOVE_SMALL: Final = "adjustments.compare_move_small"
COMPARE_MOVE_LARGE: Final = "adjustments.compare_move_large"
REACHED_STOP_WATCH: Final = "adjustments.reached_stop_watch"  # ADR-358
WATCH_END_OF_DAY: Final = 2  # its registry.json choice "Until the end of that day"
STOP_RESET_WAIT_MINUTES: Final = "adjustments.stop_reset_wait_minutes"  # ADR-358
ENTRY_QUIET_MINUTES: Final = "adjustments.entry_quiet_minutes"  # ADR-358
MISSED_TIME_EXIT: Final = "adjustments.missed_time_exit"  # ADR-358
TWO_EXPIRY_DAY_BASIS: Final = "adjustments.two_expiry_day_basis"  # ADR-358
TRUE_AFTER_ADJUSTMENT: Final = "adjustments.true_after_adjustment"  # ADR-358
WARN_AGAIN: Final = 2  # its registry.json choice "Warn again"
STOP_AFTER_ADJUSTMENT: Final = "adjustments.stop_after_adjustment"  # ADR-358
STOP_RECALCULATE: Final = 2  # its registry.json choice "Recalculate for what is left"
PART_EXIT_COUNTS: Final = "adjustments.part_exit_counts"  # ADR-358
PART_EXIT_NOT_COUNTED: Final = 2  # its registry.json choice "No"
SIDE_CLOSED: Final = "adjustments.side_closed"  # ADR-358
ATTACH_ACTIVE_PLAYBOOK: Final = "adjustments.attach_active_playbook"  # ADR-358
SUGGESTION_ORDER: Final = "adjustments.suggestion_order"  # ADR-358
STOP_CLOSES_WING: Final = "adjustments.stop_closes_wing"  # ADR-358
CONDOR_METHOD: Final = "adjustments.condor_method"  # ADR-262
CONDOR_DELTA_TARGET: Final = "adjustments.condor_delta_target"  # ADR-262
CONDOR_SD_MULTIPLE: Final = "adjustments.condor_sd_multiple"  # ADR-262
CONDOR_POINTS: Final = "adjustments.condor_points"  # ADR-262
CONDOR_WING_NIFTY: Final = "adjustments.condor_wing_nifty"  # ADR-262
CONDOR_WING_SENSEX: Final = "adjustments.condor_wing_sensex"  # ADR-262
KEYS: Final = (SHORT_DELTA_WEEKLY, SHORT_DELTA_MONTHLY, ROLL_POINTS_NIFTY, ROLL_POINTS_SENSEX, IRON_FLY_MIN_DAYS,
               REDUCE_DIVISOR, NEAR_LEVEL_PERCENT, GAP_AT_OPEN_UNTIL, COMPARE_RANGE_PERCENT, COMPARE_STEPS,
               COMPARE_MOVE_SMALL, COMPARE_MOVE_LARGE, PARTIAL_CLOSE_PERCENT, UNTESTED_DECAY_PERCENT,
               ROLL_BASIS, ROLL_PERCENT_WEEKLY, ROLL_PERCENT_MONTHLY,
               REACHED_STOP_WATCH,
               STOP_RESET_WAIT_MINUTES,
               ENTRY_QUIET_MINUTES,
               MISSED_TIME_EXIT,
               TWO_EXPIRY_DAY_BASIS,
               TRUE_AFTER_ADJUSTMENT,
               STOP_AFTER_ADJUSTMENT,
               PART_EXIT_COUNTS,
               SIDE_CLOSED,
               ATTACH_ACTIVE_PLAYBOOK,
               SUGGESTION_ORDER,
               STOP_CLOSES_WING,
               CONDOR_METHOD,
               CONDOR_DELTA_TARGET,
               CONDOR_SD_MULTIPLE,
               CONDOR_POINTS,
               CONDOR_WING_NIFTY,
               CONDOR_WING_SENSEX,
               )


@dataclass(frozen=True)
class CompareView:
    """The Compare chart's span (percent either side of spot), its equal steps and the four move columns' percents."""

    range_percent: Decimal
    steps: int
    move_small: Decimal
    move_large: Decimal

    def moves(self) -> dict[str, Decimal]:
        """Row id -> the signed index move in percent (the row ids are the catalogue's criterion rows)."""
        return {"move_m2": -self.move_large, "move_m1": -self.move_small, "move_p1": self.move_small,
                "move_p2": self.move_large}


@dataclass(frozen=True)
class Preferences:
    approach: Config
    near_level_percent: Decimal
    gap_until: str  # "HH:MM"
    compare: CompareView
    part_exits_count: bool = True  # ADR-358, ADR-255


def from_values(values: Mapping[str, Decimal]) -> Preferences:
    """One user's values (every key in ``KEYS``) as the typed preferences; a missing key raises KeyError."""
    def v(key: str) -> Decimal:
        return value_of(values, key)

    approach = Config({"weekly": v(SHORT_DELTA_WEEKLY), "monthly": v(SHORT_DELTA_MONTHLY)},
                      {"NIFTY": v(ROLL_POINTS_NIFTY), "SENSEX": v(ROLL_POINTS_SENSEX)},
                      int(v(IRON_FLY_MIN_DAYS)), int(v(REDUCE_DIVISOR)), int(v(PARTIAL_CLOSE_PERCENT)),
                      int(v(UNTESTED_DECAY_PERCENT)),
                      roll_percent_from_market={"weekly": v(ROLL_PERCENT_WEEKLY), "monthly": v(ROLL_PERCENT_MONTHLY)},
                      near_level_percent=v(NEAR_LEVEL_PERCENT))
    compare = CompareView(v(COMPARE_RANGE_PERCENT), int(v(COMPARE_STEPS)), v(COMPARE_MOVE_SMALL),
                          v(COMPARE_MOVE_LARGE))
    return Preferences(approach, v(NEAR_LEVEL_PERCENT), hhmm_text(v(GAP_AT_OPEN_UNTIL)), compare,
                       values.get(PART_EXIT_COUNTS) != PART_EXIT_NOT_COUNTED)

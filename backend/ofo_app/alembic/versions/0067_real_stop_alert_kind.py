"""The alert kind ``real_stop_fired`` (ADR-330 (65), (70); issue #787).

A stop reached on a REAL position (a held condor among them) exits nothing, so its alert asks the user and stays until
he answers: an actionable kind, which the CHECK of ``adjustment_suggestions.kind`` (0054) does not list yet.

Number 0067 (0066 is taken on another branch): whichever of the two reaches main later chains onto the other.

Changes (owner-run, one transaction; ADDITIVE: the CHECK allows one value more; no row, column, grant or guard changes).
Old-code compatibility: additive; old code never writes the kind and reads an unknown kind as one with no answers.
downgrade: refuses while a row of the kind exists (it could not be read back under the old CHECK).

Revision ID: 0067_real_stop_alert_kind
Revises: 0065_position_tags
"""
from __future__ import annotations

from alembic import op

revision = "0067_real_stop_alert_kind"
down_revision = "0065_position_tags"
branch_labels = None
depends_on = None

_TABLE = "public.adjustment_suggestions"
_CHECK = "adjustment_suggestions_kind_check"
#: copy of ``ofo.alerts`` kinds (a test compares the two)
KINDS = ("plan_loss_stop", "plan_profit_target", "plan_rupee_loss", "plan_rupee_profit", "plan_time_exit",
         "adjustment_rule", "real_stop_fired", "side_closed", "level_watch", "stop_fired", "settled",
         "orders_placed", "stop_saved")


def _check_sql(kinds: tuple[str, ...]) -> str:
    listed = ", ".join(f"'{k}'" for k in kinds)  # constants of this file only
    return (f"ALTER TABLE {_TABLE} DROP CONSTRAINT {_CHECK}, "
            f"ADD CONSTRAINT {_CHECK} CHECK (kind IS NULL OR kind IN ({listed}))")


def upgrade() -> None:
    op.execute(_check_sql(KINDS))


def downgrade() -> None:
    op.execute(
        f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM {_TABLE} WHERE kind = 'real_stop_fired') THEN "  # noqa: S608
        "RAISE EXCEPTION '0067 downgrade refused: reached-stop alerts exist'; END IF; END $$")
    op.execute(_check_sql(tuple(k for k in KINDS if k != "real_stop_fired")))

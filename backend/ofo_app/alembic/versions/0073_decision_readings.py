"""The reading a decision was made on (issues 802 and 815; ADR-283 (1), ADR-330 (73), ADR-048).

Spec basis: ADR-283 (1) (the market state at a basket's fill is what the rules start from); FR 3.4 (that value's time
is not the order clock when the user confirmed a not-live one); #734 (a fired exit quotes the tick that decided it).

Why: a fired stop or index exit kept the value but not the time of the tick (the order's time is the clock of the
fire), and a basket's facts kept the index value but not whether it was live or a not-live value the user confirmed.

Changes (owner-run, one transaction; ADDITIVE: two new tables, nothing existing changed):
- public.paper_trigger_fire_ticks: one row per fire of a stop or index exit, with the deciding quote's time.
- public.strategy_basket_spot_kinds: 'live' or 'not_live' for one stored basket.
Both are INSERT-ONLY (a guard trigger refuses UPDATE and DELETE, SQLSTATE OF073, and a fire of another strategy's
trigger). The application role has SELECT and column-limited INSERT.
- downgrade: refuses while either table holds a row (the values exist nowhere else).

Old-code compatibility: additive. Old code never reads or writes these tables.

Revision ID: 0073_decision_readings
Revises: 0067_real_stop_alert_kind (move after 0070, 0071 and 0072 when combined)
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic import op

revision = "0073_decision_readings"
down_revision = "0067_real_stop_alert_kind"
branch_labels = None
depends_on = None


def _load(filename: str, name: str):
    path = Path(__file__).with_name(filename)
    found = importlib.util.spec_from_file_location(name, path)
    if found is None or found.loader is None:
        raise RuntimeError(f"cannot load the migration {path}")
    module = importlib.util.module_from_spec(found)
    found.loader.exec_module(module)
    return module


_BASE = _load("0009_minute_history.py", "ofo_migration_0009_for_0073")._BASE

TICKS = "public.paper_trigger_fire_ticks"
KINDS = "public.strategy_basket_spot_kinds"
GUARD = "public.decision_readings_guard"
SQLSTATE = "OF073"
INSERT_COLUMNS = {TICKS: ("trigger_id", "strategy_id", "tick_at"), KINDS: ("strategy_id", "basket_no", "spot_kind")}
TRIGGERS = {TICKS: "paper_trigger_fire_ticks_guard", KINDS: "strategy_basket_spot_kinds_guard"}


def _guard_sql() -> str:
    return f"""
        CREATE OR REPLACE FUNCTION {GUARD}() RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $fn$
        BEGIN
            IF TG_OP <> 'INSERT' THEN
                RAISE EXCEPTION 'decision readings are insert-only' USING ERRCODE = '{SQLSTATE}';
            END IF;
            IF TG_TABLE_NAME = 'paper_trigger_fire_ticks' THEN
                IF NOT EXISTS (SELECT 1 FROM public.paper_triggers t WHERE t.id = NEW.trigger_id
                               AND t.strategy_id = NEW.strategy_id) THEN
                    RAISE EXCEPTION 'a fire tick belongs to a trigger of its own strategy'
                        USING ERRCODE = '{SQLSTATE}';
                END IF;
            END IF;
            RETURN NEW;
        END
        $fn$
        """  # noqa: S608 constant names


def upgrade() -> None:
    role = _BASE._app_role()
    allowlist = _BASE.ALLOWLIST_FUNCTION
    op.execute(f"SELECT {allowlist}('{role}', 'pre')")
    op.execute(
        f"""
        CREATE TABLE {TICKS} (
            id          BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            trigger_id  BIGINT      NOT NULL REFERENCES public.paper_triggers (id),
            strategy_id BIGINT      NOT NULL REFERENCES public.strategies (id),
            tick_at     TIMESTAMPTZ NOT NULL,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
        )
        """
    )
    op.execute(
        f"""
        CREATE TABLE {KINDS} (
            strategy_id BIGINT      NOT NULL,
            basket_no   INTEGER     NOT NULL,
            spot_kind   TEXT        NOT NULL CHECK (spot_kind IN ('live', 'not_live')),
            created_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (strategy_id, basket_no),
            FOREIGN KEY (strategy_id, basket_no) REFERENCES public.strategy_basket_facts (strategy_id, basket_no)
        )
        """
    )
    op.execute(_guard_sql())
    op.execute(f"REVOKE ALL ON FUNCTION {GUARD}() FROM PUBLIC")
    op.execute(f'REVOKE ALL ON FUNCTION {GUARD}() FROM "{role}"')
    for table, columns in INSERT_COLUMNS.items():
        op.execute(f"CREATE TRIGGER {TRIGGERS[table]} BEFORE INSERT OR UPDATE OR DELETE ON {table} "
                   f"FOR EACH ROW EXECUTE FUNCTION {GUARD}()")
        op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
        op.execute(f'REVOKE ALL ON TABLE {table} FROM "{role}"')
        op.execute(f'GRANT SELECT ON TABLE {table} TO "{role}"')
        op.execute(f'GRANT INSERT ({", ".join(columns)}) ON TABLE {table} TO "{role}"')
    op.execute(f"SELECT {allowlist}('{role}', 'post')")


def downgrade() -> None:
    for table in INSERT_COLUMNS:
        op.execute(
            f"""
            DO $$
            BEGIN
                EXECUTE 'LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE';
                IF EXISTS (SELECT 1 FROM {table}) THEN
                    RAISE EXCEPTION 'refusing downgrade: {table} holds values that exist nowhere else';
                END IF;
            END
            $$
            """  # noqa: S608 constant table name
        )
        op.execute(f"DROP TABLE {table}")
    op.execute(f"DROP FUNCTION {GUARD}()")

"""Which alert a closing paper exit was started from (issue 822; ADR-330 (57), (78)(b)).

Spec basis: ADR-330 (57) (a closed trade says how it ended), (78)(b) ("Exit the position" on an alert answers that alert
only when an exit order is accepted); ADR-048 (the limited application role).

Why: the page sends ``exit_alert_id`` with the exit and the alert took the answer "exit", but nothing kept which order
did it, so a closed trade could only say "your exit". The link is written only when this very request answered the
alert; it is never worked out later from times.

Changes (owner-run, one transaction; ADDITIVE: one new table, nothing existing changed):
- public.paper_exit_alert_links(order_id PK -> paper_orders, strategy_id -> strategies, alert_id ->
  adjustment_suggestions, created_at). INSERT-ONLY: a guard trigger refuses every UPDATE and DELETE, and an INSERT whose
  order or alert is not of that strategy (SQLSTATE OF072). The application role has SELECT and column-limited INSERT.
- downgrade: refuses while the table holds a row (the link exists nowhere else).

Old-code compatibility: additive. Old code never reads or writes the table.

Revision ID: 0072_paper_exit_alert_links
Revises: 0067_real_stop_alert_kind
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic import op

revision = "0072_paper_exit_alert_links"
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


_BASE = _load("0009_minute_history.py", "ofo_migration_0009_for_0072")._BASE

LINKS = "public.paper_exit_alert_links"
GUARD = "public.paper_exit_alert_links_guard"
SQLSTATE = "OF072"
INSERT_COLUMNS = ("order_id", "strategy_id", "alert_id")


def _guard_sql() -> str:
    return f"""
        CREATE OR REPLACE FUNCTION {GUARD}() RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $fn$
        BEGIN
            IF TG_OP <> 'INSERT' THEN
                RAISE EXCEPTION 'exit alert links are insert-only' USING ERRCODE = '{SQLSTATE}';
            END IF;
            IF NOT EXISTS (SELECT 1 FROM public.paper_orders o WHERE o.id = NEW.order_id
                           AND o.strategy_id = NEW.strategy_id AND o.kind = 'exit')
               OR NOT EXISTS (SELECT 1 FROM public.adjustment_suggestions g WHERE g.id = NEW.alert_id
                              AND g.strategy_id = NEW.strategy_id) THEN
                RAISE EXCEPTION 'an exit alert link joins an exit order and an alert of one strategy'
                    USING ERRCODE = '{SQLSTATE}';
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
        CREATE TABLE {LINKS} (
            order_id    BIGINT      PRIMARY KEY REFERENCES public.paper_orders (id),
            strategy_id BIGINT      NOT NULL REFERENCES public.strategies (id),
            alert_id    BIGINT      NOT NULL REFERENCES public.adjustment_suggestions (id),
            created_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
        )
        """
    )
    op.execute(_guard_sql())
    op.execute(f"CREATE TRIGGER paper_exit_alert_links_guard BEFORE INSERT OR UPDATE OR DELETE ON {LINKS} "
               f"FOR EACH ROW EXECUTE FUNCTION {GUARD}()")
    op.execute(f"REVOKE ALL ON FUNCTION {GUARD}() FROM PUBLIC")
    op.execute(f'REVOKE ALL ON FUNCTION {GUARD}() FROM "{role}"')
    op.execute(f"REVOKE ALL ON TABLE {LINKS} FROM PUBLIC")
    op.execute(f'REVOKE ALL ON TABLE {LINKS} FROM "{role}"')
    op.execute(f'GRANT SELECT ON TABLE {LINKS} TO "{role}"')
    op.execute(f'GRANT INSERT ({", ".join(INSERT_COLUMNS)}) ON TABLE {LINKS} TO "{role}"')
    op.execute(f"SELECT {allowlist}('{role}', 'post')")


def downgrade() -> None:
    op.execute(
        f"""
        DO $$
        BEGIN
            EXECUTE 'LOCK TABLE {LINKS} IN ACCESS EXCLUSIVE MODE';
            IF EXISTS (SELECT 1 FROM {LINKS}) THEN
                RAISE EXCEPTION 'refusing downgrade: {LINKS} holds links that exist nowhere else';
            END IF;
        END
        $$
        """  # noqa: S608 constant table name
    )
    op.execute(f"DROP TABLE {LINKS}")
    op.execute(f"DROP FUNCTION {GUARD}()")

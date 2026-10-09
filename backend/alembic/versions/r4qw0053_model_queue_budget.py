"""Coordinate a finite queue wait with the unchanged execution leases."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.daily_product_catalog import (
    admit_daily_product_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r4qw0053"
down_revision: str | Sequence[str] | None = "r1dp0052"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_daily_product_catalog(connection)
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute("""
DO $quiescent$ BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
    THEN RAISE EXCEPTION 'Close and drain before queue budget migration.'; END IF;
END $quiescent$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    body = connection.scalar(
        text(
            "SELECT pg_get_functiondef("
            "'gmi.model_queue_command(uuid,text,uuid,text)'::regprocedure)"
        )
    )
    if not isinstance(body, str):
        raise ValueError("Queue budget predecessor unavailable.")
    # Exact successor only. Queue size, FIFO, owner isolation and every lock,
    # session, fee and risk guard are inherited byte-for-byte.
    op.execute(
        replace_once(
            body,
            "'waiting',clock_timestamp()+interval '60 seconds'",
            "'waiting',clock_timestamp()+interval '330 seconds'",
        )
    )
    for signature in (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "expand_password_revalidation(uuid,uuid)",
        "adopt_password_absence(uuid)",
    ):
        body = connection.scalar(
            text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
            {"s": "gmi." + signature},
        )
        if not isinstance(body, str):
            raise ValueError("Queue budget password predecessor unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v21-daily-product'",
                "gmi.security_contract_version()<>'gml-security-v22-queue-budget'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v22-queue-budget'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError(
        "Preserve queue and execution history; use reviewed forward recovery."
    )

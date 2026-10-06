"""Durable fair admission and bounded restart fencing; no automatic model retry."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.model_queue_recovery import REAP
from game_market_intel.storage.postgresql.model_queue_schema import COMMAND, DDL, GUARD
from game_market_intel.storage.postgresql.model_risk_catalog import (
    admit_model_risk_catalog,
)
from game_market_intel.storage.postgresql.model_risk_successors import (
    RECORD_WITH_REFRESH,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r4fq0047"
down_revision: str | Sequence[str] | None = "r4ri0046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_model_risk_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute(DDL)
    for table, permissions in (
        ("model_queue", "SELECT,INSERT,UPDATE"),
        ("model_queue_recoveries", "SELECT,INSERT"),
    ):
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        op.execute(f"GRANT {permissions} ON gmi.{table} TO gmi_auth_function_owner")
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
        )
        op.execute(f"GRANT SELECT ON gmi.{table} TO gmi_operator_runtime")
        op.execute(
            f"CREATE POLICY {table}_operator ON gmi.{table} "
            "FOR SELECT TO gmi_operator_runtime USING(true)"
        )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute("""
DO $quiescent$ BEGIN
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
    THEN RAISE EXCEPTION 'Close and drain model admission before queue adoption.';
    END IF;
END $quiescent$;
""")
    for statement in (REAP, COMMAND, GUARD):
        op.execute(statement)
    for signature in (
        "model_queue_command(uuid,text,uuid,text)",
        "reap_model_queue()",
        "guard_model_queue()",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.model_queue_command(uuid,text,uuid,text) "
        "TO gmi_authenticated_runtime"
    )
    op.execute(
        replace_once(
            RECORD_WITH_REFRESH,
            "        IF prior.operation_id IS NOT NULL OR state<>'dispatched'",
            """        IF NOT EXISTS(SELECT 1 FROM gmi.model_queue q
            WHERE q.kind=p_kind AND q.operation_id=p_operation
                AND q.owner_user_id=p_owner AND q.state='running'
                AND q.deadline>clock_timestamp())
           OR prior.operation_id IS NOT NULL OR state<>'dispatched'""",
        )
    )
    for signature in (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "expand_password_revalidation(uuid,uuid)",
        "adopt_password_absence(uuid)",
    ):
        body = connection.execute(
            text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
            {"s": "gmi." + signature},
        ).scalar_one()
        if not isinstance(body, str):
            raise ValueError("Queue predecessor unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v16-model-risk'",
                "gmi.security_contract_version()<>'gml-security-v17-model-queue'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v17-model-queue'::text
$contract$;
""")
    op.execute("GRANT EXECUTE ON FUNCTION gmi.guard_model_queue() TO gmi_schema_owner")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    for table in (
        "research_cost_operations",
        "report_translation_attempts",
        "strategy_attempts",
    ):
        op.execute(
            f"CREATE TRIGGER model_queue_guard BEFORE INSERT OR UPDATE ON gmi.{table} "
            "FOR EACH ROW EXECUTE FUNCTION gmi.guard_model_queue()"
        )
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION gmi.guard_model_queue() FROM gmi_schema_owner"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")


def downgrade() -> None:
    raise RuntimeError(
        "Preserve fair queue, execution fences and unknown-risk evidence."
    )

"""Audited known-usage reconciliation, without changing existing execution grants."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.model_recovery_schema import (
    AVAILABILITY,
    DDL,
    INSPECT,
    RECONCILE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.strategy_catalog import admit_strategy_catalog

revision: str = "r4mr0044"
down_revision: str | Sequence[str] | None = "r4sr0043"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_strategy_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute(DDL)
    op.execute("ALTER TABLE gmi.model_cost_recoveries ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE gmi.model_cost_recoveries FORCE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON gmi.model_cost_recoveries FROM PUBLIC")
    op.execute(
        "GRANT SELECT,INSERT ON gmi.model_cost_recoveries TO gmi_auth_function_owner"
    )
    op.execute(
        "CREATE POLICY model_recovery_functions ON gmi.model_cost_recoveries "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    op.execute("GRANT SELECT ON gmi.model_cost_recoveries TO gmi_operator_runtime")
    op.execute(
        "CREATE POLICY model_recovery_operator ON gmi.model_cost_recoveries "
        "FOR SELECT TO gmi_operator_runtime USING(true)"
    )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in (INSPECT, RECONCILE, AVAILABILITY):
        op.execute(statement)
    for signature, role in (
        ("inspect_model_cost_recovery(text,uuid)", "gmi_operator_runtime"),
        ("reconcile_model_cost(text,uuid,text,text,jsonb)", "gmi_operator_runtime"),
        ("research_cost_availability(uuid)", "gmi_authenticated_runtime"),
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {role}")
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
            raise ValueError("Model recovery predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v13-strategic-research'",
                "gmi.security_contract_version()<>'gml-security-v14-model-recovery'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v14-model-recovery'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve model usage, original states and recovery receipts.")

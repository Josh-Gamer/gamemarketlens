"""Bound unresolved remote exposure independently from normal execution."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.model_execution_catalog import (
    admit_model_execution_catalog,
)
from game_market_intel.storage.postgresql.model_risk_schema import (
    AVAILABILITY,
    CONFIGURE,
    DDL,
    GUARD,
    REFRESH,
)
from game_market_intel.storage.postgresql.model_risk_successors import (
    AVAILABILITY_WITH_ISOLATION,
    RECONCILE_WITH_ISOLATION,
    RECORD_WITH_REFRESH,
    RELEASE_WITH_ISOLATION,
    STRATEGY_WITH_ISOLATION,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r4ri0046"
down_revision: str | Sequence[str] | None = "r4me0045"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_model_execution_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute(DDL)
    for table, permissions in (
        ("model_risk_control", "SELECT,INSERT,UPDATE"),
        ("model_risk_changes", "SELECT,INSERT"),
        ("model_risk_isolations", "SELECT,INSERT,UPDATE"),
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
    for statement in (
        CONFIGURE,
        AVAILABILITY,
        GUARD,
        REFRESH,
        RELEASE_WITH_ISOLATION,
        RECORD_WITH_REFRESH,
        STRATEGY_WITH_ISOLATION,
        RECONCILE_WITH_ISOLATION,
        AVAILABILITY_WITH_ISOLATION,
    ):
        op.execute(statement)
    for signature in (
        "configure_model_risk(text,boolean,integer,integer,bigint)",
        "model_risk_availability(uuid,bigint)",
        "guard_model_risk_reservation()",
        "refresh_model_risk(text,uuid)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.configure_model_risk"
        "(text,boolean,integer,integer,bigint) TO gmi_operator_runtime"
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
            raise ValueError("Model risk predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v15-model-execution'",
                "gmi.security_contract_version()<>'gml-security-v16-model-risk'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v16-model-risk'::text
$contract$;
""")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.guard_model_risk_reservation() "
        "TO gmi_schema_owner"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    # CREATE TRIGGER requires temporary creator EXECUTE permission.
    for table in (
        "research_cost_operations",
        "report_translation_attempts",
        "strategy_attempts",
    ):
        op.execute(
            f"CREATE TRIGGER model_risk_reservation AFTER INSERT ON gmi.{table} "
            "FOR EACH ROW EXECUTE FUNCTION gmi.guard_model_risk_reservation()"
        )
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION gmi.guard_model_risk_reservation() "
        "FROM gmi_schema_owner"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve unknown exposure, held funds and configuration audit.")

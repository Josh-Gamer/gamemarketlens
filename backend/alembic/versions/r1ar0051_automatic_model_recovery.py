"""Finite background verification and full-risk provisions; disabled until adopted."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import automatic_recovery_schema as schema
from game_market_intel.storage.postgresql.automatic_recovery_claims import CLAIM, NEXT
from game_market_intel.storage.postgresql.automatic_recovery_settlement import (
    FINISH,
    RECONCILE,
)
from game_market_intel.storage.postgresql.cost_input_catalog import (
    admit_cost_input_catalog,
)
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.finite_model_risk_schema import (
    AVAILABILITY_FINITE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

revision: str = "r1ar0051"
down_revision: str | Sequence[str] | None = "r1ci0050"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_cost_input_catalog(connection)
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
    THEN RAISE EXCEPTION 'Close and drain before automatic recovery migration.'; END IF;
END $quiescent$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(schema.DDL)
    for table in schema.TABLES:
        permissions = (
            "SELECT,INSERT"
            if table == "model_recovery_changes"
            else "SELECT,INSERT,UPDATE"
        )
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
    guard = replace_once(
        OPERATOR_GUARD,
        "Model cost calibration unavailable.",
        "Model recovery configuration unavailable.",
    )
    guard = replace_once(
        guard,
        "Model cost calibration request unavailable.",
        "Model recovery configuration request unavailable.",
    )
    for statement in (
        schema.ENQUEUE,
        schema.CONFIGURE.replace("__OPERATOR_GUARD__", guard),
        RECONCILE,
        CLAIM,
        FINISH,
        NEXT,
    ):
        op.execute(statement)
    for signature in (
        "configure_model_recovery(uuid,boolean,boolean)",
        "enqueue_model_recovery(text,uuid)",
        "reconcile_bound_model_cost(text,uuid,text,text,jsonb)",
        *schema.PUBLIC_FUNCTIONS,
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    for signature in schema.PUBLIC_FUNCTIONS:
        op.execute(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    op.execute(
        "GRANT EXECUTE ON FUNCTION "
        "gmi.configure_model_recovery(uuid,boolean,boolean) TO gmi_operator_runtime"
    )
    # Earlier independent uncertainty can cease contributing after verified recovery.
    op.execute(
        successor(
            replace_once(
                AVAILABILITY_FINITE, "CREATE OR REPLACE FUNCTION ", "CREATE FUNCTION "
            ),
            (
                (
                    "WHERE trigger_event.owner_user_id=p_owner",
                    "WHERE trigger_event.owner_user_id=p_owner "
                    "AND trigger_event.resolved_at IS NULL",
                ),
                (
                    "WHERE prior_event.owner_user_id=p_owner",
                    "WHERE prior_event.owner_user_id=p_owner "
                    "AND prior_event.resolved_at IS NULL",
                ),
            ),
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
            raise ValueError("Automatic recovery predecessor unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v19-cost-input'",
                "gmi.security_contract_version()<>'gml-security-v20-auto-recovery'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v20-auto-recovery'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError(
        "Preserve recovery checks, provisions and historical liabilities."
    )

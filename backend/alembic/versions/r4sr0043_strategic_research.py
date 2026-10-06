"""Private strategic research; installation grants no source or model execution."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.strategy_commands import COMMAND, CONFIGURE
from game_market_intel.storage.postgresql.strategy_recovery import DDL as RECOVERY_DDL
from game_market_intel.storage.postgresql.strategy_recovery import RECOVER
from game_market_intel.storage.postgresql.strategy_schema import (
    DDL,
    READ,
    RETIRE,
    TABLES,
    TRIGGERS,
)
from game_market_intel.storage.postgresql.visual_read_catalog import (
    admit_visual_read_catalog,
)

revision: str = "r4sr0043"
down_revision: str | Sequence[str] | None = "r6vc0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_visual_read_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute(DDL)
    op.execute(RECOVERY_DDL)
    for table in (*TABLES, "strategy_recoveries"):
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        permissions = {
            "strategy_artifacts": "SELECT,INSERT,DELETE",
            "strategy_inputs": "SELECT,INSERT",
            "strategy_recoveries": "SELECT,INSERT",
        }.get(table, "SELECT,INSERT,UPDATE")
        op.execute(f"GRANT {permissions} ON gmi.{table} TO gmi_auth_function_owner")
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
        )
    # No direct reader or operator access to saved analysis/source bytes.
    for table in ("strategy_control", "strategy_attempts", "strategy_recoveries"):
        op.execute(f"GRANT SELECT ON gmi.{table} TO gmi_operator_runtime")
        op.execute(
            f"CREATE POLICY {table}_operator ON gmi.{table} "
            "FOR SELECT TO gmi_operator_runtime USING(true)"
        )
    op.execute(
        "GRANT SELECT(owner_user_id,plan,enabled) ON gmi.strategy_control "
        "TO gmi_authenticated_runtime"
    )
    op.execute(
        "CREATE POLICY strategy_plan ON gmi.strategy_control "
        "FOR SELECT TO gmi_authenticated_runtime USING(owner_user_id="
        "NULLIF(current_setting('app.current_user_id',true),'')::uuid "
        "AND gmi.password_business_guard(owner_user_id))"
    )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in (CONFIGURE, COMMAND, READ, RETIRE, RECOVER):
        op.execute(statement)
    for signature, role in (
        ("configure_strategy(uuid,jsonb,boolean)", "gmi_operator_runtime"),
        ("recover_strategy(uuid,timestamptz)", "gmi_operator_runtime"),
        (
            "strategy_command(uuid,text,uuid,text,text,uuid,text,jsonb,jsonb,bigint,bytea)",
            "gmi_authenticated_runtime",
        ),
        ("read_strategy(uuid,text,uuid)", "gmi_authenticated_runtime"),
        ("retire_strategy_bytes()", "gmi_schema_owner"),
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
            raise ValueError("Strategic security predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v12-visual-read'",
                "gmi.security_contract_version()<>'gml-security-v13-strategic-research'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v13-strategic-research'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(TRIGGERS)
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve strategic originals, usage and recovery receipts.")

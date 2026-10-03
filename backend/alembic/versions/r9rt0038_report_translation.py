"""Independent saved-report translation admission; installation enables no calls."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.discovery_alias_catalog import (
    admit_alias_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.report_translation_commands import (
    COMMAND,
    CONFIGURE,
)
from game_market_intel.storage.postgresql.report_translation_recovery import RECOVER
from game_market_intel.storage.postgresql.report_translation_schema import (
    DDL,
    READ,
    RETIRE,
    TABLES,
    TRIGGERS,
)

revision: str = "r9rt0038"
down_revision: str | Sequence[str] | None = "r8da0037"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_alias_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(DDL)
    for table in TABLES:
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        permissions = {
            "report_translation_artifacts": "SELECT,INSERT,DELETE",
            "report_translation_recoveries": "SELECT,INSERT",
        }.get(table, "SELECT,INSERT,UPDATE")
        op.execute(f"GRANT {permissions} ON gmi.{table} TO gmi_auth_function_owner")
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
        )
    # Operators may inspect accounting receipts, never translated private prose.
    for table in (*TABLES[:2], "report_translation_recoveries"):
        op.execute(f"GRANT SELECT ON gmi.{table} TO gmi_operator_runtime")
        op.execute(
            f"CREATE POLICY {table}_operator ON gmi.{table} "
            "FOR SELECT TO gmi_operator_runtime USING(true)"
        )
    op.execute(
        "GRANT SELECT(policy) ON gmi.report_translation_control "
        "TO gmi_authenticated_runtime"
    )
    op.execute(
        "CREATE POLICY report_translation_policy ON gmi.report_translation_control "
        "FOR SELECT TO gmi_authenticated_runtime USING(true)"
    )
    for table in ("automatic_reports", "automatic_report_artifacts"):
        op.execute(f"GRANT SELECT ON gmi.{table} TO gmi_auth_function_owner")
        op.execute(
            f"CREATE POLICY {table}_translation_read ON gmi.{table} "
            "FOR SELECT TO gmi_auth_function_owner USING(owner_user_id="
            "NULLIF(current_setting('app.current_user_id',true),'')::uuid)"
        )
    # Row locking requires an UPDATE column privilege, but no function mutates it.
    op.execute(
        "GRANT UPDATE(report_id) ON gmi.automatic_reports TO gmi_auth_function_owner"
    )
    op.execute(
        "CREATE POLICY automatic_reports_translation_lock ON gmi.automatic_reports "
        "FOR UPDATE TO gmi_auth_function_owner USING(owner_user_id="
        "NULLIF(current_setting('app.current_user_id',true),'')::uuid)"
    )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in (CONFIGURE, COMMAND, READ, RETIRE, RECOVER):
        op.execute(statement)
    for signature, role in (
        ("configure_report_translation(jsonb,boolean)", "gmi_operator_runtime"),
        ("recover_report_translation(uuid,text,timestamptz)", "gmi_operator_runtime"),
        (
            "report_translation_command(uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea)",
            "gmi_authenticated_runtime",
        ),
        ("read_report_translation(uuid,text)", "gmi_authenticated_runtime"),
        ("retire_report_translation_bytes()", "gmi_schema_owner"),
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
            raise ValueError("Translation security predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v8-discovery-alias'",
                "gmi.security_contract_version()<>'gml-security-v9-report-translation'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v9-report-translation'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(TRIGGERS)
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve translation receipts, unknown usage and originals.")

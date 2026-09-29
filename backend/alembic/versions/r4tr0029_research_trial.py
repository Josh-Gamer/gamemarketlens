"""A-only durable trial window, dynamic scopes and explicit unlimited spend."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.research_trial_discovery_schema import (
    DISCOVERY_COMMAND,
)
from game_market_intel.storage.postgresql.research_trial_schema import (
    CONFIGURE,
    COST_COMMAND,
    COST_SIGNATURE,
    DDL,
    TRIAL_TABLES,
    WINDOW_COMMAND,
)
from game_market_intel.storage.postgresql.research_trial_sources_schema import (
    JOINT_COMMAND,
    MANIFEST_COMMAND,
)

revision: str = "r4tr0029"
down_revision: str | Sequence[str] | None = "r6sc0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JOINT_SIGNATURE = (
    "gmi.joint_source_command(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)"
)
TRIAL_SIGNATURES = (
    ("gmi.configure_research_trial(text,jsonb)", "gmi_operator_runtime"),
    ("gmi.research_trial_window(uuid,uuid,text)", "gmi_authenticated_runtime"),
    ("gmi.research_trial_manifest(uuid,uuid,text,jsonb)", "gmi_authenticated_runtime"),
    (
        "gmi.research_trial_discovery_command(uuid,uuid,uuid,text,uuid,text,integer,boolean)",
        "gmi_authenticated_runtime",
    ),
    (COST_SIGNATURE, "gmi_authenticated_runtime"),
    (JOINT_SIGNATURE, "gmi_authenticated_runtime"),
)


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(DDL)
    for table in sorted(TRIAL_TABLES):
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        op.execute(
            f"GRANT SELECT,INSERT,UPDATE ON gmi.{table} TO gmi_auth_function_owner"
        )
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
        )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for signature, name in (
        (COST_SIGNATURE, "research_cost_command_before_trial"),
        (JOINT_SIGNATURE, "joint_source_command_before_trial"),
    ):
        op.execute(
            f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC,gmi_authenticated_runtime"
        )
        op.execute(f"ALTER FUNCTION {signature} RENAME TO {name}")
    for statement in (
        COST_COMMAND,
        CONFIGURE,
        WINDOW_COMMAND,
        MANIFEST_COMMAND,
        JOINT_COMMAND,
        DISCOVERY_COMMAND,
    ):
        op.execute(statement)
    for signature, role in TRIAL_SIGNATURES:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {role}")
    # Three operator guards use the independently reviewed successor contract.
    for signature in (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "expand_password_revalidation(uuid,uuid)",
        "adopt_password_absence(uuid)",
    ):
        body = (
            op.get_bind()
            .execute(
                text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
                {"signature": "gmi." + signature},
            )
            .scalar_one()
        )
        old = "gmi.security_contract_version()<>'gml-security-v1'"
        new = "gmi.security_contract_version()<>'gml-security-v2-trial'"
        if not isinstance(body, str) or body.count(old) != 1:
            raise ValueError("Trial security predecessor is ambiguous.")
        op.execute(body.replace(old, new, 1))
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v2-trial'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError(
        "Close the trial and restore restrictions; preserve reports and cost records."
    )

"""Explicit multi-account private access; no automatic member grant."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import private_research_schema as schema
from game_market_intel.storage.postgresql import (
    private_research_sources as partial_sources,
)
from game_market_intel.storage.postgresql import private_research_upgrade as bodies
from game_market_intel.storage.postgresql import private_research_visual as visuals

revision: str = "r4pa0030"
down_revision: str | Sequence[str] | None = "r4tr0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(schema.DDL)
    op.execute(partial_sources.DDL)
    for table in (schema.PRIVATE_TABLE, partial_sources.TABLE):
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
    for statement in (
        schema.MEMBER,
        schema.CONFIGURE,
        visuals.CONFIGURE,
        visuals.CLEANUP,
        bodies.WINDOW_COMMAND,
        bodies.COST_COMMAND,
        bodies.CONFIGURE_TRIAL,
        bodies.DISCOVERY,
        bodies.MANIFEST,
        bodies.JOINT,
    ):
        op.execute(statement)
    for signature in (
        "gmi.private_research_member(uuid,uuid)",
        "gmi.configure_private_research(text,uuid,uuid)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.configure_private_research(text,uuid,uuid) "
        "TO gmi_operator_runtime"
    )
    for signature in (
        "private_report_visual(uuid,text,text,integer)",
        "expire_private_report_visuals()",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        op.execute(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    source_signature = (
        "gmi.joint_source_command_before_trial"
        "(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)"
    )
    source_body = (
        op.get_bind()
        .execute(
            text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
            {"signature": source_signature},
        )
        .scalar_one()
    )
    if not isinstance(source_body, str):
        raise ValueError("Private source predecessor is unavailable.")
    source_body = partial_sources.source_body(source_body)
    op.execute(
        bodies.replace_once(
            source_body,
            "AND (u->>'retention_until')::timestamptz>current_time_utc",
            """AND ((u->>'retention_until')::timestamptz>current_time_utc
                OR (u->'retention_until'='null'::jsonb AND EXISTS (
                    SELECT 1 FROM gmi.research_trial_manifests m
                    WHERE m.manifest_id=p_manifest
                        AND gmi.private_research_member(p_owner,m.trial_id))))""",
        )
    )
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
        if not isinstance(body, str):
            raise ValueError("Private security predecessor is unavailable.")
        op.execute(
            bodies.replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v2-trial'",
                "gmi.security_contract_version()<>'gml-security-v3-private'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v3-private'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Revoke private access; preserve reports and accounting.")

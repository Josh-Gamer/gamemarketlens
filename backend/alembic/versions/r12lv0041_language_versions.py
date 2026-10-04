"""Keep all successful language revisions and explicit attempt accounting."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.report_translation_versions import (
    DDL,
    READ,
    REVISIONS,
    version_command,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    admit_test_account_catalog,
)

revision: str = "r12lv0041"
down_revision: str | Sequence[str] | None = "r11tp0040"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_test_account_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    body = connection.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
        {
            "s": "gmi.report_translation_command("
            "uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea)"
        },
    ).scalar_one()
    if not isinstance(body, str):
        raise ValueError("Translation predecessor is unavailable.")
    command = version_command(body)
    op.execute(DDL)
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in (command, READ, REVISIONS):
        op.execute(statement)
    for signature in (
        "report_translation_version_command(uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea,text,text)",
        "read_report_translation_version(uuid,text,text,uuid)",
        "list_report_translation_revisions(uuid,text,text,uuid)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        op.execute(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    for signature in (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "expand_password_revalidation(uuid,uuid)",
        "adopt_password_absence(uuid)",
    ):
        marker_body = connection.execute(
            text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
            {"s": "gmi." + signature},
        ).scalar_one()
        if not isinstance(marker_body, str):
            raise ValueError("Language-version security predecessor is unavailable.")
        op.execute(
            replace_once(
                marker_body,
                "gmi.security_contract_version()<>'gml-security-v10-joint-recovery'",
                "gmi.security_contract_version()<>'gml-security-v11-language-versions'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v11-language-versions'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve all language revisions, costs and original reports.")

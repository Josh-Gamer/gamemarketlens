"""Avoid an owner-wide write lock for existing saved image configurations."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.report_language_catalog import (
    admit_language_catalog,
)
from game_market_intel.storage.postgresql.visual_read_concurrency import (
    concurrent_visual_body,
)

revision: str = "r6vc0042"
down_revision: str | Sequence[str] | None = "r12lv0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_language_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    body = connection.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
        {"s": "gmi.private_report_visual(uuid,text,text,integer)"},
    ).scalar_one()
    if not isinstance(body, str):
        raise ValueError("Visual-read predecessor is unavailable.")
    successor = concurrent_visual_body(body)
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(successor)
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
            raise ValueError("Visual-read security predecessor is unavailable.")
        op.execute(
            replace_once(
                marker_body,
                "gmi.security_contract_version()<>'gml-security-v11-language-versions'",
                "gmi.security_contract_version()<>'gml-security-v12-visual-read'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v12-visual-read'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve image custody, reports and language revisions.")

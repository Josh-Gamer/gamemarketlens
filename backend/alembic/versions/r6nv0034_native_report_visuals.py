"""Allow native report artwork only through an admitted IGDB binding."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import native_visual_schema as schema
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.wikidata_response_catalog import (
    admit_wikidata_catalog,
)

revision: str = "r6nv0034"
down_revision: str | Sequence[str] | None = "r4wb0033"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_wikidata_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    body = connection.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
        {"s": "gmi.private_report_visual(uuid,text,text,integer)"},
    ).scalar_one()
    if not isinstance(body, str):
        raise ValueError("Native visual predecessor is unavailable.")
    op.execute(schema.visual_body(body))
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
            raise ValueError("Native visual security predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v5-wikidata'",
                "gmi.security_contract_version()<>'gml-security-v6-native-visual'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v6-native-visual'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve artwork grants, saved reports and accounting.")

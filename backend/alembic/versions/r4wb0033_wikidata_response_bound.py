"""Bounded Wikidata profile response; preserve existing rows and permissions."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import wikidata_response_schema as schema
from game_market_intel.storage.postgresql.native_identity_catalog import (
    admit_native_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r4wb0033"
down_revision: str | Sequence[str] | None = "r4ni0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_native_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(schema.PERMIT_CONSTRAINT)
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    signature = (
        "gmi.joint_source_command_before_trial"
        "(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)"
    )
    body = connection.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:s))"), {"s": signature}
    ).scalar_one()
    if not isinstance(body, str):
        raise ValueError("Wikidata response predecessor is unavailable.")
    op.execute(schema.source_body(body))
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
            raise ValueError("Wikidata security predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v4-native'",
                "gmi.security_contract_version()<>'gml-security-v5-wikidata'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v5-wikidata'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve source permits, saved reports and accounting.")

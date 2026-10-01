"""Provider-native private research; preserve accounts, reports and allowances."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import native_identity_schema as schema
from game_market_intel.storage.postgresql.private_research_catalog import (
    admit_private_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r4ni0032"
down_revision: str | Sequence[str] | None = "r5ic0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_private_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(schema.CONFIGURE)
    op.execute(schema.MANIFEST)
    op.execute(schema.DISCOVERY)
    signature = (
        "gmi.joint_source_command_before_trial"
        "(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)"
    )
    body = connection.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:s))"), {"s": signature}
    ).scalar_one()
    if not isinstance(body, str):
        raise ValueError("Native source predecessor is unavailable.")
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
            raise ValueError("Native security predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v3-private'",
                "gmi.security_contract_version()<>'gml-security-v4-native'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v4-native'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve native selections, saved reports and accounting.")

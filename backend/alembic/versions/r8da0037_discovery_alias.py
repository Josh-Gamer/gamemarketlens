"""Permit one source-derived alias search inside existing discovery bounds."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.discovery_alias_schema import (
    DISCOVERY_ALIAS,
    INSPECT_ALIAS,
)
from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
    admit_recovery_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r8da0037"
down_revision: str | Sequence[str] | None = "r7dr0036"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_recovery_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(DISCOVERY_ALIAS)
    op.execute(INSPECT_ALIAS)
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
            raise ValueError("Discovery alias security predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v7-discovery-recovery'",
                "gmi.security_contract_version()<>'gml-security-v8-discovery-alias'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v8-discovery-alias'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve alias search usage and historical recovery receipts.")

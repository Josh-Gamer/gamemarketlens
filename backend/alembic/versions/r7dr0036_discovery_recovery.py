"""Preserve failed discovery receipts and add explicit operator recovery."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import discovery_recovery_schema as schema
from game_market_intel.storage.postgresql.native_visual_catalog import (
    admit_native_visual_catalog,
)
from game_market_intel.storage.postgresql.preparation_visual_catalog import (
    admit_preparation_visual_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r7dr0036"
down_revision: str | Sequence[str] | None = "r6pv0035"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_native_visual_catalog(connection)
    admit_preparation_visual_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(schema.DDL)
    table = "gmi.discovery_recovery_receipts"
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {table} FROM PUBLIC")
    op.execute(f"GRANT SELECT,INSERT ON {table} TO gmi_auth_function_owner")
    op.execute(
        f"CREATE POLICY discovery_recovery_functions ON {table} "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(schema.INSPECT)
    op.execute(schema.PENDING)
    op.execute(schema.RECOVER)
    for signature in (
        schema.INSPECT_SIGNATURE,
        schema.PENDING_SIGNATURE,
        schema.RECOVER_SIGNATURE,
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_schema_owner")
    op.execute(schema.DISCOVERY_WITH_RECOVERY)
    op.execute(schema.CONFIGURE_WITH_RECOVERY)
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
            raise ValueError("Discovery recovery security predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v6-native-visual'",
                "gmi.security_contract_version()<>'gml-security-v7-discovery-recovery'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v7-discovery-recovery'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError(
        "Preserve failed discovery, recovery receipts and occupied usage."
    )

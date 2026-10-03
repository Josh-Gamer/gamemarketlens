"""Apply acknowledged discovery recovery consistently to report acquisition."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.joint_recovery_schema import (
    JOINT_SIGNATURE,
    joint_with_recovery,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.report_translation_catalog import (
    admit_translation_catalog,
)

revision: str = "r10jr0039"
down_revision: str | Sequence[str] | None = "r9rt0038"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_translation_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    body = connection.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
        {"s": JOINT_SIGNATURE},
    ).scalar_one()
    if not isinstance(body, str):
        raise ValueError("Joint recovery predecessor is unavailable.")
    successor = joint_with_recovery(body)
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
            raise ValueError("Joint recovery security predecessor is unavailable.")
        op.execute(
            replace_once(
                marker_body,
                "gmi.security_contract_version()<>'gml-security-v9-report-translation'",
                "gmi.security_contract_version()<>'gml-security-v10-joint-recovery'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v10-joint-recovery'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve acknowledged recovery, source usage and originals.")

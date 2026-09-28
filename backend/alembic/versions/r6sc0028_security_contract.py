"""Separate security contract identity from the physical Alembic revision."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = "r6sc0028"
down_revision: str | Sequence[str] | None = "r5na0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GUARDS = (
    (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "gmi.research_cost_revision() NOT IN ('r5ir0022','r5pt0024')",
    ),
    (
        "expand_password_revalidation(uuid,uuid)",
        "gmi.research_cost_revision()<>'r5pt0024'",
    ),
    ("adopt_password_absence(uuid)", "gmi.research_cost_revision()<>'r5na0027'"),
)


def _guards(*, reverse: bool = False) -> None:
    for signature, predecessor in GUARDS:
        body = (
            op.get_bind()
            .execute(
                text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
                {"signature": "gmi." + signature},
            )
            .scalar_one()
        )
        old = predecessor
        new = "gmi.security_contract_version()<>'gml-security-v1'"
        if reverse:
            old, new = new, old
        if not isinstance(body, str) or body.count(old) != 1:
            raise ValueError("Security contract predecessor is ambiguous.")
        op.execute(body.replace(old, new, 1))


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute("""
CREATE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v1'::text
$contract$;
""")
    op.execute("REVOKE ALL ON FUNCTION gmi.security_contract_version() FROM PUBLIC")
    _guards()
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    _guards(reverse=True)
    op.execute("DROP FUNCTION gmi.security_contract_version()")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")

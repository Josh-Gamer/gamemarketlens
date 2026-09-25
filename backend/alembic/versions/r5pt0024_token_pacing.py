"""Pace cold-worker token acquisition within the existing ten-second check."""

from collections.abc import Sequence

from alembic import op

revision: str = "r5pt0024"
down_revision: str | Sequence[str] | None = "r5pc0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # No table, role, scope, counter reset or automatic coverage change.
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner")
    op.execute("SET LOCAL ROLE gmi_password_function_owner")
    op.execute("""
DO $token_pacing$
DECLARE body text; old text:='next_token_at=stamp+interval ''10 seconds''';
BEGIN
    SELECT pg_get_functiondef('gmi.permit_password_revalidation(uuid,text)'
        ::regprocedure) INTO body;
    IF (length(body)-length(replace(body,old,'')))<>length(old)
    THEN RAISE EXCEPTION 'Token pacing predecessor is ambiguous.'; END IF;
    body:=replace(body,old,
        'next_token_at=stamp+interval ''1 second'' /* token_interval_r5pt0024 */');
    EXECUTE body;
END $token_pacing$;
""")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    # Keep operator re-adoption/replay available after the additive revision.
    for signature in (
        "gmi.expand_password_revalidation(uuid,uuid)",
        "gmi.adopt_password_revalidation(uuid,text,text,text,text,text,"
        "text,text,text,uuid[],integer,integer)",
    ):
        op.execute(f"""
DO $revision_guard$
DECLARE body text; signature text:='{signature}';
BEGIN
    SELECT pg_get_functiondef(signature::regprocedure) INTO body;
    IF (length(body)-length(replace(body,quote_literal('r5pc0023'),'')))
        <>length(quote_literal('r5pc0023'))
    THEN RAISE EXCEPTION 'Token pacing adoption predecessor is ambiguous.'; END IF;
    body:=replace(body,quote_literal('r5pc0023'),quote_literal('r5pt0024'));
    EXECUTE body;
END $revision_guard$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner")


def downgrade() -> None:
    # Exact inverse; preserve every policy, observation and consumed permit.
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner")
    op.execute("SET LOCAL ROLE gmi_password_function_owner")
    op.execute("""
DO $token_pacing_rollback$
DECLARE body text;
    old text:='next_token_at=stamp+interval ''1 second'' '
        '/* token_interval_r5pt0024 */';
BEGIN
    SELECT pg_get_functiondef('gmi.permit_password_revalidation(uuid,text)'
        ::regprocedure) INTO body;
    IF (length(body)-length(replace(body,old,'')))<>length(old)
    THEN RAISE EXCEPTION 'Token pacing rollback is ambiguous.'; END IF;
    EXECUTE replace(body,old,'next_token_at=stamp+interval ''10 seconds''');
END $token_pacing_rollback$;
""")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for signature in (
        "gmi.expand_password_revalidation(uuid,uuid)",
        "gmi.adopt_password_revalidation(uuid,text,text,text,text,text,"
        "text,text,text,uuid[],integer,integer)",
    ):
        op.execute(f"""
DO $revision_rollback$
DECLARE body text; signature text:='{signature}';
BEGIN
    SELECT pg_get_functiondef(signature::regprocedure) INTO body;
    IF (length(body)-length(replace(body,quote_literal('r5pt0024'),'')))
        <>length(quote_literal('r5pt0024'))
    THEN RAISE EXCEPTION 'Token pacing adoption rollback is ambiguous.'; END IF;
    EXECUTE replace(body,quote_literal('r5pt0024'),quote_literal('r5pc0023'));
END $revision_rollback$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner")

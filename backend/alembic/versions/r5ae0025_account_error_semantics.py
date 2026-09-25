"""Preserve definite owner denial across independent password verification."""

from collections.abc import Sequence

from alembic import op

revision: str = "r5ae0025"
down_revision: str | Sequence[str] | None = "r5pt0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Only three existing bodies change. No new function, table or runtime grant.
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner")
    op.execute("SET LOCAL ROLE gmi_password_function_owner")
    op.execute("""
DO $account_errors$
DECLARE body text; signature text; old text; owner_expression text;
BEGIN
    FOREACH signature IN ARRAY ARRAY[
        'gmi.claim_password_revalidation(uuid,uuid,text,uuid,bytea)',
        'gmi.complete_password_revalidation(uuid,text,numeric,bigint,timestamptz,bytea)',
        'gmi.confirm_password_revalidation(uuid)'
    ] LOOP
        SELECT pg_get_functiondef(signature::regprocedure) INTO body;
        owner_expression := CASE WHEN signature LIKE 'gmi.claim_%'
            THEN 'p_owner' ELSE 'r.owner_user_id' END;
        old := 'PERFORM user_id FROM gmi.users WHERE user_id='
            || owner_expression || ' AND status=''active'''
            || E'\n        AND deleted_at IS NULL FOR UPDATE;'
            || E'\n    IF NOT FOUND THEN RETURN '
            || CASE WHEN signature LIKE 'gmi.claim_%'
                THEN 'jsonb_build_object(''outcome'',''unavailable'')'
                ELSE 'false' END || '; END IF;';
        IF (length(body)-length(replace(body,old,'')))<>length(old)
        THEN RAISE EXCEPTION 'Account error predecessor is ambiguous.'; END IF;
        body := replace(body,old,
            'PERFORM user_id FROM gmi.users WHERE user_id='
            || owner_expression || ' AND status=''active'''
            || E'\n        AND deleted_at IS NULL FOR UPDATE;'
            || E'\n    IF NOT FOUND THEN'
            || E'\n        RAISE EXCEPTION ''Session authentication required.'''
            || E'\n            USING ERRCODE=''GM401'';'
            || E'\n    END IF; /* account_denial_r5ae0025 */');
        EXECUTE body;
    END LOOP;
END $account_errors$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner")


def downgrade() -> None:
    raise RuntimeError("Account error semantics requires a reviewed forward repair.")

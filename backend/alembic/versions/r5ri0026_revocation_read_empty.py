"""Return an empty read after authorization when no revocation intent is pending."""

from collections.abc import Sequence

from alembic import op

revision: str = "r5ri0026"
down_revision: str | Sequence[str] | None = "r5ae0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


READ_EMPTY_INSERT = """
        IF p_action='read' THEN
            IF p_intent IS NOT NULL OR p_purpose IS NOT NULL OR p_target IS NOT NULL
                OR p_attempt IS NOT NULL
            THEN RETURN jsonb_build_object('outcome','forbidden'); END IF;
            IF item.owner_user_id IS NULL
            THEN RETURN jsonb_build_object('outcome','empty'); END IF;
            IF item.session_id<>p_session OR item.credential_digest<>p_digest
                OR item.issuer<>identity.issuer OR item.subject<>identity.subject
            THEN RETURN jsonb_build_object('outcome','forbidden'); END IF;
            IF item.state<>'pending' OR item.expires_at<=stamp
            THEN RETURN jsonb_build_object('outcome','empty'); END IF;
        END IF; /* revocation_read_empty_r5ri0026 */
"""


def upgrade() -> None:
    # Preserve policy/session/identity guards, lock order, grants and all mutations.
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(
        """
DO $revocation_read$
DECLARE body text; old text;
BEGIN
    SELECT pg_get_functiondef(
        'gmi.session_revocation_intent(text,uuid,uuid,bytea,uuid,text,uuid,uuid,bigint)'
        ::regprocedure) INTO body;
    old := E'    ELSE\n'
        || '        IF item.owner_user_id IS NULL OR item.state<>''pending''';
    IF (length(body)-length(replace(body,old,'')))<>length(old)
    THEN RAISE EXCEPTION 'Revocation read predecessor is ambiguous.'; END IF;
    body := replace(body,old,'    ELSE'
        || $read_empty$"""
        + READ_EMPTY_INSERT
        + """$read_empty$
        || '        IF item.owner_user_id IS NULL OR item.state<>''pending''');
    EXECUTE body;
END $revocation_read$;
"""
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Revocation read semantics requires a reviewed forward repair.")

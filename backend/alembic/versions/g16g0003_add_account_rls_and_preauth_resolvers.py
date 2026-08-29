"""add account rls and preauth resolvers

Revision ID: g16g0003
Revises: g16c0002
"""

from collections.abc import Sequence

from alembic import op

revision: str = "g16g0003"
down_revision: str | Sequence[str] | None = "g16c0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWNER_CONTEXT = """NULLIF(
    pg_catalog.current_setting('app.current_user_id', true),
    ''
)::uuid"""


def _execute(statement: str) -> None:
    op.execute(statement)


def upgrade() -> None:
    """Align ownership and install the exact account-security boundary."""

    _execute(
        """
DO $g16g_preconditions$
DECLARE
    capability_role text;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16g migration requires the session role';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_class AS relation
        JOIN pg_catalog.pg_namespace AS namespace
          ON namespace.oid = relation.relnamespace
        WHERE namespace.nspname = 'public'
          AND relation.relname = 'gmi_alembic_version'
          AND relation.relkind IN ('r', 'p')
          AND pg_catalog.pg_get_userbyid(relation.relowner) = session_user
    ) THEN
        RAISE EXCEPTION 'g16g version-table precondition failed';
    END IF;

    FOREACH capability_role IN ARRAY ARRAY[
        'gmi_schema_owner',
        'gmi_authenticated_runtime',
        'gmi_preauth_runtime',
        'gmi_preauth_function_owner',
        'gmi_operator_runtime',
        'gmi_operator_function_owner'
    ]
    LOOP
        IF NOT EXISTS (
            SELECT 1
            FROM pg_catalog.pg_roles
            WHERE rolname = capability_role
              AND NOT rolcanlogin
              AND NOT rolsuper
              AND NOT rolcreatedb
              AND NOT rolcreaterole
              AND NOT rolreplication
              AND NOT rolbypassrls
        ) THEN
            RAISE EXCEPTION 'g16g capability-role precondition failed';
        END IF;
    END LOOP;

    IF NOT pg_catalog.pg_has_role(
        session_user,
        'gmi_schema_owner',
        'SET'
    ) OR NOT pg_catalog.pg_has_role(
        'gmi_schema_owner',
        'gmi_preauth_function_owner',
        'SET'
    ) OR NOT pg_catalog.pg_has_role(
        'gmi_schema_owner',
        'gmi_operator_function_owner',
        'SET'
    ) THEN
        RAISE EXCEPTION 'g16g role-transition precondition failed';
    END IF;
END
$g16g_preconditions$;
"""
    )
    _execute(
        """
DO $g16g_ownership_alignment$
DECLARE
    schema_owner text;
    table_owners text[];
BEGIN
    SELECT pg_catalog.pg_get_userbyid(namespace.nspowner)
      INTO schema_owner
      FROM pg_catalog.pg_namespace AS namespace
     WHERE namespace.nspname = 'gmi';

    SELECT pg_catalog.array_agg(
               pg_catalog.pg_get_userbyid(relation.relowner)
               ORDER BY relation.relname
           )
      INTO table_owners
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relkind IN ('r', 'p')
       AND relation.relname IN (
           'users',
           'external_identities',
           'invitations',
           'application_sessions'
       );

    IF schema_owner IS NULL
       OR table_owners IS NULL
       OR pg_catalog.cardinality(table_owners) <> 4 THEN
        RAISE EXCEPTION 'g16g ownership inventory failed';
    END IF;

    IF schema_owner = session_user
       AND table_owners = ARRAY[
           session_user,
           session_user,
           session_user,
           session_user
       ]::text[] THEN
        EXECUTE 'ALTER SCHEMA gmi OWNER TO gmi_schema_owner';
        EXECUTE 'SET LOCAL ROLE gmi_schema_owner';
        EXECUTE 'GRANT USAGE ON SCHEMA gmi TO SESSION_USER';
        EXECUTE 'SET LOCAL ROLE NONE';
        EXECUTE 'ALTER TABLE gmi.users OWNER TO gmi_schema_owner';
        EXECUTE 'ALTER TABLE gmi.external_identities OWNER TO gmi_schema_owner';
        EXECUTE 'ALTER TABLE gmi.invitations OWNER TO gmi_schema_owner';
        EXECUTE 'ALTER TABLE gmi.application_sessions OWNER TO gmi_schema_owner';
    ELSIF schema_owner = 'gmi_schema_owner'
       AND table_owners = ARRAY[
           'gmi_schema_owner',
           'gmi_schema_owner',
           'gmi_schema_owner',
           'gmi_schema_owner'
       ]::text[] THEN
        NULL;
    ELSE
        RAISE EXCEPTION 'g16g unexpected ownership state';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_namespace AS namespace
        WHERE namespace.nspname = 'gmi'
          AND pg_catalog.pg_get_userbyid(namespace.nspowner) = 'gmi_schema_owner'
    ) OR EXISTS (
        SELECT 1
        FROM pg_catalog.pg_class AS relation
        JOIN pg_catalog.pg_namespace AS namespace
          ON namespace.oid = relation.relnamespace
        WHERE namespace.nspname = 'gmi'
          AND relation.relkind IN ('r', 'p')
          AND relation.relname IN (
              'users',
              'external_identities',
              'invitations',
              'application_sessions'
          )
          AND pg_catalog.pg_get_userbyid(relation.relowner)
              <> 'gmi_schema_owner'
    ) THEN
        RAISE EXCEPTION 'g16g ownership alignment failed';
    END IF;
END
$g16g_ownership_alignment$;
"""
    )
    _execute(
        """
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE public.gmi_alembic_version
TO gmi_schema_owner;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute("REVOKE USAGE ON SCHEMA gmi FROM SESSION_USER")

    _execute(
        """
REVOKE ALL PRIVILEGES ON SCHEMA gmi FROM PUBLIC;
REVOKE ALL PRIVILEGES ON SCHEMA gmi FROM
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
GRANT USAGE ON SCHEMA gmi TO
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_operator_runtime;
GRANT USAGE, CREATE ON SCHEMA gmi TO
    gmi_preauth_function_owner,
    gmi_operator_function_owner;
"""
    )

    _execute(
        """
REVOKE ALL PRIVILEGES ON TABLE gmi.users FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES (
    user_id, role, status, created_at, updated_at, deleted_at
) ON TABLE gmi.users FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
GRANT SELECT ON TABLE gmi.users TO gmi_authenticated_runtime;
GRANT SELECT (user_id, role, status, updated_at, deleted_at)
ON TABLE gmi.users TO gmi_preauth_function_owner;

REVOKE ALL PRIVILEGES ON TABLE gmi.external_identities FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES (
    external_identity_id, user_id, issuer, subject, normalized_email,
    email_verified, created_at, last_seen_at
) ON TABLE gmi.external_identities FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
GRANT SELECT ON TABLE gmi.external_identities TO gmi_authenticated_runtime;
GRANT UPDATE (normalized_email, email_verified, last_seen_at)
ON TABLE gmi.external_identities TO gmi_authenticated_runtime;
GRANT SELECT (external_identity_id, user_id, issuer, subject)
ON TABLE gmi.external_identities TO gmi_preauth_function_owner;

REVOKE ALL PRIVILEGES ON TABLE gmi.invitations FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES (
    invitation_id, invited_email, token_hash, created_at, expires_at,
    consumed_at, consumed_by_user_id, revoked_at
) ON TABLE gmi.invitations FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
GRANT SELECT (
    invitation_id, invited_email, token_hash, created_at, expires_at,
    consumed_at, consumed_by_user_id, revoked_at
) ON TABLE gmi.invitations TO gmi_preauth_function_owner;

REVOKE ALL PRIVILEGES ON TABLE gmi.application_sessions FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES (
    session_id, user_id, session_token_hash, created_at, last_seen_at,
    idle_expires_at, absolute_expires_at, revoked_at, revocation_reason,
    rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
GRANT SELECT ON TABLE gmi.application_sessions TO gmi_authenticated_runtime;
GRANT UPDATE (
    session_token_hash, last_seen_at, idle_expires_at, revoked_at,
    revocation_reason, rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions TO gmi_authenticated_runtime;
GRANT SELECT (
    session_id, user_id, session_token_hash, created_at, last_seen_at,
    idle_expires_at, absolute_expires_at, revoked_at
) ON TABLE gmi.application_sessions TO gmi_preauth_function_owner;
"""
    )

    _execute(
        f"""
CREATE POLICY rls_users_authenticated_select_own
ON gmi.users AS PERMISSIVE
FOR SELECT TO gmi_authenticated_runtime
USING (user_id = {_OWNER_CONTEXT});
CREATE POLICY rls_users_preauth_function_select
ON gmi.users AS PERMISSIVE
FOR SELECT TO gmi_preauth_function_owner
USING (true);

CREATE POLICY rls_external_identities_authenticated_select_own
ON gmi.external_identities AS PERMISSIVE
FOR SELECT TO gmi_authenticated_runtime
USING (user_id = {_OWNER_CONTEXT});
CREATE POLICY rls_external_identities_authenticated_update_own
ON gmi.external_identities AS PERMISSIVE
FOR UPDATE TO gmi_authenticated_runtime
USING (user_id = {_OWNER_CONTEXT})
WITH CHECK (user_id = {_OWNER_CONTEXT});
CREATE POLICY rls_external_identities_preauth_function_select
ON gmi.external_identities AS PERMISSIVE
FOR SELECT TO gmi_preauth_function_owner
USING (true);

CREATE POLICY rls_invitations_preauth_function_select
ON gmi.invitations AS PERMISSIVE
FOR SELECT TO gmi_preauth_function_owner
USING (true);

CREATE POLICY rls_application_sessions_authenticated_select_own
ON gmi.application_sessions AS PERMISSIVE
FOR SELECT TO gmi_authenticated_runtime
USING (user_id = {_OWNER_CONTEXT});
CREATE POLICY rls_application_sessions_authenticated_update_own
ON gmi.application_sessions AS PERMISSIVE
FOR UPDATE TO gmi_authenticated_runtime
USING (user_id = {_OWNER_CONTEXT})
WITH CHECK (user_id = {_OWNER_CONTEXT});
CREATE POLICY rls_application_sessions_preauth_function_select
ON gmi.application_sessions AS PERMISSIVE
FOR SELECT TO gmi_preauth_function_owner
USING (true);

ALTER TABLE gmi.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.users FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.external_identities ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.external_identities FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.invitations ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.invitations FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.application_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.application_sessions FORCE ROW LEVEL SECURITY;
"""
    )

    _execute("SET LOCAL ROLE gmi_preauth_function_owner")
    _execute(
        """
CREATE FUNCTION gmi.preauth_resolve_external_identity(
    p_issuer text,
    p_subject text
)
RETURNS TABLE (
    external_identity_id uuid,
    user_id uuid,
    user_role text,
    user_status text,
    user_updated_at timestamptz,
    user_deleted_at timestamptz
)
LANGUAGE SQL
STABLE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16g_external_identity$
    SELECT
        identity.external_identity_id,
        identity.user_id,
        owning_user.role,
        owning_user.status,
        owning_user.updated_at,
        owning_user.deleted_at
    FROM gmi.external_identities AS identity
    JOIN gmi.users AS owning_user
      ON owning_user.user_id = identity.user_id
    WHERE identity.issuer = p_issuer
      AND identity.subject = p_subject
$g16g_external_identity$;
REVOKE ALL PRIVILEGES ON FUNCTION
    gmi.preauth_resolve_external_identity(text, text)
FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    gmi.preauth_resolve_external_identity(text, text)
TO gmi_preauth_runtime;

CREATE FUNCTION gmi.preauth_resolve_invitation(
    p_token_hash bytea
)
RETURNS TABLE (
    invitation_id uuid,
    invited_email text,
    created_at timestamptz,
    expires_at timestamptz,
    consumed_at timestamptz,
    consumed_by_user_id uuid,
    revoked_at timestamptz
)
LANGUAGE SQL
STABLE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16g_invitation$
    SELECT
        invitation.invitation_id,
        invitation.invited_email,
        invitation.created_at,
        invitation.expires_at,
        invitation.consumed_at,
        invitation.consumed_by_user_id,
        invitation.revoked_at
    FROM gmi.invitations AS invitation
    WHERE invitation.token_hash = p_token_hash
$g16g_invitation$;
REVOKE ALL PRIVILEGES ON FUNCTION
    gmi.preauth_resolve_invitation(bytea)
FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    gmi.preauth_resolve_invitation(bytea)
TO gmi_preauth_runtime;

CREATE FUNCTION gmi.preauth_resolve_application_session(
    p_session_token_hash bytea
)
RETURNS TABLE (
    session_id uuid,
    user_id uuid,
    created_at timestamptz,
    last_seen_at timestamptz,
    idle_expires_at timestamptz,
    absolute_expires_at timestamptz,
    revoked_at timestamptz,
    user_role text,
    user_status text,
    user_updated_at timestamptz,
    user_deleted_at timestamptz
)
LANGUAGE SQL
STABLE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16g_application_session$
    SELECT
        application_session.session_id,
        application_session.user_id,
        application_session.created_at,
        application_session.last_seen_at,
        application_session.idle_expires_at,
        application_session.absolute_expires_at,
        application_session.revoked_at,
        owning_user.role,
        owning_user.status,
        owning_user.updated_at,
        owning_user.deleted_at
    FROM gmi.application_sessions AS application_session
    JOIN gmi.users AS owning_user
      ON owning_user.user_id = application_session.user_id
    WHERE application_session.session_token_hash = p_session_token_hash
$g16g_application_session$;
REVOKE ALL PRIVILEGES ON FUNCTION
    gmi.preauth_resolve_application_session(bytea)
FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    gmi.preauth_resolve_application_session(bytea)
TO gmi_preauth_runtime;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Remove the security surface while preserving aligned ownership."""

    _execute("SET LOCAL ROLE gmi_preauth_function_owner")
    _execute(
        """
REVOKE EXECUTE ON FUNCTION
    gmi.preauth_resolve_external_identity(text, text)
FROM gmi_preauth_runtime;
REVOKE EXECUTE ON FUNCTION
    gmi.preauth_resolve_invitation(bytea)
FROM gmi_preauth_runtime;
REVOKE EXECUTE ON FUNCTION
    gmi.preauth_resolve_application_session(bytea)
FROM gmi_preauth_runtime;
DROP FUNCTION gmi.preauth_resolve_external_identity(text, text);
DROP FUNCTION gmi.preauth_resolve_invitation(bytea);
DROP FUNCTION gmi.preauth_resolve_application_session(bytea);
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
REVOKE ALL PRIVILEGES ON TABLE gmi.users FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES (
    user_id, role, status, created_at, updated_at, deleted_at
) ON TABLE gmi.users FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES ON TABLE gmi.external_identities FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES (
    external_identity_id, user_id, issuer, subject, normalized_email,
    email_verified, created_at, last_seen_at
) ON TABLE gmi.external_identities FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES ON TABLE gmi.invitations FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES (
    invitation_id, invited_email, token_hash, created_at, expires_at,
    consumed_at, consumed_by_user_id, revoked_at
) ON TABLE gmi.invitations FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES ON TABLE gmi.application_sessions FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES (
    session_id, user_id, session_token_hash, created_at, last_seen_at,
    idle_expires_at, absolute_expires_at, revoked_at, revocation_reason,
    rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
"""
    )
    _execute(
        """
DROP POLICY rls_users_authenticated_select_own ON gmi.users;
DROP POLICY rls_users_preauth_function_select ON gmi.users;
DROP POLICY rls_external_identities_authenticated_select_own
    ON gmi.external_identities;
DROP POLICY rls_external_identities_authenticated_update_own
    ON gmi.external_identities;
DROP POLICY rls_external_identities_preauth_function_select
    ON gmi.external_identities;
DROP POLICY rls_invitations_preauth_function_select ON gmi.invitations;
DROP POLICY rls_application_sessions_authenticated_select_own
    ON gmi.application_sessions;
DROP POLICY rls_application_sessions_authenticated_update_own
    ON gmi.application_sessions;
DROP POLICY rls_application_sessions_preauth_function_select
    ON gmi.application_sessions;

ALTER TABLE gmi.users NO FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.external_identities NO FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.invitations NO FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.application_sessions NO FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.users DISABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.external_identities DISABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.invitations DISABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.application_sessions DISABLE ROW LEVEL SECURITY;

REVOKE ALL PRIVILEGES ON SCHEMA gmi FROM PUBLIC;
REVOKE ALL PRIVILEGES ON SCHEMA gmi FROM
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
"""
    )

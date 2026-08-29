"""remove dormant invitation surface

Revision ID: g16i0004
Revises: g16g0003
"""

from collections.abc import Sequence

from alembic import op

revision: str = "g16i0004"
down_revision: str | Sequence[str] | None = "g16g0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CAPABILITY_ROLES = """
        'gmi_schema_owner',
        'gmi_authenticated_runtime',
        'gmi_preauth_runtime',
        'gmi_preauth_function_owner',
        'gmi_operator_runtime',
        'gmi_operator_function_owner'
"""

_INVITATION_COLUMNS = """
    invitation_id, invited_email, token_hash, created_at, expires_at,
    consumed_at, consumed_by_user_id, revoked_at
"""

_INVITATION_FUNCTION_RESULT_SQL = """pg_catalog.concat(
           'TABLE(invitation_id uuid, invited_email text, ',
           'created_at timestamp with time zone, expires_at timestamp with time zone, ',
           'consumed_at timestamp with time zone, consumed_by_user_id uuid, ',
           'revoked_at timestamp with time zone)'
       )"""


def _execute(statement: str) -> None:
    op.execute(statement)


def upgrade() -> None:
    """Remove the exact empty dormant invitation surface."""

    _execute(
        f"""
DO $g16i_upgrade_preconditions$
DECLARE
    version_relation_count integer;
    version_owner text;
    version_row_count integer;
    version_value text;
    schema_owner text;
    table_names text[];
    table_owners text[];
    capability_role_count integer;
    compliant_capability_role_count integer;
    invitation_relation_count integer;
    invitation_owner text;
    invitation_rls_enabled boolean;
    invitation_rls_forced boolean;
    invitation_policy_count integer;
    invitation_policy_permissive boolean;
    invitation_policy_command "char";
    invitation_policy_roles oid[];
    invitation_policy_expression text;
    invitation_policy_check text;
    invitation_function_count integer;
    invitation_function_oid oid;
    invitation_function_arguments text;
    invitation_function_owner text;
    invitation_function_language text;
    invitation_function_volatility "char";
    invitation_function_strict boolean;
    invitation_function_security_definer boolean;
    invitation_function_leakproof boolean;
    invitation_function_config text[];
    invitation_function_result text;
    invitation_public_execute_count integer;
    invitation_runtime_execute_count integer;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16i upgrade requires the session role';
    END IF;

    SELECT count(*), min(pg_catalog.pg_get_userbyid(relation.relowner))
      INTO version_relation_count, version_owner
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'public'
       AND relation.relname = 'gmi_alembic_version'
       AND relation.relkind IN ('r', 'p');

    IF version_relation_count <> 1 OR version_owner <> session_user THEN
        RAISE EXCEPTION 'g16i upgrade version-table precondition failed';
    END IF;

    SELECT count(*), min(version_num)
      INTO version_row_count, version_value
      FROM public.gmi_alembic_version;

    IF version_row_count <> 1 OR version_value <> 'g16g0003' THEN
        RAISE EXCEPTION 'g16i upgrade revision precondition failed';
    END IF;

    SELECT pg_catalog.pg_get_userbyid(namespace.nspowner)
      INTO schema_owner
      FROM pg_catalog.pg_namespace AS namespace
     WHERE namespace.nspname = 'gmi';

    SELECT pg_catalog.array_agg(relation.relname ORDER BY relation.relname),
           pg_catalog.array_agg(
               pg_catalog.pg_get_userbyid(relation.relowner)
               ORDER BY relation.relname
           )
      INTO table_names, table_owners
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relkind IN ('r', 'p');

    IF schema_owner <> 'gmi_schema_owner'
       OR table_names IS DISTINCT FROM ARRAY[
           'application_sessions',
           'external_identities',
           'invitations',
           'users'
       ]::text[]
       OR table_owners IS DISTINCT FROM ARRAY[
           'gmi_schema_owner',
           'gmi_schema_owner',
           'gmi_schema_owner',
           'gmi_schema_owner'
       ]::text[] THEN
        RAISE EXCEPTION 'g16i upgrade ownership inventory failed';
    END IF;

    SELECT count(*),
           count(*) FILTER (
               WHERE NOT rolcanlogin
                 AND NOT rolsuper
                 AND NOT rolcreatedb
                 AND NOT rolcreaterole
                 AND NOT rolreplication
                 AND NOT rolbypassrls
           )
      INTO capability_role_count, compliant_capability_role_count
      FROM pg_catalog.pg_roles
     WHERE rolname IN ({_CAPABILITY_ROLES});

    IF capability_role_count <> 6 OR compliant_capability_role_count <> 6 THEN
        RAISE EXCEPTION 'g16i upgrade capability-role precondition failed';
    END IF;

    IF NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner',
           'gmi_preauth_function_owner',
           'SET'
       ) THEN
        RAISE EXCEPTION 'g16i upgrade role-transition precondition failed';
    END IF;

    SELECT count(*),
           min(pg_catalog.pg_get_userbyid(relation.relowner)),
           bool_and(relation.relrowsecurity),
           bool_and(relation.relforcerowsecurity)
      INTO invitation_relation_count,
           invitation_owner,
           invitation_rls_enabled,
           invitation_rls_forced
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'invitations'
       AND relation.relkind = 'r';

    IF invitation_relation_count <> 1
       OR invitation_owner <> 'gmi_schema_owner'
       OR invitation_rls_enabled IS NOT TRUE
       OR invitation_rls_forced IS NOT TRUE THEN
        RAISE EXCEPTION 'g16i upgrade invitation-table precondition failed';
    END IF;

    SELECT count(*),
           bool_and(policy.polpermissive),
           min(policy.polcmd),
           (pg_catalog.array_agg(policy.polroles::text))[1]::oid[],
           min(pg_catalog.pg_get_expr(policy.polqual, policy.polrelid)),
           min(pg_catalog.pg_get_expr(policy.polwithcheck, policy.polrelid))
      INTO invitation_policy_count,
           invitation_policy_permissive,
           invitation_policy_command,
           invitation_policy_roles,
           invitation_policy_expression,
           invitation_policy_check
      FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'invitations'
       AND policy.polname = 'rls_invitations_preauth_function_select';

    IF invitation_policy_count <> 1
       OR invitation_policy_permissive IS NOT TRUE
       OR invitation_policy_command IS DISTINCT FROM 'r'
       OR pg_catalog.cardinality(invitation_policy_roles) IS DISTINCT FROM 1
       OR pg_catalog.pg_get_userbyid(invitation_policy_roles[1])
           IS DISTINCT FROM 'gmi_preauth_function_owner'
       OR invitation_policy_expression IS DISTINCT FROM 'true'
       OR invitation_policy_check IS NOT NULL THEN
        RAISE EXCEPTION 'g16i upgrade invitation-policy precondition failed';
    END IF;

    SELECT count(*),
           (pg_catalog.array_agg(proc.oid))[1],
           min(pg_catalog.oidvectortypes(proc.proargtypes)),
           min(pg_catalog.pg_get_userbyid(proc.proowner)),
           min(language.lanname),
           min(proc.provolatile),
           bool_and(proc.proisstrict),
           bool_and(proc.prosecdef),
           bool_and(proc.proleakproof),
           (pg_catalog.array_agg(proc.proconfig::text))[1]::text[],
           min(pg_catalog.pg_get_function_result(proc.oid))
      INTO invitation_function_count,
           invitation_function_oid,
           invitation_function_arguments,
           invitation_function_owner,
           invitation_function_language,
           invitation_function_volatility,
           invitation_function_strict,
           invitation_function_security_definer,
           invitation_function_leakproof,
           invitation_function_config,
           invitation_function_result
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
      JOIN pg_catalog.pg_language AS language
        ON language.oid = proc.prolang
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'preauth_resolve_invitation';

    SELECT count(*) FILTER (
               WHERE privilege.grantee = 0
                 AND privilege.privilege_type = 'EXECUTE'
           ),
           count(*) FILTER (
               WHERE grantee.rolname = 'gmi_preauth_runtime'
                 AND privilege.privilege_type = 'EXECUTE'
                 AND NOT privilege.is_grantable
           )
      INTO invitation_public_execute_count,
           invitation_runtime_execute_count
      FROM pg_catalog.pg_proc AS proc
      CROSS JOIN LATERAL pg_catalog.aclexplode(
          COALESCE(
              proc.proacl,
              pg_catalog.acldefault('f', proc.proowner)
          )
      ) AS privilege
      LEFT JOIN pg_catalog.pg_roles AS grantee
        ON grantee.oid = privilege.grantee
     WHERE proc.oid = invitation_function_oid;

    IF invitation_function_count <> 1
       OR invitation_function_arguments IS DISTINCT FROM 'bytea'
       OR invitation_function_owner IS DISTINCT FROM 'gmi_preauth_function_owner'
       OR invitation_function_language IS DISTINCT FROM 'sql'
       OR invitation_function_volatility IS DISTINCT FROM 's'
       OR invitation_function_strict IS NOT TRUE
       OR invitation_function_security_definer IS NOT TRUE
       OR invitation_function_leakproof IS NOT FALSE
       OR invitation_function_config IS DISTINCT FROM
           ARRAY['search_path=pg_catalog, gmi, pg_temp']::text[]
       OR invitation_function_result IS DISTINCT FROM
           {_INVITATION_FUNCTION_RESULT_SQL}
       OR invitation_public_execute_count <> 0
       OR invitation_runtime_execute_count <> 1 THEN
        RAISE EXCEPTION 'g16i upgrade invitation-function precondition failed';
    END IF;
END
$g16i_upgrade_preconditions$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute("LOCK TABLE gmi.invitations IN ACCESS EXCLUSIVE MODE")
    _execute("ALTER TABLE gmi.invitations NO FORCE ROW LEVEL SECURITY")
    _execute(
        """
DO $g16i_empty_invitation_guard$
DECLARE
    invitation_row_present boolean;
BEGIN
    SELECT EXISTS (SELECT 1 FROM gmi.invitations)
      INTO invitation_row_present;
    IF invitation_row_present THEN
        RAISE EXCEPTION 'g16i upgrade requires an empty invitation table';
    END IF;
END
$g16i_empty_invitation_guard$;
"""
    )
    _execute("ALTER TABLE gmi.invitations FORCE ROW LEVEL SECURITY")

    _execute("SET LOCAL ROLE gmi_preauth_function_owner")
    _execute(
        """
REVOKE EXECUTE ON FUNCTION
    gmi.preauth_resolve_invitation(bytea)
FROM gmi_preauth_runtime;
DROP FUNCTION gmi.preauth_resolve_invitation(bytea) RESTRICT;
"""
    )
    _execute(
        """
DO $g16i_function_absence$
DECLARE
    remaining_function_count integer;
BEGIN
    SELECT count(*)
      INTO remaining_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'preauth_resolve_invitation';
    IF remaining_function_count <> 0 THEN
        RAISE EXCEPTION 'g16i upgrade invitation-function removal failed';
    END IF;
END
$g16i_function_absence$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        f"""
REVOKE ALL PRIVILEGES ON TABLE gmi.invitations FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES ({_INVITATION_COLUMNS})
ON TABLE gmi.invitations FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
DROP POLICY rls_invitations_preauth_function_select ON gmi.invitations;
DROP TABLE gmi.invitations RESTRICT;
"""
    )
    _execute(
        """
DO $g16i_upgrade_final_state$
DECLARE
    table_names text[];
    table_owner_count integer;
    rls_table_count integer;
    policy_names text[];
    function_names text[];
    invitation_relation_count integer;
    invitation_constraint_count integer;
BEGIN
    SELECT pg_catalog.array_agg(relation.relname ORDER BY relation.relname),
           count(*) FILTER (
               WHERE pg_catalog.pg_get_userbyid(relation.relowner)
                   = 'gmi_schema_owner'
           ),
           count(*) FILTER (
               WHERE relation.relrowsecurity AND relation.relforcerowsecurity
           )
      INTO table_names, table_owner_count, rls_table_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relkind IN ('r', 'p');

    SELECT pg_catalog.array_agg(policy.polname ORDER BY policy.polname)
      INTO policy_names
      FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';

    SELECT pg_catalog.array_agg(proc.proname ORDER BY proc.proname)
      INTO function_names
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname LIKE 'preauth_resolve_%';

    SELECT count(*)
      INTO invitation_relation_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname IN (
           'invitations',
           'ix_invitations_consumed_by_user_id',
           'ix_invitations_expires_at',
           'ix_invitations_invited_email',
           'pk_invitations',
           'uq_invitations_token_hash'
       );

    SELECT count(*)
      INTO invitation_constraint_count
      FROM pg_catalog.pg_constraint
     WHERE conname IN (
         'pk_invitations',
         'uq_invitations_token_hash',
         'ck_invitations_consumed_state',
         'ck_invitations_consumed_at_not_before_created_at',
         'ck_invitations_consumed_or_revoked',
         'ck_invitations_expires_at_after_created_at',
         'ck_invitations_invited_email_bounded',
         'ck_invitations_revoked_at_not_before_created_at',
         'ck_invitations_token_hash_length',
         'fk_invitations_consumed_by_user_id_users'
     );

    IF table_names IS DISTINCT FROM ARRAY[
           'application_sessions', 'external_identities', 'users'
       ]::text[]
       OR table_owner_count <> 3
       OR rls_table_count <> 3
       OR policy_names IS DISTINCT FROM ARRAY[
           'rls_application_sessions_authenticated_select_own',
           'rls_application_sessions_authenticated_update_own',
           'rls_application_sessions_preauth_function_select',
           'rls_external_identities_authenticated_select_own',
           'rls_external_identities_authenticated_update_own',
           'rls_external_identities_preauth_function_select',
           'rls_users_authenticated_select_own',
           'rls_users_preauth_function_select'
       ]::text[]
       OR function_names IS DISTINCT FROM ARRAY[
           'preauth_resolve_application_session',
           'preauth_resolve_external_identity'
       ]::text[]
       OR invitation_relation_count <> 0
       OR invitation_constraint_count <> 0 THEN
        RAISE EXCEPTION 'g16i upgrade final-state verification failed';
    END IF;
END
$g16i_upgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Reconstruct the exact historical g16g0003 invitation state."""

    _execute(
        f"""
DO $g16i_downgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    schema_owner text;
    table_names text[];
    table_owners text[];
    capability_role_count integer;
    compliant_capability_role_count integer;
    invitation_relation_count integer;
    invitation_function_count integer;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16i downgrade requires the session role';
    END IF;

    SELECT count(*), min(version_num)
      INTO version_row_count, version_value
      FROM public.gmi_alembic_version;
    IF version_row_count <> 1 OR version_value <> 'g16i0004' THEN
        RAISE EXCEPTION 'g16i downgrade revision precondition failed';
    END IF;

    SELECT pg_catalog.pg_get_userbyid(namespace.nspowner)
      INTO schema_owner
      FROM pg_catalog.pg_namespace AS namespace
     WHERE namespace.nspname = 'gmi';

    SELECT pg_catalog.array_agg(relation.relname ORDER BY relation.relname),
           pg_catalog.array_agg(
               pg_catalog.pg_get_userbyid(relation.relowner)
               ORDER BY relation.relname
           )
      INTO table_names, table_owners
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relkind IN ('r', 'p');

    SELECT count(*)
      INTO invitation_relation_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'invitations';

    SELECT count(*)
      INTO invitation_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'preauth_resolve_invitation';

    SELECT count(*),
           count(*) FILTER (
               WHERE NOT rolcanlogin
                 AND NOT rolsuper
                 AND NOT rolcreatedb
                 AND NOT rolcreaterole
                 AND NOT rolreplication
                 AND NOT rolbypassrls
           )
      INTO capability_role_count, compliant_capability_role_count
      FROM pg_catalog.pg_roles
     WHERE rolname IN ({_CAPABILITY_ROLES});

    IF schema_owner <> 'gmi_schema_owner'
       OR table_names IS DISTINCT FROM ARRAY[
           'application_sessions', 'external_identities', 'users'
       ]::text[]
       OR table_owners IS DISTINCT FROM ARRAY[
           'gmi_schema_owner', 'gmi_schema_owner', 'gmi_schema_owner'
       ]::text[]
       OR invitation_relation_count <> 0
       OR invitation_function_count <> 0
       OR capability_role_count <> 6
       OR compliant_capability_role_count <> 6
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner',
           'gmi_preauth_function_owner',
           'SET'
       ) THEN
        RAISE EXCEPTION 'g16i downgrade precondition failed';
    END IF;
END
$g16i_downgrade_preconditions$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
CREATE TABLE gmi.invitations (
    invitation_id uuid NOT NULL,
    invited_email character varying(320) NOT NULL,
    token_hash bytea NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    consumed_by_user_id uuid,
    revoked_at timestamp with time zone,
    CONSTRAINT pk_invitations PRIMARY KEY (invitation_id),
    CONSTRAINT uq_invitations_token_hash UNIQUE (token_hash),
    CONSTRAINT ck_invitations_consumed_state
        CHECK ((consumed_at IS NULL) = (consumed_by_user_id IS NULL)),
    CONSTRAINT ck_invitations_consumed_at_not_before_created_at
        CHECK (consumed_at IS NULL OR consumed_at >= created_at),
    CONSTRAINT ck_invitations_consumed_or_revoked
        CHECK (consumed_at IS NULL OR revoked_at IS NULL),
    CONSTRAINT ck_invitations_expires_at_after_created_at
        CHECK (expires_at > created_at),
    CONSTRAINT ck_invitations_invited_email_bounded
        CHECK (
            invited_email = btrim(invited_email)
            AND char_length(invited_email) BETWEEN 1 AND 320
        ),
    CONSTRAINT ck_invitations_revoked_at_not_before_created_at
        CHECK (revoked_at IS NULL OR revoked_at >= created_at),
    CONSTRAINT ck_invitations_token_hash_length
        CHECK (octet_length(token_hash) = 32),
    CONSTRAINT fk_invitations_consumed_by_user_id_users
        FOREIGN KEY (consumed_by_user_id) REFERENCES gmi.users (user_id)
);
CREATE INDEX ix_invitations_consumed_by_user_id
    ON gmi.invitations (consumed_by_user_id);
CREATE INDEX ix_invitations_expires_at
    ON gmi.invitations (expires_at);
CREATE INDEX ix_invitations_invited_email
    ON gmi.invitations (invited_email);
"""
    )
    _execute(
        f"""
REVOKE ALL PRIVILEGES ON TABLE gmi.invitations FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
REVOKE ALL PRIVILEGES ({_INVITATION_COLUMNS})
ON TABLE gmi.invitations FROM
    PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner;
GRANT SELECT ({_INVITATION_COLUMNS})
ON TABLE gmi.invitations TO gmi_preauth_function_owner;

CREATE POLICY rls_invitations_preauth_function_select
ON gmi.invitations AS PERMISSIVE
FOR SELECT TO gmi_preauth_function_owner
USING (true);
ALTER TABLE gmi.invitations ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.invitations FORCE ROW LEVEL SECURITY;
"""
    )

    _execute("SET LOCAL ROLE gmi_preauth_function_owner")
    _execute(
        """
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
AS $g16i_invitation$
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
$g16i_invitation$;
REVOKE ALL PRIVILEGES ON FUNCTION
    gmi.preauth_resolve_invitation(bytea)
FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    gmi.preauth_resolve_invitation(bytea)
TO gmi_preauth_runtime;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
DO $g16i_downgrade_final_state$
DECLARE
    invitation_row_count integer;
    invitation_relation_count integer;
    invitation_owner text;
    invitation_rls_enabled boolean;
    invitation_rls_forced boolean;
    invitation_policy_count integer;
    invitation_function_count integer;
    invitation_function_oid oid;
    invitation_public_execute_count integer;
    invitation_runtime_execute_count integer;
BEGIN
    SELECT count(*) INTO invitation_row_count FROM gmi.invitations;
    SELECT count(*),
           min(pg_catalog.pg_get_userbyid(relation.relowner)),
           bool_and(relation.relrowsecurity),
           bool_and(relation.relforcerowsecurity)
      INTO invitation_relation_count,
           invitation_owner,
           invitation_rls_enabled,
           invitation_rls_forced
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'invitations'
       AND relation.relkind = 'r';
    SELECT count(*)
      INTO invitation_policy_count
      FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'invitations'
       AND policy.polname = 'rls_invitations_preauth_function_select';
    SELECT count(*), (pg_catalog.array_agg(proc.oid))[1]
      INTO invitation_function_count, invitation_function_oid
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'preauth_resolve_invitation';

    SELECT count(*) FILTER (
               WHERE privilege.grantee = 0
                 AND privilege.privilege_type = 'EXECUTE'
           ),
           count(*) FILTER (
               WHERE grantee.rolname = 'gmi_preauth_runtime'
                 AND privilege.privilege_type = 'EXECUTE'
                 AND NOT privilege.is_grantable
           )
      INTO invitation_public_execute_count,
           invitation_runtime_execute_count
      FROM pg_catalog.pg_proc AS proc
      CROSS JOIN LATERAL pg_catalog.aclexplode(
          COALESCE(
              proc.proacl,
              pg_catalog.acldefault('f', proc.proowner)
          )
      ) AS privilege
      LEFT JOIN pg_catalog.pg_roles AS grantee
        ON grantee.oid = privilege.grantee
     WHERE proc.oid = invitation_function_oid;

    IF invitation_row_count <> 0
       OR invitation_relation_count <> 1
       OR invitation_owner <> 'gmi_schema_owner'
       OR invitation_rls_enabled IS NOT TRUE
       OR invitation_rls_forced IS NOT TRUE
       OR invitation_policy_count <> 1
       OR invitation_function_count <> 1
       OR invitation_public_execute_count <> 0
       OR invitation_runtime_execute_count <> 1 THEN
        RAISE EXCEPTION 'g16i downgrade final-state verification failed';
    END IF;
END
$g16i_downgrade_final_state$;
"""
    )

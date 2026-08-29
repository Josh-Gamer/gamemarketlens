"""add oidc attempt and security audit foundation

Revision ID: g16j0005
Revises: g16i0004
"""

from collections.abc import Sequence

from alembic import op

revision: str = "g16j0005"
down_revision: str | Sequence[str] | None = "g16i0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _execute(statement: str) -> None:
    op.execute(statement)


def upgrade() -> None:
    """Install the exact uncomposed AuthDB-1 database boundary."""

    _execute(
        """
DO $g16j_upgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    stable_role_count integer;
    safe_stable_role_count integer;
    login_membership_count integer;
    capability_membership_count integer;
    current_table_names text[];
    current_policy_names text[];
    current_function_names text[];
    new_relation_count integer;
    new_function_count integer;
    auth_login_name text;
    version_table_valid boolean;
    schema_owner_valid boolean;
    invalid_rls_table_present boolean;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16j migration requires the session role';
    END IF;

    SELECT count(*), min(version_num)
      INTO version_row_count, version_value
      FROM public.gmi_alembic_version;
    IF version_row_count <> 1 OR version_value <> 'g16i0004' THEN
        RAISE EXCEPTION 'g16j revision precondition failed';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM pg_catalog.pg_class AS relation
          JOIN pg_catalog.pg_namespace AS namespace
            ON namespace.oid = relation.relnamespace
         WHERE namespace.nspname = 'public'
           AND relation.relname = 'gmi_alembic_version'
           AND relation.relkind = 'r'
           AND pg_catalog.pg_get_userbyid(relation.relowner) = session_user
    ) INTO version_table_valid;
    IF NOT version_table_valid OR NOT pg_catalog.has_table_privilege(
        'gmi_schema_owner',
        'public.gmi_alembic_version',
        'SELECT, INSERT, UPDATE, DELETE'
    ) THEN
        RAISE EXCEPTION 'g16j version-table precondition failed';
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
      INTO stable_role_count, safe_stable_role_count
      FROM pg_catalog.pg_roles
     WHERE rolname IN (
         'gmi_schema_owner',
         'gmi_authenticated_runtime',
         'gmi_preauth_runtime',
         'gmi_preauth_function_owner',
         'gmi_operator_runtime',
         'gmi_operator_function_owner',
         'gmi_auth_runtime',
         'gmi_auth_function_owner'
     );
    IF stable_role_count <> 8 OR safe_stable_role_count <> 8 THEN
        RAISE EXCEPTION 'g16j capability-role precondition failed';
    END IF;

    SELECT count(*)
      INTO capability_membership_count
      FROM pg_catalog.pg_auth_members AS membership
      JOIN pg_catalog.pg_roles AS granted ON granted.oid = membership.roleid
      JOIN pg_catalog.pg_roles AS member ON member.oid = membership.member
     WHERE (granted.rolname, member.rolname) IN (
         ('gmi_preauth_function_owner', 'gmi_schema_owner'),
         ('gmi_operator_function_owner', 'gmi_schema_owner'),
         ('gmi_auth_function_owner', 'gmi_schema_owner')
     )
       AND NOT membership.admin_option
       AND NOT membership.inherit_option
       AND membership.set_option;
    IF capability_membership_count <> 3 THEN
        RAISE EXCEPTION 'g16j capability-membership precondition failed';
    END IF;

    SELECT count(*)
      INTO login_membership_count
      FROM pg_catalog.pg_auth_members AS membership
      JOIN pg_catalog.pg_roles AS granted ON granted.oid = membership.roleid
      JOIN pg_catalog.pg_roles AS member ON member.oid = membership.member
     WHERE member.rolcanlogin
       AND NOT member.rolsuper
       AND NOT member.rolcreatedb
       AND NOT member.rolcreaterole
       AND NOT member.rolreplication
       AND NOT member.rolbypassrls
       AND (
           (
               granted.rolname IN (
                   'gmi_authenticated_runtime',
                   'gmi_preauth_runtime',
                   'gmi_operator_runtime',
                   'gmi_auth_runtime'
               )
               AND membership.inherit_option
               AND NOT membership.set_option
               AND NOT membership.admin_option
           )
           OR (
               granted.rolname = 'gmi_schema_owner'
               AND member.rolname = session_user
               AND NOT membership.inherit_option
               AND membership.set_option
               AND NOT membership.admin_option
           )
       );
    IF login_membership_count <> 5 THEN
        RAISE EXCEPTION 'g16j environment-membership precondition failed';
    END IF;

    SELECT member.rolname
      INTO auth_login_name
      FROM pg_catalog.pg_auth_members AS membership
      JOIN pg_catalog.pg_roles AS granted ON granted.oid = membership.roleid
      JOIN pg_catalog.pg_roles AS member ON member.oid = membership.member
     WHERE granted.rolname = 'gmi_auth_runtime'
       AND member.rolcanlogin
       AND membership.inherit_option
       AND NOT membership.set_option
       AND NOT membership.admin_option;
    IF auth_login_name IS NULL
       OR pg_catalog.has_database_privilege(
           auth_login_name, current_database(), 'CREATE'
       )
       OR pg_catalog.has_database_privilege(
           auth_login_name, current_database(), 'TEMP'
       )
       OR NOT pg_catalog.has_database_privilege(
           auth_login_name,
           current_database(),
           'CONNECT'
       )
       OR NOT pg_catalog.has_database_privilege(
           'gmi_schema_owner',
           current_database(),
           'CREATE'
       )
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner',
           'gmi_preauth_function_owner',
           'SET'
       )
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner',
           'gmi_operator_function_owner',
           'SET'
       )
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner',
           'gmi_auth_function_owner',
           'SET'
       ) THEN
        RAISE EXCEPTION 'g16j role-transition precondition failed';
    END IF;

    SELECT pg_catalog.array_agg(relation.relname ORDER BY relation.relname)
      INTO current_table_names
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relkind IN ('r', 'p');
    SELECT pg_catalog.array_agg(policy.polname ORDER BY policy.polname)
      INTO current_policy_names
      FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT pg_catalog.array_agg(proc.proname ORDER BY proc.proname)
      INTO current_function_names
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi';

    IF current_table_names IS DISTINCT FROM ARRAY[
           'application_sessions', 'external_identities', 'users'
       ]::text[]
       OR current_policy_names IS DISTINCT FROM ARRAY[
           'rls_application_sessions_authenticated_select_own',
           'rls_application_sessions_authenticated_update_own',
           'rls_application_sessions_preauth_function_select',
           'rls_external_identities_authenticated_select_own',
           'rls_external_identities_authenticated_update_own',
           'rls_external_identities_preauth_function_select',
           'rls_users_authenticated_select_own',
           'rls_users_preauth_function_select'
       ]::text[]
       OR current_function_names IS DISTINCT FROM ARRAY[
           'preauth_resolve_application_session',
           'preauth_resolve_external_identity'
       ]::text[] THEN
        RAISE EXCEPTION 'g16j current-catalog precondition failed';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM pg_catalog.pg_namespace AS namespace
         WHERE namespace.nspname = 'gmi'
           AND pg_catalog.pg_get_userbyid(namespace.nspowner) = 'gmi_schema_owner'
    ) INTO schema_owner_valid;
    SELECT EXISTS (
        SELECT 1
          FROM pg_catalog.pg_class AS relation
          JOIN pg_catalog.pg_namespace AS namespace
            ON namespace.oid = relation.relnamespace
         WHERE namespace.nspname = 'gmi'
           AND relation.relkind IN ('r', 'p')
           AND (
               pg_catalog.pg_get_userbyid(relation.relowner) <> 'gmi_schema_owner'
               OR NOT relation.relrowsecurity
               OR NOT relation.relforcerowsecurity
           )
    ) INTO invalid_rls_table_present;
    IF NOT schema_owner_valid OR invalid_rls_table_present THEN
        RAISE EXCEPTION 'g16j ownership or RLS precondition failed';
    END IF;

    SELECT count(*)
      INTO new_relation_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname IN (
           'oidc_authorization_attempts',
           'security_audit_events',
           'uq_oidc_authorization_attempts_envelope_nonce',
           'ix_oidc_authorization_attempts_active_expiry',
           'ix_oidc_authorization_attempts_consumed_pending',
           'ix_oidc_authorization_attempts_completed',
           'ix_oidc_authorization_attempts_failed',
           'ix_oidc_authorization_attempts_correlation',
           'ix_security_audit_events_occurred',
           'ix_security_audit_events_correlation',
           'ix_security_audit_events_attempt',
           'ix_security_audit_events_name'
       );
    SELECT count(*)
      INTO new_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname IN (
           'create_oidc_authorization_attempt',
           'consume_oidc_authorization_attempt',
           'record_oidc_authorization_attempt_failure',
           'cleanup_oidc_authorization_attempts'
       );
    IF new_relation_count <> 0 OR new_function_count <> 0 THEN
        RAISE EXCEPTION 'g16j new-object absence precondition failed';
    END IF;
END;
$g16j_upgrade_preconditions$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
GRANT USAGE ON SCHEMA gmi TO gmi_auth_runtime;
GRANT USAGE, CREATE ON SCHEMA gmi TO gmi_auth_function_owner;
"""
    )
    _execute(
        """
CREATE TABLE gmi.oidc_authorization_attempts (
    authorization_attempt_id uuid NOT NULL,
    handle_digest bytea NOT NULL,
    provider_issuer text NOT NULL,
    client_identity text NOT NULL,
    intent text NOT NULL,
    state_digest bytea NOT NULL,
    nonce_digest bytea NOT NULL,
    sealed_pkce_verifier bytea NOT NULL,
    sealing_key_id text NOT NULL,
    return_destination text NOT NULL,
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    consumed_at timestamptz,
    completed_at timestamptz,
    failed_at timestamptz,
    failure_category text,
    correlation_id uuid NOT NULL,
    CONSTRAINT pk_oidc_authorization_attempts
        PRIMARY KEY (authorization_attempt_id),
    CONSTRAINT uq_oidc_authorization_attempts_handle_digest
        UNIQUE (handle_digest),
    CONSTRAINT uq_oidc_authorization_attempts_state_digest
        UNIQUE (state_digest),
    CONSTRAINT uq_oidc_authorization_attempts_nonce_digest
        UNIQUE (nonce_digest),
    CONSTRAINT ck_oidc_authorization_attempts_handle_digest_32
        CHECK (octet_length(handle_digest) = 32),
    CONSTRAINT ck_oidc_authorization_attempts_state_digest_32
        CHECK (octet_length(state_digest) = 32),
    CONSTRAINT ck_oidc_authorization_attempts_nonce_digest_32
        CHECK (octet_length(nonce_digest) = 32),
    CONSTRAINT ck_oidc_authorization_attempts_issuer CHECK (
        octet_length(provider_issuer) BETWEEN 1 AND 2048
        AND provider_issuer = btrim(provider_issuer)
        AND provider_issuer !~ '[[:cntrl:]]'
    ),
    CONSTRAINT ck_oidc_authorization_attempts_client CHECK (
        octet_length(client_identity) BETWEEN 1 AND 255
        AND client_identity = btrim(client_identity)
        AND client_identity !~ '[[:cntrl:]]'
    ),
    CONSTRAINT ck_oidc_authorization_attempts_intent
        CHECK (intent IN ('sign_in', 'sign_up', 'operator_step_up')),
    CONSTRAINT ck_oidc_authorization_attempts_envelope CHECK (
        octet_length(sealed_pkce_verifier) = 61
        AND get_byte(sealed_pkce_verifier, 0) = 1
    ),
    CONSTRAINT ck_oidc_authorization_attempts_key_id
        CHECK (sealing_key_id ~ '^[A-Za-z0-9_-]{1,16}$'),
    CONSTRAINT ck_oidc_authorization_attempts_return_destination
        CHECK (return_destination ~ '^[a-z][a-z0-9_]{0,63}$'),
    CONSTRAINT ck_oidc_authorization_attempts_time CHECK (
        isfinite(created_at)
        AND isfinite(expires_at)
        AND expires_at = created_at + INTERVAL '8 minutes'
        AND (consumed_at IS NULL OR (
            isfinite(consumed_at) AND consumed_at >= created_at
        ))
        AND (completed_at IS NULL OR (
            isfinite(completed_at) AND completed_at >= created_at
        ))
        AND (failed_at IS NULL OR (
            isfinite(failed_at) AND failed_at >= created_at
        ))
    ),
    CONSTRAINT ck_oidc_authorization_attempts_failure_pair
        CHECK ((failed_at IS NULL) = (failure_category IS NULL)),
    CONSTRAINT ck_oidc_authorization_attempts_terminal_exclusive CHECK (
        NOT (completed_at IS NOT NULL AND failed_at IS NOT NULL)
        AND (completed_at IS NULL OR consumed_at IS NOT NULL)
    ),
    CONSTRAINT ck_oidc_authorization_attempts_failure_category CHECK (
        failure_category IS NULL OR failure_category IN (
            'expired', 'state_mismatch', 'callback_rejected',
            'provider_unavailable', 'provider_rejected',
            'token_validation_failed', 'sealed_verifier_unavailable'
        )
    )
);
CREATE UNIQUE INDEX uq_oidc_authorization_attempts_envelope_nonce
    ON gmi.oidc_authorization_attempts (
        sealing_key_id,
        substring(sealed_pkce_verifier FROM 2 FOR 12)
    );
CREATE INDEX ix_oidc_authorization_attempts_active_expiry
    ON gmi.oidc_authorization_attempts (expires_at, authorization_attempt_id)
    WHERE consumed_at IS NULL AND completed_at IS NULL AND failed_at IS NULL;
CREATE INDEX ix_oidc_authorization_attempts_consumed_pending
    ON gmi.oidc_authorization_attempts (consumed_at, authorization_attempt_id)
    WHERE consumed_at IS NOT NULL AND completed_at IS NULL AND failed_at IS NULL;
CREATE INDEX ix_oidc_authorization_attempts_completed
    ON gmi.oidc_authorization_attempts (completed_at, authorization_attempt_id)
    WHERE completed_at IS NOT NULL;
CREATE INDEX ix_oidc_authorization_attempts_failed
    ON gmi.oidc_authorization_attempts (failed_at, authorization_attempt_id)
    WHERE failed_at IS NOT NULL;
CREATE INDEX ix_oidc_authorization_attempts_correlation
    ON gmi.oidc_authorization_attempts (
        correlation_id,
        authorization_attempt_id
    );
"""
    )
    _execute(
        """
CREATE TABLE gmi.security_audit_events (
    security_audit_event_id uuid NOT NULL,
    occurred_at timestamptz NOT NULL,
    event_name text NOT NULL,
    outcome text NOT NULL,
    reason_code text,
    authorization_attempt_id uuid,
    provider_alias text NOT NULL,
    intent text,
    correlation_id uuid NOT NULL,
    CONSTRAINT pk_security_audit_events
        PRIMARY KEY (security_audit_event_id),
    CONSTRAINT ck_security_audit_events_time CHECK (isfinite(occurred_at)),
    CONSTRAINT ck_security_audit_events_name CHECK (event_name IN (
        'oidc_authorization_started',
        'self_registration_started',
        'oidc_authorization_consumed',
        'oidc_callback_failed'
    )),
    CONSTRAINT ck_security_audit_events_outcome CHECK (
        outcome IN ('started', 'consumed', 'rejected', 'unavailable')
    ),
    CONSTRAINT ck_security_audit_events_reason CHECK (
        (event_name IN (
            'oidc_authorization_started', 'self_registration_started'
        ) AND outcome = 'started' AND reason_code IS NULL)
        OR (event_name = 'oidc_authorization_consumed'
            AND outcome = 'consumed' AND reason_code IS NULL)
        OR (event_name = 'oidc_callback_failed' AND outcome = 'rejected'
            AND reason_code IN (
                'expired', 'state_mismatch', 'callback_rejected',
                'provider_rejected', 'token_validation_failed'
            ))
        OR (event_name = 'oidc_callback_failed' AND outcome = 'unavailable'
            AND reason_code IN (
                'provider_unavailable', 'sealed_verifier_unavailable'
            ))
    ),
    CONSTRAINT ck_security_audit_events_provider
        CHECK (provider_alias = 'auth0'),
    CONSTRAINT ck_security_audit_events_intent CHECK (
        (intent IS NULL OR intent IN (
            'sign_in', 'sign_up', 'operator_step_up'
        ))
        AND (event_name NOT IN (
            'oidc_authorization_started',
            'self_registration_started',
            'oidc_authorization_consumed'
        ) OR intent IS NOT NULL)
        AND (event_name <> 'self_registration_started' OR intent = 'sign_up')
    ),
    CONSTRAINT ck_security_audit_events_attempt CHECK (
        (event_name NOT IN (
            'oidc_authorization_started',
            'self_registration_started',
            'oidc_authorization_consumed'
        ) OR authorization_attempt_id IS NOT NULL)
        AND (event_name <> 'oidc_callback_failed'
            OR authorization_attempt_id IS NOT NULL
            OR reason_code = 'callback_rejected')
    )
);
CREATE INDEX ix_security_audit_events_occurred
    ON gmi.security_audit_events (occurred_at, security_audit_event_id);
CREATE INDEX ix_security_audit_events_correlation
    ON gmi.security_audit_events (
        correlation_id,
        occurred_at,
        security_audit_event_id
    );
CREATE INDEX ix_security_audit_events_attempt
    ON gmi.security_audit_events (
        authorization_attempt_id,
        occurred_at,
        security_audit_event_id
    ) WHERE authorization_attempt_id IS NOT NULL;
CREATE INDEX ix_security_audit_events_name
    ON gmi.security_audit_events (
        event_name,
        occurred_at,
        security_audit_event_id
    );
"""
    )
    _execute(
        """
REVOKE ALL PRIVILEGES ON TABLE
    gmi.oidc_authorization_attempts,
    gmi.security_audit_events
FROM PUBLIC,
    gmi_authenticated_runtime,
    gmi_preauth_runtime,
    gmi_preauth_function_owner,
    gmi_operator_runtime,
    gmi_operator_function_owner,
    gmi_auth_runtime,
    gmi_auth_function_owner;

GRANT SELECT (
    authorization_attempt_id,
    handle_digest,
    provider_issuer,
    client_identity,
    intent,
    state_digest,
    nonce_digest,
    sealed_pkce_verifier,
    sealing_key_id,
    return_destination,
    created_at,
    expires_at,
    consumed_at,
    completed_at,
    failed_at,
    failure_category,
    correlation_id
) ON TABLE gmi.oidc_authorization_attempts TO gmi_auth_function_owner;
GRANT INSERT (
    authorization_attempt_id,
    handle_digest,
    provider_issuer,
    client_identity,
    intent,
    state_digest,
    nonce_digest,
    sealed_pkce_verifier,
    sealing_key_id,
    return_destination,
    created_at,
    expires_at,
    correlation_id
) ON TABLE gmi.oidc_authorization_attempts TO gmi_auth_function_owner;
GRANT UPDATE (
    consumed_at,
    failed_at,
    failure_category
) ON TABLE gmi.oidc_authorization_attempts TO gmi_auth_function_owner;
GRANT DELETE ON TABLE
    gmi.oidc_authorization_attempts TO gmi_auth_function_owner;
GRANT SELECT (
    security_audit_event_id,
    occurred_at,
    event_name,
    outcome,
    reason_code,
    authorization_attempt_id,
    provider_alias,
    intent,
    correlation_id
) ON TABLE gmi.security_audit_events TO gmi_auth_function_owner;
GRANT INSERT (
    security_audit_event_id,
    occurred_at,
    event_name,
    outcome,
    reason_code,
    authorization_attempt_id,
    provider_alias,
    intent,
    correlation_id
) ON TABLE gmi.security_audit_events TO gmi_auth_function_owner;

ALTER TABLE gmi.oidc_authorization_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.oidc_authorization_attempts FORCE ROW LEVEL SECURITY;
ALTER TABLE gmi.security_audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.security_audit_events FORCE ROW LEVEL SECURITY;

CREATE POLICY rls_oidc_authorization_attempts_auth_function_select
ON gmi.oidc_authorization_attempts AS PERMISSIVE
FOR SELECT TO gmi_auth_function_owner USING (true);
CREATE POLICY rls_oidc_authorization_attempts_auth_function_insert
ON gmi.oidc_authorization_attempts AS PERMISSIVE
FOR INSERT TO gmi_auth_function_owner WITH CHECK (true);
CREATE POLICY rls_oidc_authorization_attempts_auth_function_update
ON gmi.oidc_authorization_attempts AS PERMISSIVE
FOR UPDATE TO gmi_auth_function_owner USING (true) WITH CHECK (true);
CREATE POLICY rls_oidc_authorization_attempts_auth_function_delete
ON gmi.oidc_authorization_attempts AS PERMISSIVE
FOR DELETE TO gmi_auth_function_owner USING (true);
CREATE POLICY rls_security_audit_events_auth_function_select
ON gmi.security_audit_events AS PERMISSIVE
FOR SELECT TO gmi_auth_function_owner USING (true);
CREATE POLICY rls_security_audit_events_auth_function_insert
ON gmi.security_audit_events AS PERMISSIVE
FOR INSERT TO gmi_auth_function_owner WITH CHECK (true);
"""
    )

    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
CREATE FUNCTION gmi.create_oidc_authorization_attempt(
    p_authorization_attempt_id uuid,
    p_handle_digest bytea,
    p_provider_issuer text,
    p_client_identity text,
    p_intent text,
    p_state_digest bytea,
    p_nonce_digest bytea,
    p_sealed_pkce_verifier bytea,
    p_sealing_key_id text,
    p_return_destination text,
    p_created_at timestamptz,
    p_expires_at timestamptz,
    p_correlation_id uuid,
    p_authorization_started_event_id uuid,
    p_self_registration_started_event_id uuid
)
RETURNS TABLE (
    authorization_attempt_id uuid,
    created_at timestamptz,
    expires_at timestamptz,
    replayed boolean
)
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
CALLED ON NULL INPUT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16j_create$
DECLARE
    collision_count integer;
    existing_attempt gmi.oidc_authorization_attempts%ROWTYPE;
    matching_audit_count integer;
    colliding_audit_count integer;
    audit_id_collision boolean;
    expected_audit_count integer;
BEGIN
    IF p_authorization_attempt_id IS NULL
       OR p_handle_digest IS NULL
       OR octet_length(p_handle_digest) <> 32
       OR p_provider_issuer IS NULL
       OR octet_length(p_provider_issuer) NOT BETWEEN 1 AND 2048
       OR p_provider_issuer <> btrim(p_provider_issuer)
       OR p_provider_issuer ~ '[[:cntrl:]]'
       OR p_client_identity IS NULL
       OR octet_length(p_client_identity) NOT BETWEEN 1 AND 255
       OR p_client_identity <> btrim(p_client_identity)
       OR p_client_identity ~ '[[:cntrl:]]'
       OR p_intent IS NULL
       OR p_intent NOT IN ('sign_in', 'sign_up', 'operator_step_up')
       OR p_state_digest IS NULL
       OR octet_length(p_state_digest) <> 32
       OR p_nonce_digest IS NULL
       OR octet_length(p_nonce_digest) <> 32
       OR p_sealed_pkce_verifier IS NULL
       OR octet_length(p_sealed_pkce_verifier) <> 61
       OR get_byte(p_sealed_pkce_verifier, 0) <> 1
       OR p_sealing_key_id IS NULL
       OR p_sealing_key_id !~ '^[A-Za-z0-9_-]{1,16}$'
       OR p_return_destination IS NULL
       OR p_return_destination !~ '^[a-z][a-z0-9_]{0,63}$'
       OR p_created_at IS NULL
       OR NOT isfinite(p_created_at)
       OR p_expires_at IS NULL
       OR NOT isfinite(p_expires_at)
       OR p_expires_at <> p_created_at + INTERVAL '8 minutes'
       OR p_correlation_id IS NULL
       OR p_authorization_started_event_id IS NULL
       OR (p_intent = 'sign_up') <> (
           p_self_registration_started_event_id IS NOT NULL
       ) THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    SELECT count(*)
      INTO collision_count
      FROM gmi.oidc_authorization_attempts AS attempt
     WHERE attempt.authorization_attempt_id = p_authorization_attempt_id
        OR attempt.handle_digest = p_handle_digest
        OR attempt.state_digest = p_state_digest
        OR attempt.nonce_digest = p_nonce_digest
        OR (
            attempt.sealing_key_id = p_sealing_key_id
            AND substring(attempt.sealed_pkce_verifier FROM 2 FOR 12)
                = substring(p_sealed_pkce_verifier FROM 2 FOR 12)
        );

    IF collision_count > 0 THEN
        IF collision_count <> 1 THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
        END IF;
        SELECT attempt.*
          INTO existing_attempt
          FROM gmi.oidc_authorization_attempts AS attempt
         WHERE attempt.authorization_attempt_id = p_authorization_attempt_id
            OR attempt.handle_digest = p_handle_digest
            OR attempt.state_digest = p_state_digest
            OR attempt.nonce_digest = p_nonce_digest
            OR (
                attempt.sealing_key_id = p_sealing_key_id
                AND substring(attempt.sealed_pkce_verifier FROM 2 FOR 12)
                    = substring(p_sealed_pkce_verifier FROM 2 FOR 12)
            )
         FOR UPDATE;
        IF existing_attempt.authorization_attempt_id <> p_authorization_attempt_id
           OR existing_attempt.handle_digest <> p_handle_digest
           OR existing_attempt.provider_issuer <> p_provider_issuer
           OR existing_attempt.client_identity <> p_client_identity
           OR existing_attempt.intent <> p_intent
           OR existing_attempt.state_digest <> p_state_digest
           OR existing_attempt.nonce_digest <> p_nonce_digest
           OR existing_attempt.sealed_pkce_verifier <> p_sealed_pkce_verifier
           OR existing_attempt.sealing_key_id <> p_sealing_key_id
           OR existing_attempt.return_destination <> p_return_destination
           OR existing_attempt.created_at <> p_created_at
           OR existing_attempt.expires_at <> p_expires_at
           OR existing_attempt.correlation_id <> p_correlation_id
           OR existing_attempt.consumed_at IS NOT NULL
           OR existing_attempt.completed_at IS NOT NULL
           OR existing_attempt.failed_at IS NOT NULL THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
        END IF;

        SELECT count(*)
          INTO colliding_audit_count
          FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id IN (
             p_authorization_started_event_id,
             p_self_registration_started_event_id
         );
        SELECT count(*)
          INTO matching_audit_count
          FROM gmi.security_audit_events AS audit
         WHERE (
             audit.security_audit_event_id = p_authorization_started_event_id
             AND audit.occurred_at = p_created_at
             AND audit.event_name = 'oidc_authorization_started'
             AND audit.outcome = 'started'
             AND audit.reason_code IS NULL
             AND audit.authorization_attempt_id = p_authorization_attempt_id
             AND audit.provider_alias = 'auth0'
             AND audit.intent = p_intent
             AND audit.correlation_id = p_correlation_id
         ) OR (
             p_intent = 'sign_up'
             AND audit.security_audit_event_id
                 = p_self_registration_started_event_id
             AND audit.occurred_at = p_created_at
             AND audit.event_name = 'self_registration_started'
             AND audit.outcome = 'started'
             AND audit.reason_code IS NULL
             AND audit.authorization_attempt_id = p_authorization_attempt_id
             AND audit.provider_alias = 'auth0'
             AND audit.intent = 'sign_up'
             AND audit.correlation_id = p_correlation_id
         );
        expected_audit_count := 1;
        IF p_intent = 'sign_up' THEN
            expected_audit_count := 2;
        END IF;
        IF colliding_audit_count <> expected_audit_count
           OR matching_audit_count <> expected_audit_count THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
        END IF;
        RETURN QUERY SELECT
            existing_attempt.authorization_attempt_id,
            existing_attempt.created_at,
            existing_attempt.expires_at,
            true;
        RETURN;
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id IN (
             p_authorization_started_event_id,
             p_self_registration_started_event_id
         )
    ) INTO audit_id_collision;
    IF audit_id_collision THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    BEGIN
        INSERT INTO gmi.oidc_authorization_attempts (
            authorization_attempt_id,
            handle_digest,
            provider_issuer,
            client_identity,
            intent,
            state_digest,
            nonce_digest,
            sealed_pkce_verifier,
            sealing_key_id,
            return_destination,
            created_at,
            expires_at,
            correlation_id
        ) VALUES (
            p_authorization_attempt_id,
            p_handle_digest,
            p_provider_issuer,
            p_client_identity,
            p_intent,
            p_state_digest,
            p_nonce_digest,
            p_sealed_pkce_verifier,
            p_sealing_key_id,
            p_return_destination,
            p_created_at,
            p_expires_at,
            p_correlation_id
        );
        INSERT INTO gmi.security_audit_events (
            security_audit_event_id,
            occurred_at,
            event_name,
            outcome,
            reason_code,
            authorization_attempt_id,
            provider_alias,
            intent,
            correlation_id
        ) VALUES (
            p_authorization_started_event_id,
            p_created_at,
            'oidc_authorization_started',
            'started',
            NULL,
            p_authorization_attempt_id,
            'auth0',
            p_intent,
            p_correlation_id
        );
        IF p_intent = 'sign_up' THEN
            INSERT INTO gmi.security_audit_events (
                security_audit_event_id,
                occurred_at,
                event_name,
                outcome,
                reason_code,
                authorization_attempt_id,
                provider_alias,
                intent,
                correlation_id
            ) VALUES (
                p_self_registration_started_event_id,
                p_created_at,
                'self_registration_started',
                'started',
                NULL,
                p_authorization_attempt_id,
                'auth0',
                'sign_up',
                p_correlation_id
            );
        END IF;
    EXCEPTION WHEN unique_violation THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END;

    RETURN QUERY SELECT
        p_authorization_attempt_id,
        p_created_at,
        p_expires_at,
        false;
END;
$g16j_create$;
REVOKE EXECUTE ON FUNCTION gmi.create_oidc_authorization_attempt(
    uuid, bytea, text, text, text, bytea, bytea, bytea, text, text,
    timestamptz, timestamptz, uuid, uuid, uuid
) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.create_oidc_authorization_attempt(
    uuid, bytea, text, text, text, bytea, bytea, bytea, text, text,
    timestamptz, timestamptz, uuid, uuid, uuid
) TO gmi_auth_runtime;
"""
    )
    _execute(
        """
CREATE FUNCTION gmi.consume_oidc_authorization_attempt(
    p_handle_digest bytea,
    p_state_digest bytea,
    p_observed_at timestamptz,
    p_audit_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    authorization_attempt_id uuid,
    provider_issuer text,
    client_identity text,
    intent text,
    nonce_digest bytea,
    sealed_pkce_verifier bytea,
    sealing_key_id text,
    return_destination text,
    created_at timestamptz,
    expires_at timestamptz,
    consumed_at timestamptz
)
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16j_consume$
DECLARE
    attempt gmi.oidc_authorization_attempts%ROWTYPE;
    existing_audit gmi.security_audit_events%ROWTYPE;
    failure_reason text;
BEGIN
    IF octet_length(p_handle_digest) <> 32
       OR octet_length(p_state_digest) <> 32
       OR NOT isfinite(p_observed_at) THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    SELECT candidate.*
      INTO attempt
      FROM gmi.oidc_authorization_attempts AS candidate
     WHERE candidate.handle_digest = p_handle_digest
     FOR UPDATE;

    SELECT audit.*
      INTO existing_audit
      FROM gmi.security_audit_events AS audit
     WHERE audit.security_audit_event_id = p_audit_event_id;
    IF FOUND THEN
        IF existing_audit.occurred_at <> p_observed_at
           OR existing_audit.correlation_id <> p_correlation_id
           OR existing_audit.authorization_attempt_id
                IS DISTINCT FROM attempt.authorization_attempt_id
           OR existing_audit.intent IS DISTINCT FROM attempt.intent
           OR (
               attempt.authorization_attempt_id IS NULL
               AND NOT (
                   existing_audit.event_name = 'oidc_callback_failed'
                   AND existing_audit.outcome = 'rejected'
                   AND existing_audit.reason_code = 'callback_rejected'
               )
           )
           OR (
               attempt.authorization_attempt_id IS NOT NULL
               AND attempt.failed_at IS NOT NULL
               AND NOT (
                   existing_audit.event_name = 'oidc_callback_failed'
                   AND existing_audit.reason_code = attempt.failure_category
               )
           )
           OR (
               attempt.authorization_attempt_id IS NOT NULL
               AND attempt.failed_at IS NULL
               AND attempt.consumed_at IS NOT NULL
               AND NOT (
                   existing_audit.event_name = 'oidc_authorization_consumed'
                   AND existing_audit.outcome = 'consumed'
                   AND existing_audit.reason_code IS NULL
               )
           )
           OR (
               attempt.authorization_attempt_id IS NOT NULL
               AND attempt.failed_at IS NULL
               AND attempt.consumed_at IS NULL
           ) THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
        END IF;
        RETURN QUERY SELECT
            'unavailable'::text,
            NULL::uuid,
            NULL::text,
            NULL::text,
            NULL::text,
            NULL::bytea,
            NULL::bytea,
            NULL::text,
            NULL::text,
            NULL::timestamptz,
            NULL::timestamptz,
            NULL::timestamptz;
        RETURN;
    END IF;

    IF attempt.authorization_attempt_id IS NULL THEN
        INSERT INTO gmi.security_audit_events (
            security_audit_event_id, occurred_at, event_name, outcome,
            reason_code, authorization_attempt_id, provider_alias, intent,
            correlation_id
        ) VALUES (
            p_audit_event_id, p_observed_at, 'oidc_callback_failed', 'rejected',
            'callback_rejected', NULL, 'auth0', NULL, p_correlation_id
        );
    ELSIF attempt.consumed_at IS NULL
       AND attempt.completed_at IS NULL
       AND attempt.failed_at IS NULL
       AND p_observed_at >= attempt.created_at
       AND p_observed_at < attempt.expires_at
       AND attempt.state_digest = p_state_digest THEN
        UPDATE gmi.oidc_authorization_attempts
           SET consumed_at = p_observed_at
         WHERE oidc_authorization_attempts.authorization_attempt_id
             = attempt.authorization_attempt_id;
        INSERT INTO gmi.security_audit_events (
            security_audit_event_id, occurred_at, event_name, outcome,
            reason_code, authorization_attempt_id, provider_alias, intent,
            correlation_id
        ) VALUES (
            p_audit_event_id, p_observed_at, 'oidc_authorization_consumed',
            'consumed', NULL, attempt.authorization_attempt_id, 'auth0',
            attempt.intent, p_correlation_id
        );
        RETURN QUERY SELECT
            'consumed'::text,
            attempt.authorization_attempt_id,
            attempt.provider_issuer,
            attempt.client_identity,
            attempt.intent,
            attempt.nonce_digest,
            attempt.sealed_pkce_verifier,
            attempt.sealing_key_id,
            attempt.return_destination,
            attempt.created_at,
            attempt.expires_at,
            p_observed_at;
        RETURN;
    ELSE
        IF attempt.consumed_at IS NULL
           AND attempt.completed_at IS NULL
           AND attempt.failed_at IS NULL
           AND p_observed_at >= attempt.expires_at THEN
            failure_reason := 'expired';
        ELSIF attempt.consumed_at IS NULL
           AND attempt.completed_at IS NULL
           AND attempt.failed_at IS NULL
           AND attempt.state_digest <> p_state_digest THEN
            failure_reason := 'state_mismatch';
        ELSE
            failure_reason := 'callback_rejected';
        END IF;
        IF failure_reason IN ('expired', 'state_mismatch') THEN
            UPDATE gmi.oidc_authorization_attempts
               SET failed_at = p_observed_at,
                   failure_category = failure_reason
             WHERE oidc_authorization_attempts.authorization_attempt_id
                 = attempt.authorization_attempt_id;
        END IF;
        INSERT INTO gmi.security_audit_events (
            security_audit_event_id, occurred_at, event_name, outcome,
            reason_code, authorization_attempt_id, provider_alias, intent,
            correlation_id
        ) VALUES (
            p_audit_event_id, p_observed_at, 'oidc_callback_failed', 'rejected',
            failure_reason, attempt.authorization_attempt_id, 'auth0',
            attempt.intent, p_correlation_id
        );
    END IF;

    RETURN QUERY SELECT
        'unavailable'::text,
        NULL::uuid,
        NULL::text,
        NULL::text,
        NULL::text,
        NULL::bytea,
        NULL::bytea,
        NULL::text,
        NULL::text,
        NULL::timestamptz,
        NULL::timestamptz,
        NULL::timestamptz;
EXCEPTION WHEN unique_violation THEN
    RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
END;
$g16j_consume$;
REVOKE EXECUTE ON FUNCTION gmi.consume_oidc_authorization_attempt(
    bytea, bytea, timestamptz, uuid, uuid
) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.consume_oidc_authorization_attempt(
    bytea, bytea, timestamptz, uuid, uuid
) TO gmi_auth_runtime;
"""
    )
    _execute(
        """
CREATE FUNCTION gmi.record_oidc_authorization_attempt_failure(
    p_authorization_attempt_id uuid,
    p_failure_category text,
    p_observed_at timestamptz,
    p_audit_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    failed_at timestamptz,
    replayed boolean
)
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16j_failure$
DECLARE
    attempt gmi.oidc_authorization_attempts%ROWTYPE;
    existing_audit gmi.security_audit_events%ROWTYPE;
    audit_outcome text;
    audit_id_collision boolean;
BEGIN
    IF p_failure_category NOT IN (
           'callback_rejected',
           'provider_unavailable',
           'provider_rejected',
           'token_validation_failed',
           'sealed_verifier_unavailable'
       )
       OR NOT isfinite(p_observed_at) THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    SELECT candidate.*
      INTO attempt
      FROM gmi.oidc_authorization_attempts AS candidate
     WHERE candidate.authorization_attempt_id = p_authorization_attempt_id
     FOR UPDATE;

    IF attempt.authorization_attempt_id IS NULL
       OR attempt.consumed_at IS NULL
       OR attempt.completed_at IS NOT NULL THEN
        RETURN QUERY SELECT 'unavailable'::text, NULL::timestamptz, false;
        RETURN;
    END IF;

    audit_outcome := CASE
        WHEN p_failure_category IN (
            'provider_unavailable', 'sealed_verifier_unavailable'
        ) THEN 'unavailable'
        ELSE 'rejected'
    END;

    IF attempt.failed_at IS NOT NULL THEN
        SELECT audit.*
          INTO existing_audit
          FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id = p_audit_event_id;
        IF attempt.failure_category = p_failure_category
           AND attempt.failed_at = p_observed_at
           AND existing_audit.security_audit_event_id = p_audit_event_id
           AND existing_audit.occurred_at = p_observed_at
           AND existing_audit.event_name = 'oidc_callback_failed'
           AND existing_audit.outcome = audit_outcome
           AND existing_audit.reason_code = p_failure_category
           AND existing_audit.authorization_attempt_id
               = p_authorization_attempt_id
           AND existing_audit.provider_alias = 'auth0'
           AND existing_audit.intent = attempt.intent
           AND existing_audit.correlation_id = p_correlation_id THEN
            RETURN QUERY SELECT 'failed'::text, attempt.failed_at, true;
            RETURN;
        END IF;
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    IF p_observed_at < attempt.consumed_at THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;
    SELECT EXISTS (
        SELECT 1
          FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id = p_audit_event_id
    ) INTO audit_id_collision;
    IF audit_id_collision THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    UPDATE gmi.oidc_authorization_attempts
       SET failed_at = p_observed_at,
           failure_category = p_failure_category
     WHERE oidc_authorization_attempts.authorization_attempt_id
         = p_authorization_attempt_id;
    INSERT INTO gmi.security_audit_events (
        security_audit_event_id, occurred_at, event_name, outcome,
        reason_code, authorization_attempt_id, provider_alias, intent,
        correlation_id
    ) VALUES (
        p_audit_event_id, p_observed_at, 'oidc_callback_failed', audit_outcome,
        p_failure_category, p_authorization_attempt_id, 'auth0', attempt.intent,
        p_correlation_id
    );
    RETURN QUERY SELECT 'failed'::text, p_observed_at, false;
EXCEPTION WHEN unique_violation THEN
    RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
END;
$g16j_failure$;
REVOKE EXECUTE ON FUNCTION gmi.record_oidc_authorization_attempt_failure(
    uuid, text, timestamptz, uuid, uuid
) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.record_oidc_authorization_attempt_failure(
    uuid, text, timestamptz, uuid, uuid
) TO gmi_auth_runtime;
"""
    )
    _execute(
        """
CREATE FUNCTION gmi.cleanup_oidc_authorization_attempts(
    p_observed_at timestamptz,
    p_max_rows integer
)
RETURNS TABLE (deleted_count integer)
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16j_cleanup$
DECLARE
    removed integer;
BEGIN
    IF NOT isfinite(p_observed_at) OR p_max_rows NOT BETWEEN 1 AND 500 THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;
    WITH candidates AS (
        SELECT attempt.authorization_attempt_id
          FROM gmi.oidc_authorization_attempts AS attempt
         WHERE (
             attempt.completed_at IS NOT NULL
             AND attempt.completed_at <= p_observed_at - INTERVAL '1 hour'
         ) OR (
             attempt.failed_at IS NOT NULL
             AND attempt.failed_at <= p_observed_at - INTERVAL '24 hours'
         ) OR (
             attempt.consumed_at IS NOT NULL
             AND attempt.completed_at IS NULL
             AND attempt.failed_at IS NULL
             AND attempt.consumed_at <= p_observed_at - INTERVAL '24 hours'
         ) OR (
             attempt.consumed_at IS NULL
             AND attempt.completed_at IS NULL
             AND attempt.failed_at IS NULL
             AND attempt.expires_at <= p_observed_at - INTERVAL '24 hours'
         )
         ORDER BY CASE
             WHEN attempt.completed_at IS NOT NULL THEN attempt.completed_at
             WHEN attempt.failed_at IS NOT NULL THEN attempt.failed_at
             WHEN attempt.consumed_at IS NOT NULL THEN attempt.consumed_at
             ELSE attempt.expires_at
         END,
         attempt.authorization_attempt_id
         LIMIT p_max_rows
         FOR UPDATE SKIP LOCKED
    ), deleted AS (
        DELETE FROM gmi.oidc_authorization_attempts AS attempt
         USING candidates
         WHERE attempt.authorization_attempt_id
             = candidates.authorization_attempt_id
         RETURNING 1
    )
    SELECT count(*)::integer INTO removed FROM deleted;
    RETURN QUERY SELECT removed;
END;
$g16j_cleanup$;
REVOKE EXECUTE ON FUNCTION gmi.cleanup_oidc_authorization_attempts(
    timestamptz, integer
) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.cleanup_oidc_authorization_attempts(
    timestamptz, integer
) TO gmi_auth_runtime;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
DO $g16j_upgrade_final_state$
DECLARE
    table_names text[];
    owned_rls_table_count integer;
    policy_names text[];
    function_names text[];
BEGIN
    SELECT pg_catalog.array_agg(relation.relname ORDER BY relation.relname),
           count(*) FILTER (
               WHERE pg_catalog.pg_get_userbyid(relation.relowner)
                   = 'gmi_schema_owner'
                 AND relation.relrowsecurity
                 AND relation.relforcerowsecurity
           )
      INTO table_names, owned_rls_table_count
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
     WHERE namespace.nspname = 'gmi';
    IF table_names IS DISTINCT FROM ARRAY[
           'application_sessions',
           'external_identities',
           'oidc_authorization_attempts',
           'security_audit_events',
           'users'
       ]::text[]
       OR owned_rls_table_count <> 5
       OR pg_catalog.cardinality(policy_names) <> 14
       OR function_names IS DISTINCT FROM ARRAY[
           'cleanup_oidc_authorization_attempts',
           'consume_oidc_authorization_attempt',
           'create_oidc_authorization_attempt',
           'preauth_resolve_application_session',
           'preauth_resolve_external_identity',
           'record_oidc_authorization_attempt_failure'
       ]::text[] THEN
        RAISE EXCEPTION 'g16j final-state verification failed';
    END IF;
END;
$g16j_upgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Remove AuthDB-1 only when both new tables are empty."""

    _execute(
        """
DO $g16j_downgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    table_names text[];
    policy_count integer;
    function_count integer;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16j downgrade requires the session role';
    END IF;
    SELECT count(*), min(version_num)
      INTO version_row_count, version_value
      FROM public.gmi_alembic_version;
    SELECT pg_catalog.array_agg(relation.relname ORDER BY relation.relname)
      INTO table_names
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relkind IN ('r', 'p');
    SELECT count(*)
      INTO policy_count
      FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*)
      INTO function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi';
    IF version_row_count <> 1
       OR version_value <> 'g16j0005'
       OR table_names IS DISTINCT FROM ARRAY[
           'application_sessions',
           'external_identities',
           'oidc_authorization_attempts',
           'security_audit_events',
           'users'
       ]::text[]
       OR policy_count <> 14
       OR function_count <> 6
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16j downgrade precondition failed';
    END IF;
END;
$g16j_downgrade_preconditions$;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
LOCK TABLE gmi.oidc_authorization_attempts IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;
"""
    )
    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
DO $g16j_empty_guard$
DECLARE
    attempt_present boolean;
    audit_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.oidc_authorization_attempts
    ) INTO attempt_present;
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events
    ) INTO audit_present;
    IF attempt_present OR audit_present THEN
        RAISE EXCEPTION 'g16j downgrade requires empty auth tables';
    END IF;
END;
$g16j_empty_guard$;

REVOKE EXECUTE ON FUNCTION gmi.create_oidc_authorization_attempt(
    uuid, bytea, text, text, text, bytea, bytea, bytea, text, text,
    timestamptz, timestamptz, uuid, uuid, uuid
) FROM gmi_auth_runtime;
REVOKE EXECUTE ON FUNCTION gmi.consume_oidc_authorization_attempt(
    bytea, bytea, timestamptz, uuid, uuid
) FROM gmi_auth_runtime;
REVOKE EXECUTE ON FUNCTION gmi.record_oidc_authorization_attempt_failure(
    uuid, text, timestamptz, uuid, uuid
) FROM gmi_auth_runtime;
REVOKE EXECUTE ON FUNCTION gmi.cleanup_oidc_authorization_attempts(
    timestamptz, integer
) FROM gmi_auth_runtime;

DROP FUNCTION gmi.create_oidc_authorization_attempt(
    uuid, bytea, text, text, text, bytea, bytea, bytea, text, text,
    timestamptz, timestamptz, uuid, uuid, uuid
) RESTRICT;
DROP FUNCTION gmi.consume_oidc_authorization_attempt(
    bytea, bytea, timestamptz, uuid, uuid
) RESTRICT;
DROP FUNCTION gmi.record_oidc_authorization_attempt_failure(
    uuid, text, timestamptz, uuid, uuid
) RESTRICT;
DROP FUNCTION gmi.cleanup_oidc_authorization_attempts(
    timestamptz, integer
) RESTRICT;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
REVOKE SELECT (
    authorization_attempt_id, handle_digest, provider_issuer, client_identity,
    intent, state_digest, nonce_digest, sealed_pkce_verifier, sealing_key_id,
    return_destination, created_at, expires_at, consumed_at, completed_at,
    failed_at, failure_category, correlation_id
) ON TABLE gmi.oidc_authorization_attempts FROM gmi_auth_function_owner;
REVOKE INSERT (
    authorization_attempt_id, handle_digest, provider_issuer, client_identity,
    intent, state_digest, nonce_digest, sealed_pkce_verifier, sealing_key_id,
    return_destination, created_at, expires_at, correlation_id
) ON TABLE gmi.oidc_authorization_attempts FROM gmi_auth_function_owner;
REVOKE UPDATE (
    consumed_at, failed_at, failure_category
) ON TABLE gmi.oidc_authorization_attempts FROM gmi_auth_function_owner;
REVOKE DELETE ON TABLE
    gmi.oidc_authorization_attempts FROM gmi_auth_function_owner;
REVOKE SELECT (
    security_audit_event_id, occurred_at, event_name, outcome, reason_code,
    authorization_attempt_id, provider_alias, intent, correlation_id
) ON TABLE gmi.security_audit_events FROM gmi_auth_function_owner;
REVOKE INSERT (
    security_audit_event_id, occurred_at, event_name, outcome, reason_code,
    authorization_attempt_id, provider_alias, intent, correlation_id
) ON TABLE gmi.security_audit_events FROM gmi_auth_function_owner;
DROP POLICY rls_oidc_authorization_attempts_auth_function_select
    ON gmi.oidc_authorization_attempts;
DROP POLICY rls_oidc_authorization_attempts_auth_function_insert
    ON gmi.oidc_authorization_attempts;
DROP POLICY rls_oidc_authorization_attempts_auth_function_update
    ON gmi.oidc_authorization_attempts;
DROP POLICY rls_oidc_authorization_attempts_auth_function_delete
    ON gmi.oidc_authorization_attempts;
DROP POLICY rls_security_audit_events_auth_function_select
    ON gmi.security_audit_events;
DROP POLICY rls_security_audit_events_auth_function_insert
    ON gmi.security_audit_events;
DROP TABLE gmi.security_audit_events RESTRICT;
DROP TABLE gmi.oidc_authorization_attempts RESTRICT;
REVOKE USAGE ON SCHEMA gmi FROM gmi_auth_runtime;
REVOKE USAGE, CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;
"""
    )
    _execute(
        """
DO $g16j_downgrade_final_state$
DECLARE
    table_names text[];
    policy_count integer;
    function_names text[];
BEGIN
    SELECT pg_catalog.array_agg(relation.relname ORDER BY relation.relname)
      INTO table_names
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relkind IN ('r', 'p');
    SELECT count(*)
      INTO policy_count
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
     WHERE namespace.nspname = 'gmi';
    IF table_names IS DISTINCT FROM ARRAY[
           'application_sessions', 'external_identities', 'users'
       ]::text[]
       OR policy_count <> 8
       OR function_names IS DISTINCT FROM ARRAY[
           'preauth_resolve_application_session',
           'preauth_resolve_external_identity'
       ]::text[] THEN
        RAISE EXCEPTION 'g16j downgrade final-state verification failed';
    END IF;
END;
$g16j_downgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")

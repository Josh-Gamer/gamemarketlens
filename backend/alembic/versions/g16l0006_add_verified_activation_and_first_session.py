"""add verified activation and first application session

Revision ID: g16l0006
Revises: g16j0005
"""

from collections.abc import Sequence

from alembic import op

revision: str = "g16l0006"
down_revision: str | Sequence[str] | None = "g16j0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _execute(statement: str) -> None:
    op.execute(statement)


def upgrade() -> None:
    """Install the exact uncomposed AuthDB-2A database boundary."""

    _execute(
        """
DO $g16l_upgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    stable_role_count integer;
    safe_stable_role_count integer;
    capability_membership_count integer;
    login_membership_count integer;
    current_table_names text[];
    current_policy_names text[];
    current_function_names text[];
    column_count integer;
    index_count integer;
    invalid_rls_table_present boolean;
    auth_runtime_table_privilege boolean;
    new_object_count integer;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16l migration requires the session role';
    END IF;

    SELECT count(*), min(version_num)
      INTO version_row_count, version_value
      FROM public.gmi_alembic_version;
    IF version_row_count <> 1 OR version_value <> 'g16j0005' THEN
        RAISE EXCEPTION 'g16l revision precondition failed';
    END IF;

    SELECT count(*), count(*) FILTER (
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
        RAISE EXCEPTION 'g16l capability-role precondition failed';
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
        RAISE EXCEPTION 'g16l capability-membership precondition failed';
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
           (granted.rolname IN (
               'gmi_authenticated_runtime', 'gmi_preauth_runtime',
               'gmi_operator_runtime', 'gmi_auth_runtime'
           ) AND membership.inherit_option
              AND NOT membership.set_option
              AND NOT membership.admin_option)
           OR (granted.rolname = 'gmi_schema_owner'
               AND member.rolname = session_user
               AND NOT membership.inherit_option
               AND membership.set_option
               AND NOT membership.admin_option)
       );
    IF login_membership_count <> 5
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16l environment-role precondition failed';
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
    SELECT count(*)
      INTO column_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relkind IN ('r', 'p')
       AND attribute.attnum > 0
       AND NOT attribute.attisdropped;
    SELECT count(*)
      INTO index_count
      FROM pg_catalog.pg_index AS index_entry
      JOIN pg_catalog.pg_class AS relation ON relation.oid = index_entry.indrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';

    IF current_table_names IS DISTINCT FROM ARRAY[
           'application_sessions',
           'external_identities',
           'oidc_authorization_attempts',
           'security_audit_events',
           'users'
       ]::text[]
       OR column_count <> 51
       OR index_count <> 24
       OR pg_catalog.cardinality(current_policy_names) <> 14
       OR current_function_names IS DISTINCT FROM ARRAY[
           'cleanup_oidc_authorization_attempts',
           'consume_oidc_authorization_attempt',
           'create_oidc_authorization_attempt',
           'preauth_resolve_application_session',
           'preauth_resolve_external_identity',
           'record_oidc_authorization_attempt_failure'
       ]::text[] THEN
        RAISE EXCEPTION 'g16l current-catalog precondition failed';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM pg_catalog.pg_class AS relation
          JOIN pg_catalog.pg_namespace AS namespace
            ON namespace.oid = relation.relnamespace
         WHERE namespace.nspname = 'gmi'
           AND relation.relkind IN ('r', 'p')
           AND (pg_catalog.pg_get_userbyid(relation.relowner)
                    <> 'gmi_schema_owner'
                OR NOT relation.relrowsecurity
                OR NOT relation.relforcerowsecurity)
    ) INTO invalid_rls_table_present;
    IF invalid_rls_table_present
       OR NOT EXISTS (
           SELECT 1
             FROM pg_catalog.pg_namespace AS namespace
            WHERE namespace.nspname = 'gmi'
              AND pg_catalog.pg_get_userbyid(namespace.nspowner)
                  = 'gmi_schema_owner'
       )
       OR NOT pg_catalog.has_schema_privilege(
           'gmi_auth_runtime', 'gmi', 'USAGE'
       )
       OR pg_catalog.has_schema_privilege(
           'gmi_auth_runtime', 'gmi', 'CREATE'
       ) THEN
        RAISE EXCEPTION 'g16l ownership or RLS precondition failed';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM pg_catalog.pg_class AS relation
          JOIN pg_catalog.pg_namespace AS namespace
            ON namespace.oid = relation.relnamespace
         WHERE namespace.nspname = 'gmi'
           AND relation.relkind IN ('r', 'p')
           AND pg_catalog.has_any_column_privilege(
               'gmi_auth_runtime', relation.oid, 'SELECT, INSERT, UPDATE, REFERENCES'
           )
    ) INTO auth_runtime_table_privilege;
    IF auth_runtime_table_privilege THEN
        RAISE EXCEPTION 'g16l auth-runtime privilege precondition failed';
    END IF;

    SELECT count(*)
      INTO new_object_count
      FROM (
          SELECT relation.oid
            FROM pg_catalog.pg_class AS relation
            JOIN pg_catalog.pg_namespace AS namespace
              ON namespace.oid = relation.relnamespace
           WHERE namespace.nspname = 'gmi'
             AND relation.relname IN (
                 'authentication_control_state',
                 'uq_external_identities_user_id',
                 'uq_external_identities_normalized_email',
                 'ix_security_audit_events_subject_user',
                 'ix_security_audit_events_external_identity',
                 'ix_security_audit_events_application_session'
             )
          UNION ALL
          SELECT proc.oid
            FROM pg_catalog.pg_proc AS proc
            JOIN pg_catalog.pg_namespace AS namespace
              ON namespace.oid = proc.pronamespace
           WHERE namespace.nspname = 'gmi'
             AND proc.proname = 'activate_verified_self_registered_account'
      ) AS new_objects;
    IF new_object_count <> 0 THEN
        RAISE EXCEPTION 'g16l new-object absence precondition failed';
    END IF;
END;
$g16l_upgrade_preconditions$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.external_identities IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.oidc_authorization_attempts IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;

DO $g16l_locked_preconditions$
DECLARE
    invalid_identity_present boolean;
    duplicate_user_present boolean;
    duplicate_email_present boolean;
    completed_attempt_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.oidc_authorization_attempts
         WHERE completed_at IS NOT NULL
    ) INTO completed_attempt_present;
    SELECT EXISTS (
        SELECT 1 FROM gmi.external_identities
         GROUP BY user_id HAVING count(*) > 1
    ) INTO duplicate_user_present;
    SELECT EXISTS (
        SELECT 1 FROM gmi.external_identities
         WHERE normalized_email IS NOT NULL
         GROUP BY normalized_email HAVING count(*) > 1
    ) INTO duplicate_email_present;
    SELECT EXISTS (
        SELECT 1
          FROM gmi.external_identities
         WHERE issuer <> btrim(issuer)
            OR octet_length(issuer) NOT BETWEEN 1 AND 2048
            OR issuer ~ '[[:cntrl:]]'
            OR subject <> btrim(subject)
            OR octet_length(subject) NOT BETWEEN 1 AND 512
            OR subject ~ '[[:cntrl:]]'
            OR (normalized_email IS NOT NULL AND NOT (
                normalized_email = btrim(normalized_email)
                AND octet_length(normalized_email) BETWEEN 3 AND 320
                AND normalized_email !~ '[[:cntrl:]]'
                AND normalized_email ~ '^[^@]+@[a-z0-9.-]+$'
                AND length(normalized_email)
                    - length(replace(normalized_email, '@', '')) = 1
                AND split_part(normalized_email, '@', 2) !~ '^\\.'
                AND split_part(normalized_email, '@', 2) !~ '\\.$'
                AND split_part(normalized_email, '@', 2) !~ '\\.\\.'
            ))
    ) INTO invalid_identity_present;
    IF completed_attempt_present
       OR duplicate_user_present
       OR duplicate_email_present
       OR invalid_identity_present THEN
        RAISE EXCEPTION 'g16l locked data precondition failed';
    END IF;
END;
$g16l_locked_preconditions$;

CREATE TABLE gmi.authentication_control_state (
    singleton_id smallint NOT NULL,
    registration_enabled boolean NOT NULL,
    version bigint NOT NULL,
    created_at timestamptz NOT NULL,
    changed_at timestamptz NOT NULL,
    changed_by uuid,
    change_reason text,
    CONSTRAINT pk_authentication_control_state PRIMARY KEY (singleton_id),
    CONSTRAINT ck_authentication_control_state_singleton
        CHECK (singleton_id = 1),
    CONSTRAINT ck_authentication_control_state_version CHECK (version >= 1),
    CONSTRAINT ck_authentication_control_state_time CHECK (
        isfinite(created_at) AND isfinite(changed_at)
        AND changed_at >= created_at
    ),
    CONSTRAINT ck_authentication_control_state_change CHECK (
        (version = 1 AND changed_by IS NULL AND change_reason IS NULL
            AND created_at = changed_at)
        OR (version > 1 AND changed_by IS NOT NULL
            AND change_reason IS NOT NULL
            AND change_reason = btrim(change_reason)
            AND octet_length(change_reason) BETWEEN 1 AND 120
            AND change_reason !~ '[[:cntrl:]]')
    )
);
INSERT INTO gmi.authentication_control_state (
    singleton_id, registration_enabled, version, created_at, changed_at,
    changed_by, change_reason
) SELECT 1, true, 1, transaction_timestamp(), transaction_timestamp(), NULL, NULL;

ALTER TABLE gmi.external_identities
    ADD CONSTRAINT uq_external_identities_user_id UNIQUE (user_id),
    ADD CONSTRAINT uq_external_identities_normalized_email
        UNIQUE NULLS DISTINCT (normalized_email),
    ADD CONSTRAINT ck_external_identities_issuer_auth_lexical CHECK (
        issuer = btrim(issuer)
        AND octet_length(issuer) BETWEEN 1 AND 2048
        AND issuer !~ '[[:cntrl:]]'
    ),
    ADD CONSTRAINT ck_external_identities_subject_auth_lexical CHECK (
        subject = btrim(subject)
        AND octet_length(subject) BETWEEN 1 AND 512
        AND subject !~ '[[:cntrl:]]'
    ),
    ADD CONSTRAINT ck_external_identities_normalized_email_auth_lexical CHECK (
        normalized_email IS NULL OR (
            normalized_email = btrim(normalized_email)
            AND octet_length(normalized_email) BETWEEN 3 AND 320
            AND normalized_email !~ '[[:cntrl:]]'
            AND normalized_email ~ '^[^@]+@[a-z0-9.-]+$'
            AND length(normalized_email)
                - length(replace(normalized_email, '@', '')) = 1
            AND split_part(normalized_email, '@', 2) !~ '^\\.'
            AND split_part(normalized_email, '@', 2) !~ '\\.$'
            AND split_part(normalized_email, '@', 2) !~ '\\.\\.'
        )
    );

ALTER TABLE gmi.oidc_authorization_attempts
    ADD COLUMN activation_user_id uuid,
    ADD COLUMN activation_external_identity_id uuid,
    ADD COLUMN activation_session_id uuid,
    ADD COLUMN activation_replay_digest bytea;
ALTER TABLE gmi.oidc_authorization_attempts
    DROP CONSTRAINT ck_oidc_authorization_attempts_failure_category,
    ADD CONSTRAINT ck_oidc_authorization_attempts_failure_category CHECK (
        failure_category IS NULL OR failure_category IN (
            'expired', 'state_mismatch', 'callback_rejected',
            'provider_unavailable', 'provider_rejected',
            'token_validation_failed', 'sealed_verifier_unavailable',
            'registration_paused', 'activation_intent_rejected',
            'identity_conflict', 'normalized_email_conflict',
            'account_unavailable', 'session_issuance_conflict'
        )
    ),
    ADD CONSTRAINT ck_oidc_authorization_attempts_activation_replay_digest_32
        CHECK (activation_replay_digest IS NULL
            OR octet_length(activation_replay_digest) = 32),
    ADD CONSTRAINT ck_oidc_authorization_attempts_activation_linkage CHECK (
        (completed_at IS NOT NULL
            AND activation_user_id IS NOT NULL
            AND activation_external_identity_id IS NOT NULL
            AND activation_session_id IS NOT NULL
            AND activation_replay_digest IS NOT NULL)
        OR (failure_category IN (
                'registration_paused', 'activation_intent_rejected',
                'identity_conflict', 'normalized_email_conflict',
                'account_unavailable', 'session_issuance_conflict'
            ) AND completed_at IS NULL
            AND activation_user_id IS NULL
            AND activation_external_identity_id IS NULL
            AND activation_session_id IS NULL
            AND activation_replay_digest IS NOT NULL)
        OR (completed_at IS NULL
            AND (failure_category IS NULL OR failure_category NOT IN (
                'registration_paused', 'activation_intent_rejected',
                'identity_conflict', 'normalized_email_conflict',
                'account_unavailable', 'session_issuance_conflict'
            ))
            AND activation_user_id IS NULL
            AND activation_external_identity_id IS NULL
            AND activation_session_id IS NULL
            AND activation_replay_digest IS NULL)
    );

ALTER TABLE gmi.security_audit_events
    ADD COLUMN subject_user_id uuid,
    ADD COLUMN external_identity_id uuid,
    ADD COLUMN application_session_id uuid;
ALTER TABLE gmi.security_audit_events
    DROP CONSTRAINT ck_security_audit_events_name,
    DROP CONSTRAINT ck_security_audit_events_outcome,
    DROP CONSTRAINT ck_security_audit_events_reason,
    DROP CONSTRAINT ck_security_audit_events_intent,
    DROP CONSTRAINT ck_security_audit_events_attempt,
    ADD CONSTRAINT ck_security_audit_events_name CHECK (event_name IN (
        'oidc_authorization_started', 'self_registration_started',
        'oidc_authorization_consumed', 'oidc_callback_failed',
        'self_registration_completed', 'account_activated',
        'session_issued', 'self_registration_failed'
    )),
    ADD CONSTRAINT ck_security_audit_events_outcome CHECK (
        outcome IN ('started', 'consumed', 'rejected', 'unavailable', 'succeeded')
    ),
    ADD CONSTRAINT ck_security_audit_events_reason CHECK (
        (event_name IN ('oidc_authorization_started', 'self_registration_started')
            AND outcome = 'started' AND reason_code IS NULL)
        OR (event_name = 'oidc_authorization_consumed'
            AND outcome = 'consumed' AND reason_code IS NULL)
        OR (event_name = 'oidc_callback_failed' AND outcome = 'rejected'
            AND reason_code IN ('expired', 'state_mismatch',
                'callback_rejected', 'provider_rejected',
                'token_validation_failed'))
        OR (event_name = 'oidc_callback_failed' AND outcome = 'unavailable'
            AND reason_code IN ('provider_unavailable',
                'sealed_verifier_unavailable'))
        OR (event_name IN ('self_registration_completed',
                'account_activated', 'session_issued')
            AND outcome = 'succeeded' AND reason_code IS NULL)
        OR (event_name = 'self_registration_failed' AND outcome = 'rejected'
            AND reason_code IN ('registration_paused',
                'activation_intent_rejected', 'identity_conflict',
                'normalized_email_conflict', 'account_unavailable',
                'session_issuance_conflict'))
    ),
    ADD CONSTRAINT ck_security_audit_events_intent CHECK (
        (intent IS NULL OR intent IN ('sign_in', 'sign_up', 'operator_step_up'))
        AND (event_name NOT IN ('oidc_authorization_started',
            'self_registration_started', 'oidc_authorization_consumed')
            OR intent IS NOT NULL)
        AND (event_name <> 'self_registration_started' OR intent = 'sign_up')
        AND (event_name NOT IN ('self_registration_completed',
            'account_activated', 'session_issued', 'self_registration_failed')
            OR intent = 'sign_up')
    ),
    ADD CONSTRAINT ck_security_audit_events_attempt CHECK (
        (event_name NOT IN ('oidc_authorization_started',
            'self_registration_started', 'oidc_authorization_consumed')
            OR authorization_attempt_id IS NOT NULL)
        AND (event_name <> 'oidc_callback_failed'
            OR authorization_attempt_id IS NOT NULL
            OR reason_code = 'callback_rejected')
        AND (event_name NOT IN ('self_registration_completed',
            'account_activated', 'session_issued', 'self_registration_failed')
            OR authorization_attempt_id IS NOT NULL)
    ),
    ADD CONSTRAINT ck_security_audit_events_subject_links CHECK (
        (event_name = 'self_registration_completed'
            AND subject_user_id IS NOT NULL
            AND external_identity_id IS NOT NULL
            AND application_session_id IS NOT NULL)
        OR (event_name = 'account_activated'
            AND subject_user_id IS NOT NULL
            AND external_identity_id IS NOT NULL
            AND application_session_id IS NULL)
        OR (event_name = 'session_issued'
            AND subject_user_id IS NOT NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NOT NULL)
        OR (event_name = 'self_registration_failed'
            AND subject_user_id IS NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NULL)
        OR (event_name NOT IN ('self_registration_completed',
            'account_activated', 'session_issued', 'self_registration_failed')
            AND subject_user_id IS NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NULL)
    );
CREATE INDEX ix_security_audit_events_subject_user
    ON gmi.security_audit_events (
        subject_user_id, occurred_at, security_audit_event_id
    ) WHERE subject_user_id IS NOT NULL;
CREATE INDEX ix_security_audit_events_external_identity
    ON gmi.security_audit_events (
        external_identity_id, occurred_at, security_audit_event_id
    ) WHERE external_identity_id IS NOT NULL;
CREATE INDEX ix_security_audit_events_application_session
    ON gmi.security_audit_events (
        application_session_id, occurred_at, security_audit_event_id
    ) WHERE application_session_id IS NOT NULL;

REVOKE ALL PRIVILEGES ON TABLE gmi.authentication_control_state
FROM PUBLIC, gmi_authenticated_runtime, gmi_preauth_runtime,
    gmi_preauth_function_owner, gmi_operator_runtime,
    gmi_operator_function_owner, gmi_auth_runtime, gmi_auth_function_owner;

GRANT SELECT (
    activation_user_id, activation_external_identity_id,
    activation_session_id, activation_replay_digest
) ON TABLE gmi.oidc_authorization_attempts TO gmi_auth_function_owner;
GRANT UPDATE (
    completed_at, activation_user_id, activation_external_identity_id,
    activation_session_id, activation_replay_digest
) ON TABLE gmi.oidc_authorization_attempts TO gmi_auth_function_owner;
GRANT SELECT (
    subject_user_id, external_identity_id, application_session_id
) ON TABLE gmi.security_audit_events TO gmi_auth_function_owner;
GRANT INSERT (
    subject_user_id, external_identity_id, application_session_id
) ON TABLE gmi.security_audit_events TO gmi_auth_function_owner;
GRANT SELECT (
    user_id, role, status, created_at, updated_at, deleted_at
) ON TABLE gmi.users TO gmi_auth_function_owner;
GRANT INSERT (
    user_id, role, status, created_at, updated_at, deleted_at
) ON TABLE gmi.users TO gmi_auth_function_owner;
GRANT UPDATE (updated_at) ON TABLE gmi.users TO gmi_auth_function_owner;
GRANT SELECT (
    external_identity_id, user_id, issuer, subject, normalized_email,
    email_verified, created_at, last_seen_at
) ON TABLE gmi.external_identities TO gmi_auth_function_owner;
GRANT INSERT (
    external_identity_id, user_id, issuer, subject, normalized_email,
    email_verified, created_at, last_seen_at
) ON TABLE gmi.external_identities TO gmi_auth_function_owner;
GRANT UPDATE (last_seen_at)
    ON TABLE gmi.external_identities TO gmi_auth_function_owner;
GRANT SELECT (
    session_id, user_id, session_token_hash, created_at, last_seen_at,
    idle_expires_at, absolute_expires_at, revoked_at, revocation_reason,
    rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions TO gmi_auth_function_owner;
GRANT INSERT (
    session_id, user_id, session_token_hash, created_at, last_seen_at,
    idle_expires_at, absolute_expires_at, revoked_at, revocation_reason,
    rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions TO gmi_auth_function_owner;
GRANT UPDATE (last_seen_at)
    ON TABLE gmi.application_sessions TO gmi_auth_function_owner;
GRANT SELECT (
    singleton_id, registration_enabled, version, created_at, changed_at,
    changed_by, change_reason
) ON TABLE gmi.authentication_control_state TO gmi_auth_function_owner;
GRANT UPDATE (version)
    ON TABLE gmi.authentication_control_state TO gmi_auth_function_owner;

ALTER TABLE gmi.authentication_control_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.authentication_control_state FORCE ROW LEVEL SECURITY;

CREATE POLICY rls_users_auth_function_select
ON gmi.users AS PERMISSIVE FOR SELECT TO gmi_auth_function_owner USING (true);
CREATE POLICY rls_users_auth_function_insert
ON gmi.users AS PERMISSIVE FOR INSERT TO gmi_auth_function_owner
WITH CHECK (true);
CREATE POLICY rls_users_auth_function_update
ON gmi.users AS PERMISSIVE FOR UPDATE TO gmi_auth_function_owner
USING (true) WITH CHECK (true);
CREATE POLICY rls_external_identities_auth_function_select
ON gmi.external_identities AS PERMISSIVE FOR SELECT TO gmi_auth_function_owner
USING (true);
CREATE POLICY rls_external_identities_auth_function_insert
ON gmi.external_identities AS PERMISSIVE FOR INSERT TO gmi_auth_function_owner
WITH CHECK (true);
CREATE POLICY rls_external_identities_auth_function_update
ON gmi.external_identities AS PERMISSIVE FOR UPDATE TO gmi_auth_function_owner
USING (true) WITH CHECK (true);
CREATE POLICY rls_application_sessions_auth_function_select
ON gmi.application_sessions AS PERMISSIVE FOR SELECT TO gmi_auth_function_owner
USING (true);
CREATE POLICY rls_application_sessions_auth_function_insert
ON gmi.application_sessions AS PERMISSIVE FOR INSERT TO gmi_auth_function_owner
WITH CHECK (true);
CREATE POLICY rls_application_sessions_auth_function_update
ON gmi.application_sessions AS PERMISSIVE FOR UPDATE TO gmi_auth_function_owner
USING (true) WITH CHECK (true);
CREATE POLICY rls_authentication_control_state_auth_function_select
ON gmi.authentication_control_state AS PERMISSIVE
FOR SELECT TO gmi_auth_function_owner USING (true);
CREATE POLICY rls_authentication_control_state_auth_function_update
ON gmi.authentication_control_state AS PERMISSIVE
FOR UPDATE TO gmi_auth_function_owner USING (true) WITH CHECK (true);
"""
    )

    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
CREATE FUNCTION gmi.activate_verified_self_registered_account(
    p_authorization_attempt_id uuid,
    p_provider_subject text,
    p_normalized_email text,
    p_identity_lock_key bigint,
    p_email_lock_key bigint,
    p_session_lock_key bigint,
    p_user_id uuid,
    p_external_identity_id uuid,
    p_session_id uuid,
    p_session_token_hash bytea,
    p_activation_replay_digest bytea,
    p_safe_client_metadata jsonb,
    p_observed_at timestamptz,
    p_self_registration_completed_event_id uuid,
    p_account_activated_event_id uuid,
    p_session_issued_event_id uuid,
    p_self_registration_failed_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    authorization_attempt_id uuid,
    user_id uuid,
    external_identity_id uuid,
    session_id uuid,
    activated_at timestamptz,
    session_created_at timestamptz,
    idle_expires_at timestamptz,
    absolute_expires_at timestamptz,
    replayed boolean
)
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16l_activate$
DECLARE
    attempt gmi.oidc_authorization_attempts%ROWTYPE;
    control_state gmi.authentication_control_state%ROWTYPE;
    subject_identity gmi.external_identities%ROWTYPE;
    email_identity gmi.external_identities%ROWTYPE;
    subject_user gmi.users%ROWTYPE;
    linked_session gmi.application_sessions%ROWTYPE;
    local_failure_reason text;
    event_lock_key bigint;
    matching_row_count integer;
    terminal_audit_count integer;
    session_collision_count integer;
    proposed_user_present boolean;
    proposed_identity_present boolean;
    audit_id_collision boolean;
BEGIN
    SELECT candidate.*
      INTO attempt
      FROM gmi.oidc_authorization_attempts AS candidate
     WHERE candidate.authorization_attempt_id = p_authorization_attempt_id
     FOR UPDATE;

    IF octet_length(p_provider_subject) NOT BETWEEN 1 AND 512
       OR p_provider_subject <> btrim(p_provider_subject)
       OR p_provider_subject ~ '[[:cntrl:]]'
       OR octet_length(p_normalized_email) NOT BETWEEN 3 AND 320
       OR p_normalized_email <> btrim(p_normalized_email)
       OR p_normalized_email ~ '[[:cntrl:]]'
       OR p_normalized_email !~ '^[^@]+@[a-z0-9.-]+$'
       OR length(p_normalized_email)
            - length(replace(p_normalized_email, '@', '')) <> 1
       OR split_part(p_normalized_email, '@', 2) ~ '^\\.'
       OR split_part(p_normalized_email, '@', 2) ~ '\\.$'
       OR split_part(p_normalized_email, '@', 2) ~ '\\.\\.'
       OR octet_length(p_session_token_hash) <> 32
       OR octet_length(p_activation_replay_digest) <> 32
       OR NOT isfinite(p_observed_at)
       OR pg_catalog.jsonb_typeof(p_safe_client_metadata) <> 'object'
       OR octet_length(p_safe_client_metadata::text) > 512
       OR NOT (p_safe_client_metadata ? 'client_kind')
       OR p_safe_client_metadata ->> 'client_kind' <> 'browser'
       OR (p_safe_client_metadata ? 'browser_family'
           AND p_safe_client_metadata ->> 'browser_family' NOT IN (
               'chrome', 'edge', 'firefox', 'safari', 'other'
           ))
       OR (p_safe_client_metadata ? 'operating_system_family'
           AND p_safe_client_metadata ->> 'operating_system_family' NOT IN (
               'windows', 'macos', 'linux', 'ios', 'android', 'other'
           ))
       OR EXISTS (
           SELECT 1
             FROM pg_catalog.jsonb_each(p_safe_client_metadata) AS metadata
            WHERE metadata.key NOT IN (
                'client_kind', 'browser_family', 'operating_system_family'
            )
               OR pg_catalog.jsonb_typeof(metadata.value) <> 'string'
       ) THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    IF attempt.authorization_attempt_id IS NULL THEN
        RETURN QUERY SELECT
            'unavailable'::text,
            NULL::uuid, NULL::uuid, NULL::uuid, NULL::uuid,
            NULL::timestamptz, NULL::timestamptz,
            NULL::timestamptz, NULL::timestamptz, false;
        RETURN;
    END IF;

    IF attempt.completed_at IS NOT NULL THEN
        IF attempt.activation_replay_digest IS DISTINCT FROM
                p_activation_replay_digest
           OR attempt.activation_user_id IS DISTINCT FROM p_user_id
           OR attempt.activation_external_identity_id IS DISTINCT FROM
                p_external_identity_id
           OR attempt.activation_session_id IS DISTINCT FROM p_session_id
           OR attempt.completed_at <> p_observed_at THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
        END IF;
        SELECT count(*)
          INTO matching_row_count
          FROM gmi.users AS account
          JOIN gmi.external_identities AS identity
            ON identity.user_id = account.user_id
          JOIN gmi.application_sessions AS session_row
            ON session_row.user_id = account.user_id
         WHERE account.user_id = attempt.activation_user_id
           AND account.role = 'user'
           AND account.status = 'active'
           AND account.created_at = attempt.completed_at
           AND account.updated_at = attempt.completed_at
           AND account.deleted_at IS NULL
           AND identity.external_identity_id
                = attempt.activation_external_identity_id
           AND identity.issuer = attempt.provider_issuer
           AND identity.subject = p_provider_subject
           AND identity.normalized_email = p_normalized_email
           AND identity.email_verified
           AND identity.created_at = attempt.completed_at
           AND identity.last_seen_at = attempt.completed_at
           AND session_row.session_id = attempt.activation_session_id
           AND session_row.session_token_hash = p_session_token_hash
           AND session_row.created_at = attempt.completed_at
           AND session_row.last_seen_at = attempt.completed_at
           AND session_row.idle_expires_at
                = attempt.completed_at + INTERVAL '12 hours'
           AND session_row.absolute_expires_at
                = attempt.completed_at + INTERVAL '30 days'
           AND session_row.revoked_at IS NULL
           AND session_row.revocation_reason IS NULL
           AND session_row.rotation_counter = 0
           AND session_row.safe_client_metadata = p_safe_client_metadata;
        SELECT count(*)
          INTO terminal_audit_count
          FROM gmi.security_audit_events AS audit
         WHERE audit.authorization_attempt_id = p_authorization_attempt_id
           AND audit.event_name IN (
               'self_registration_completed', 'account_activated', 'session_issued'
           );
        IF matching_row_count <> 1
           OR terminal_audit_count <> 3
           OR NOT EXISTS (
               SELECT 1 FROM gmi.security_audit_events AS audit
                WHERE audit.security_audit_event_id
                        = p_self_registration_completed_event_id
                  AND audit.occurred_at = attempt.completed_at
                  AND audit.event_name = 'self_registration_completed'
                  AND audit.outcome = 'succeeded'
                  AND audit.reason_code IS NULL
                  AND audit.authorization_attempt_id = p_authorization_attempt_id
                  AND audit.provider_alias = 'auth0'
                  AND audit.intent = 'sign_up'
                  AND audit.correlation_id = p_correlation_id
                  AND audit.subject_user_id = p_user_id
                  AND audit.external_identity_id = p_external_identity_id
                  AND audit.application_session_id = p_session_id
           )
           OR NOT EXISTS (
               SELECT 1 FROM gmi.security_audit_events AS audit
                WHERE audit.security_audit_event_id = p_account_activated_event_id
                  AND audit.occurred_at = attempt.completed_at
                  AND audit.event_name = 'account_activated'
                  AND audit.outcome = 'succeeded'
                  AND audit.reason_code IS NULL
                  AND audit.authorization_attempt_id = p_authorization_attempt_id
                  AND audit.provider_alias = 'auth0'
                  AND audit.intent = 'sign_up'
                  AND audit.correlation_id = p_correlation_id
                  AND audit.subject_user_id = p_user_id
                  AND audit.external_identity_id = p_external_identity_id
                  AND audit.application_session_id IS NULL
           )
           OR NOT EXISTS (
               SELECT 1 FROM gmi.security_audit_events AS audit
                WHERE audit.security_audit_event_id = p_session_issued_event_id
                  AND audit.occurred_at = attempt.completed_at
                  AND audit.event_name = 'session_issued'
                  AND audit.outcome = 'succeeded'
                  AND audit.reason_code IS NULL
                  AND audit.authorization_attempt_id = p_authorization_attempt_id
                  AND audit.provider_alias = 'auth0'
                  AND audit.intent = 'sign_up'
                  AND audit.correlation_id = p_correlation_id
                  AND audit.subject_user_id = p_user_id
                  AND audit.external_identity_id IS NULL
                  AND audit.application_session_id = p_session_id
           ) THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
        END IF;
        SELECT session_row.*
          INTO linked_session
          FROM gmi.application_sessions AS session_row
         WHERE session_row.session_id = attempt.activation_session_id;
        RETURN QUERY SELECT
            'activated'::text,
            attempt.authorization_attempt_id,
            attempt.activation_user_id,
            attempt.activation_external_identity_id,
            attempt.activation_session_id,
            attempt.completed_at,
            linked_session.created_at,
            linked_session.idle_expires_at,
            linked_session.absolute_expires_at,
            true;
        RETURN;
    END IF;

    IF attempt.failed_at IS NOT NULL THEN
        IF attempt.failure_category IN (
               'registration_paused', 'activation_intent_rejected',
               'identity_conflict', 'normalized_email_conflict',
               'account_unavailable', 'session_issuance_conflict'
           ) THEN
            SELECT count(*)
              INTO terminal_audit_count
              FROM gmi.security_audit_events AS audit
             WHERE audit.authorization_attempt_id = p_authorization_attempt_id
               AND audit.event_name = 'self_registration_failed';
            IF attempt.activation_replay_digest IS DISTINCT FROM
                    p_activation_replay_digest
               OR attempt.activation_user_id IS NOT NULL
               OR attempt.activation_external_identity_id IS NOT NULL
               OR attempt.activation_session_id IS NOT NULL
               OR attempt.failed_at <> p_observed_at
               OR terminal_audit_count <> 1
               OR NOT EXISTS (
                   SELECT 1 FROM gmi.security_audit_events AS audit
                    WHERE audit.security_audit_event_id
                            = p_self_registration_failed_event_id
                      AND audit.occurred_at = attempt.failed_at
                      AND audit.event_name = 'self_registration_failed'
                      AND audit.outcome = 'rejected'
                      AND audit.reason_code = attempt.failure_category
                      AND audit.authorization_attempt_id
                            = p_authorization_attempt_id
                      AND audit.provider_alias = 'auth0'
                      AND audit.intent = 'sign_up'
                      AND audit.correlation_id = p_correlation_id
                      AND audit.subject_user_id IS NULL
                      AND audit.external_identity_id IS NULL
                      AND audit.application_session_id IS NULL
               ) THEN
                RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
            END IF;
            RETURN QUERY SELECT
                'unavailable'::text,
                NULL::uuid, NULL::uuid, NULL::uuid, NULL::uuid,
                NULL::timestamptz, NULL::timestamptz,
                NULL::timestamptz, NULL::timestamptz, true;
            RETURN;
        END IF;
        RETURN QUERY SELECT
            'unavailable'::text,
            NULL::uuid, NULL::uuid, NULL::uuid, NULL::uuid,
            NULL::timestamptz, NULL::timestamptz,
            NULL::timestamptz, NULL::timestamptz, false;
        RETURN;
    END IF;

    IF attempt.consumed_at IS NULL THEN
        RETURN QUERY SELECT
            'unavailable'::text,
            NULL::uuid, NULL::uuid, NULL::uuid, NULL::uuid,
            NULL::timestamptz, NULL::timestamptz,
            NULL::timestamptz, NULL::timestamptz, false;
        RETURN;
    END IF;
    IF p_observed_at < attempt.consumed_at
       OR p_observed_at > attempt.consumed_at + INTERVAL '10 minutes' THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    PERFORM pg_catalog.pg_advisory_xact_lock(1196247297, 1);
    SELECT control.*
      INTO control_state
      FROM gmi.authentication_control_state AS control
     WHERE control.singleton_id = 1
     FOR SHARE;
    IF control_state.singleton_id IS NULL OR control_state.version < 1 THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    PERFORM pg_catalog.pg_advisory_xact_lock(p_identity_lock_key);
    PERFORM pg_catalog.pg_advisory_xact_lock(p_email_lock_key);
    SELECT identity.*
      INTO subject_identity
      FROM gmi.external_identities AS identity
     WHERE identity.issuer = attempt.provider_issuer
       AND identity.subject = p_provider_subject
     FOR UPDATE;
    SELECT identity.*
      INTO email_identity
      FROM gmi.external_identities AS identity
     WHERE identity.normalized_email = p_normalized_email
       AND (subject_identity.external_identity_id IS NULL
            OR identity.external_identity_id
                <> subject_identity.external_identity_id)
     FOR UPDATE;
    PERFORM 1
      FROM gmi.external_identities AS identity
     WHERE identity.external_identity_id = p_external_identity_id
     FOR UPDATE;
    PERFORM 1
      FROM gmi.users AS account
     WHERE account.user_id IN (
         p_user_id, subject_identity.user_id, email_identity.user_id
     )
     ORDER BY account.user_id
     FOR UPDATE;

    PERFORM pg_catalog.pg_advisory_xact_lock(p_session_lock_key);
    PERFORM 1
      FROM gmi.application_sessions AS session_row
     WHERE session_row.session_id = p_session_id
        OR session_row.session_token_hash = p_session_token_hash
     ORDER BY session_row.session_id
     FOR UPDATE;

    FOR event_lock_key IN
        SELECT candidate.lock_key
          FROM unnest(ARRAY[
              ('x' || substring(replace(
                  p_self_registration_completed_event_id::text, '-', ''
              ) FROM 1 FOR 16))::bit(64)::bigint,
              ('x' || substring(replace(
                  p_account_activated_event_id::text, '-', ''
              ) FROM 1 FOR 16))::bit(64)::bigint,
              ('x' || substring(replace(
                  p_session_issued_event_id::text, '-', ''
              ) FROM 1 FOR 16))::bit(64)::bigint,
              ('x' || substring(replace(
                  p_self_registration_failed_event_id::text, '-', ''
              ) FROM 1 FOR 16))::bit(64)::bigint
          ]) AS candidate(lock_key)
         ORDER BY candidate.lock_key
    LOOP
        PERFORM pg_catalog.pg_advisory_xact_lock(event_lock_key);
    END LOOP;

    SELECT EXISTS (
        SELECT 1 FROM gmi.users AS account
         WHERE account.user_id = p_user_id
    ) INTO proposed_user_present;
    SELECT EXISTS (
        SELECT 1 FROM gmi.external_identities AS identity
         WHERE identity.external_identity_id = p_external_identity_id
    ) INTO proposed_identity_present;
    SELECT count(*)
      INTO session_collision_count
      FROM gmi.application_sessions AS session_row
     WHERE session_row.session_id = p_session_id
        OR session_row.session_token_hash = p_session_token_hash;
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id IN (
             p_self_registration_completed_event_id,
             p_account_activated_event_id,
             p_session_issued_event_id,
             p_self_registration_failed_event_id
         )
    ) INTO audit_id_collision;
    IF audit_id_collision
       OR pg_catalog.cardinality(ARRAY[
           p_self_registration_completed_event_id,
           p_account_activated_event_id,
           p_session_issued_event_id,
           p_self_registration_failed_event_id
       ]) <> (
           SELECT count(DISTINCT event_id)
             FROM unnest(ARRAY[
                 p_self_registration_completed_event_id,
                 p_account_activated_event_id,
                 p_session_issued_event_id,
                 p_self_registration_failed_event_id
             ]) AS event_ids(event_id)
       ) THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    IF NOT control_state.registration_enabled THEN
        local_failure_reason := 'registration_paused';
    ELSIF attempt.intent <> 'sign_up' THEN
        local_failure_reason := 'activation_intent_rejected';
    ELSIF subject_identity.external_identity_id IS NOT NULL THEN
        SELECT account.*
          INTO subject_user
          FROM gmi.users AS account
         WHERE account.user_id = subject_identity.user_id;
        local_failure_reason := CASE
            WHEN subject_user.status = 'active' THEN 'identity_conflict'
            ELSE 'account_unavailable'
        END;
    ELSIF email_identity.external_identity_id IS NOT NULL THEN
        local_failure_reason := 'normalized_email_conflict';
    ELSIF proposed_user_present OR proposed_identity_present THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    ELSIF session_collision_count > 0 THEN
        local_failure_reason := 'session_issuance_conflict';
    END IF;

    BEGIN
        IF local_failure_reason IS NOT NULL THEN
            UPDATE gmi.oidc_authorization_attempts
               SET failed_at = p_observed_at,
                   failure_category = local_failure_reason,
                   activation_replay_digest = p_activation_replay_digest
             WHERE oidc_authorization_attempts.authorization_attempt_id
                    = p_authorization_attempt_id;
            INSERT INTO gmi.security_audit_events (
                security_audit_event_id, occurred_at, event_name, outcome,
                reason_code, authorization_attempt_id, provider_alias, intent,
                correlation_id, subject_user_id, external_identity_id,
                application_session_id
            ) VALUES (
                p_self_registration_failed_event_id, p_observed_at,
                'self_registration_failed', 'rejected', local_failure_reason,
                p_authorization_attempt_id, 'auth0', 'sign_up', p_correlation_id,
                NULL, NULL, NULL
            );
            RETURN QUERY SELECT
                'unavailable'::text,
                NULL::uuid, NULL::uuid, NULL::uuid, NULL::uuid,
                NULL::timestamptz, NULL::timestamptz,
                NULL::timestamptz, NULL::timestamptz, false;
            RETURN;
        END IF;

        INSERT INTO gmi.users (
            user_id, role, status, created_at, updated_at, deleted_at
        ) VALUES (
            p_user_id, 'user', 'active', p_observed_at, p_observed_at, NULL
        );
        INSERT INTO gmi.external_identities (
            external_identity_id, user_id, issuer, subject, normalized_email,
            email_verified, created_at, last_seen_at
        ) VALUES (
            p_external_identity_id, p_user_id, attempt.provider_issuer,
            p_provider_subject, p_normalized_email, true,
            p_observed_at, p_observed_at
        );
        INSERT INTO gmi.application_sessions (
            session_id, user_id, session_token_hash, created_at, last_seen_at,
            idle_expires_at, absolute_expires_at, revoked_at,
            revocation_reason, rotation_counter, safe_client_metadata
        ) VALUES (
            p_session_id, p_user_id, p_session_token_hash,
            p_observed_at, p_observed_at,
            p_observed_at + INTERVAL '12 hours',
            p_observed_at + INTERVAL '30 days',
            NULL, NULL, 0, p_safe_client_metadata
        );
        UPDATE gmi.oidc_authorization_attempts
           SET completed_at = p_observed_at,
               activation_user_id = p_user_id,
               activation_external_identity_id = p_external_identity_id,
               activation_session_id = p_session_id,
               activation_replay_digest = p_activation_replay_digest
         WHERE oidc_authorization_attempts.authorization_attempt_id
                = p_authorization_attempt_id;
        INSERT INTO gmi.security_audit_events (
            security_audit_event_id, occurred_at, event_name, outcome,
            reason_code, authorization_attempt_id, provider_alias, intent,
            correlation_id, subject_user_id, external_identity_id,
            application_session_id
        ) VALUES
            (p_self_registration_completed_event_id, p_observed_at,
             'self_registration_completed', 'succeeded', NULL,
             p_authorization_attempt_id, 'auth0', 'sign_up', p_correlation_id,
             p_user_id, p_external_identity_id, p_session_id),
            (p_account_activated_event_id, p_observed_at,
             'account_activated', 'succeeded', NULL,
             p_authorization_attempt_id, 'auth0', 'sign_up', p_correlation_id,
             p_user_id, p_external_identity_id, NULL),
            (p_session_issued_event_id, p_observed_at,
             'session_issued', 'succeeded', NULL,
             p_authorization_attempt_id, 'auth0', 'sign_up', p_correlation_id,
             p_user_id, NULL, p_session_id);
    EXCEPTION WHEN unique_violation THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END;

    RETURN QUERY SELECT
        'activated'::text,
        p_authorization_attempt_id,
        p_user_id,
        p_external_identity_id,
        p_session_id,
        p_observed_at,
        p_observed_at,
        p_observed_at + INTERVAL '12 hours',
        p_observed_at + INTERVAL '30 days',
        false;
END;
$g16l_activate$;
REVOKE EXECUTE ON FUNCTION gmi.activate_verified_self_registered_account(
    uuid, text, text, bigint, bigint, bigint, uuid, uuid, uuid, bytea, bytea,
    jsonb, timestamptz, uuid, uuid, uuid, uuid, uuid
) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.activate_verified_self_registered_account(
    uuid, text, text, bigint, bigint, bigint, uuid, uuid, uuid, bytea, bytea,
    jsonb, timestamptz, uuid, uuid, uuid, uuid, uuid
) TO gmi_auth_runtime;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
DO $g16l_upgrade_final_state$
DECLARE
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    owned_rls_table_count integer;
    public_execute_count integer;
BEGIN
    SELECT count(*), count(*) FILTER (
        WHERE pg_catalog.pg_get_userbyid(relation.relowner) = 'gmi_schema_owner'
          AND relation.relrowsecurity AND relation.relforcerowsecurity
    ) INTO table_count, owned_rls_table_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p');
    SELECT count(*) INTO column_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p')
       AND attribute.attnum > 0 AND NOT attribute.attisdropped;
    SELECT count(*) INTO index_count
      FROM pg_catalog.pg_index AS index_entry
      JOIN pg_catalog.pg_class AS relation ON relation.oid = index_entry.indrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO policy_count
      FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO public_execute_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
      CROSS JOIN LATERAL pg_catalog.aclexplode(
          coalesce(
              proc.proacl,
              pg_catalog.acldefault('f', proc.proowner)
          )
      ) AS privilege
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'activate_verified_self_registered_account'
       AND pg_catalog.pg_get_function_identity_arguments(proc.oid) =
           'uuid, text, text, bigint, bigint, bigint, uuid, uuid, uuid, bytea, '
           || 'bytea, jsonb, timestamp with time zone, uuid, uuid, uuid, uuid, uuid'
       AND privilege.grantee = 0
       AND privilege.privilege_type = 'EXECUTE';
    IF table_count <> 6 OR owned_rls_table_count <> 6
       OR column_count <> 65 OR index_count <> 30
       OR policy_count <> 25 OR function_count <> 7
       OR public_execute_count <> 0
       OR NOT pg_catalog.has_function_privilege(
           'gmi_auth_runtime',
           'gmi.activate_verified_self_registered_account(uuid,text,text,bigint,bigint,bigint,uuid,uuid,uuid,bytea,bytea,jsonb,timestamptz,uuid,uuid,uuid,uuid,uuid)',
           'EXECUTE'
       ) THEN
        RAISE EXCEPTION 'g16l final-state verification failed';
    END IF;
END;
$g16l_upgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Remove AuthDB-2A only from the exact untouched migration seed state."""

    _execute(
        """
DO $g16l_downgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16l downgrade requires the session role';
    END IF;
    SELECT count(*), min(version_num)
      INTO version_row_count, version_value
      FROM public.gmi_alembic_version;
    SELECT count(*) INTO table_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p');
    SELECT count(*) INTO column_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p')
       AND attribute.attnum > 0 AND NOT attribute.attisdropped;
    SELECT count(*) INTO index_count
      FROM pg_catalog.pg_index AS index_entry
      JOIN pg_catalog.pg_class AS relation ON relation.oid = index_entry.indrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO policy_count
      FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi';
    IF version_row_count <> 1 OR version_value <> 'g16l0006'
       OR table_count <> 6 OR column_count <> 65 OR index_count <> 30
       OR policy_count <> 25 OR function_count <> 7
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16l downgrade precondition failed';
    END IF;
END;
$g16l_downgrade_preconditions$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.authentication_control_state IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.external_identities IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.oidc_authorization_attempts IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;
"""
    )
    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
DO $g16l_untouched_guard$
DECLARE
    control_seed_count integer;
    touched_attempt_present boolean;
    touched_audit_present boolean;
BEGIN
    SELECT count(*)
      INTO control_seed_count
      FROM gmi.authentication_control_state AS control
     WHERE control.singleton_id = 1
       AND control.registration_enabled
       AND control.version = 1
       AND control.changed_by IS NULL
       AND control.change_reason IS NULL
       AND control.created_at = control.changed_at;
    SELECT EXISTS (
        SELECT 1
          FROM gmi.oidc_authorization_attempts AS attempt
         WHERE attempt.completed_at IS NOT NULL
            OR attempt.activation_user_id IS NOT NULL
            OR attempt.activation_external_identity_id IS NOT NULL
            OR attempt.activation_session_id IS NOT NULL
            OR attempt.activation_replay_digest IS NOT NULL
            OR attempt.failure_category IN (
                'registration_paused', 'activation_intent_rejected',
                'identity_conflict', 'normalized_email_conflict',
                'account_unavailable', 'session_issuance_conflict'
            )
    ) INTO touched_attempt_present;
    SELECT EXISTS (
        SELECT 1
          FROM gmi.security_audit_events AS audit
         WHERE audit.event_name IN (
             'self_registration_completed', 'account_activated',
             'session_issued', 'self_registration_failed'
         )
            OR audit.subject_user_id IS NOT NULL
            OR audit.external_identity_id IS NOT NULL
            OR audit.application_session_id IS NOT NULL
    ) INTO touched_audit_present;
    IF control_seed_count <> 1
       OR (SELECT count(*) FROM gmi.authentication_control_state) <> 1
       OR touched_attempt_present
       OR touched_audit_present THEN
        RAISE EXCEPTION 'g16l downgrade requires untouched AuthDB-2A state';
    END IF;
END;
$g16l_untouched_guard$;

REVOKE EXECUTE ON FUNCTION gmi.activate_verified_self_registered_account(
    uuid, text, text, bigint, bigint, bigint, uuid, uuid, uuid, bytea, bytea,
    jsonb, timestamptz, uuid, uuid, uuid, uuid, uuid
) FROM gmi_auth_runtime;
DROP FUNCTION gmi.activate_verified_self_registered_account(
    uuid, text, text, bigint, bigint, bigint, uuid, uuid, uuid, bytea, bytea,
    jsonb, timestamptz, uuid, uuid, uuid, uuid, uuid
) RESTRICT;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
REVOKE SELECT (
    activation_user_id, activation_external_identity_id,
    activation_session_id, activation_replay_digest
) ON TABLE gmi.oidc_authorization_attempts FROM gmi_auth_function_owner;
REVOKE UPDATE (
    completed_at, activation_user_id, activation_external_identity_id,
    activation_session_id, activation_replay_digest
) ON TABLE gmi.oidc_authorization_attempts FROM gmi_auth_function_owner;
REVOKE SELECT (
    subject_user_id, external_identity_id, application_session_id
) ON TABLE gmi.security_audit_events FROM gmi_auth_function_owner;
REVOKE INSERT (
    subject_user_id, external_identity_id, application_session_id
) ON TABLE gmi.security_audit_events FROM gmi_auth_function_owner;
REVOKE SELECT (
    user_id, role, status, created_at, updated_at, deleted_at
) ON TABLE gmi.users FROM gmi_auth_function_owner;
REVOKE INSERT (
    user_id, role, status, created_at, updated_at, deleted_at
) ON TABLE gmi.users FROM gmi_auth_function_owner;
REVOKE UPDATE (updated_at) ON TABLE gmi.users FROM gmi_auth_function_owner;
REVOKE SELECT (
    external_identity_id, user_id, issuer, subject, normalized_email,
    email_verified, created_at, last_seen_at
) ON TABLE gmi.external_identities FROM gmi_auth_function_owner;
REVOKE INSERT (
    external_identity_id, user_id, issuer, subject, normalized_email,
    email_verified, created_at, last_seen_at
) ON TABLE gmi.external_identities FROM gmi_auth_function_owner;
REVOKE UPDATE (last_seen_at)
    ON TABLE gmi.external_identities FROM gmi_auth_function_owner;
REVOKE SELECT (
    session_id, user_id, session_token_hash, created_at, last_seen_at,
    idle_expires_at, absolute_expires_at, revoked_at, revocation_reason,
    rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions FROM gmi_auth_function_owner;
REVOKE INSERT (
    session_id, user_id, session_token_hash, created_at, last_seen_at,
    idle_expires_at, absolute_expires_at, revoked_at, revocation_reason,
    rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions FROM gmi_auth_function_owner;
REVOKE UPDATE (last_seen_at)
    ON TABLE gmi.application_sessions FROM gmi_auth_function_owner;
REVOKE SELECT (
    singleton_id, registration_enabled, version, created_at, changed_at,
    changed_by, change_reason
) ON TABLE gmi.authentication_control_state FROM gmi_auth_function_owner;
REVOKE UPDATE (version)
    ON TABLE gmi.authentication_control_state FROM gmi_auth_function_owner;

DROP POLICY rls_users_auth_function_select ON gmi.users;
DROP POLICY rls_users_auth_function_insert ON gmi.users;
DROP POLICY rls_users_auth_function_update ON gmi.users;
DROP POLICY rls_external_identities_auth_function_select
    ON gmi.external_identities;
DROP POLICY rls_external_identities_auth_function_insert
    ON gmi.external_identities;
DROP POLICY rls_external_identities_auth_function_update
    ON gmi.external_identities;
DROP POLICY rls_application_sessions_auth_function_select
    ON gmi.application_sessions;
DROP POLICY rls_application_sessions_auth_function_insert
    ON gmi.application_sessions;
DROP POLICY rls_application_sessions_auth_function_update
    ON gmi.application_sessions;
DROP POLICY rls_authentication_control_state_auth_function_select
    ON gmi.authentication_control_state;
DROP POLICY rls_authentication_control_state_auth_function_update
    ON gmi.authentication_control_state;

ALTER TABLE gmi.oidc_authorization_attempts
    DROP CONSTRAINT ck_oidc_authorization_attempts_activation_linkage RESTRICT,
    DROP CONSTRAINT ck_oidc_authorization_attempts_activation_replay_digest_32
        RESTRICT,
    DROP CONSTRAINT ck_oidc_authorization_attempts_failure_category RESTRICT,
    ADD CONSTRAINT ck_oidc_authorization_attempts_failure_category CHECK (
        failure_category IS NULL OR failure_category IN (
            'expired', 'state_mismatch', 'callback_rejected',
            'provider_unavailable', 'provider_rejected',
            'token_validation_failed', 'sealed_verifier_unavailable'
        )
    );
ALTER TABLE gmi.security_audit_events
    DROP CONSTRAINT ck_security_audit_events_subject_links RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_name RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_outcome RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_reason RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_intent RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_attempt RESTRICT,
    ADD CONSTRAINT ck_security_audit_events_name CHECK (event_name IN (
        'oidc_authorization_started', 'self_registration_started',
        'oidc_authorization_consumed', 'oidc_callback_failed'
    )),
    ADD CONSTRAINT ck_security_audit_events_outcome CHECK (
        outcome IN ('started', 'consumed', 'rejected', 'unavailable')
    ),
    ADD CONSTRAINT ck_security_audit_events_reason CHECK (
        (event_name IN ('oidc_authorization_started', 'self_registration_started')
            AND outcome = 'started' AND reason_code IS NULL)
        OR (event_name = 'oidc_authorization_consumed'
            AND outcome = 'consumed' AND reason_code IS NULL)
        OR (event_name = 'oidc_callback_failed' AND outcome = 'rejected'
            AND reason_code IN ('expired', 'state_mismatch',
                'callback_rejected', 'provider_rejected',
                'token_validation_failed'))
        OR (event_name = 'oidc_callback_failed' AND outcome = 'unavailable'
            AND reason_code IN ('provider_unavailable',
                'sealed_verifier_unavailable'))
    ),
    ADD CONSTRAINT ck_security_audit_events_intent CHECK (
        (intent IS NULL OR intent IN ('sign_in', 'sign_up', 'operator_step_up'))
        AND (event_name NOT IN ('oidc_authorization_started',
            'self_registration_started', 'oidc_authorization_consumed')
            OR intent IS NOT NULL)
        AND (event_name <> 'self_registration_started' OR intent = 'sign_up')
    ),
    ADD CONSTRAINT ck_security_audit_events_attempt CHECK (
        (event_name NOT IN ('oidc_authorization_started',
            'self_registration_started', 'oidc_authorization_consumed')
            OR authorization_attempt_id IS NOT NULL)
        AND (event_name <> 'oidc_callback_failed'
            OR authorization_attempt_id IS NOT NULL
            OR reason_code = 'callback_rejected')
    );

DROP INDEX gmi.ix_security_audit_events_subject_user RESTRICT;
DROP INDEX gmi.ix_security_audit_events_external_identity RESTRICT;
DROP INDEX gmi.ix_security_audit_events_application_session RESTRICT;
ALTER TABLE gmi.oidc_authorization_attempts
    DROP COLUMN activation_user_id RESTRICT,
    DROP COLUMN activation_external_identity_id RESTRICT,
    DROP COLUMN activation_session_id RESTRICT,
    DROP COLUMN activation_replay_digest RESTRICT;
ALTER TABLE gmi.security_audit_events
    DROP COLUMN subject_user_id RESTRICT,
    DROP COLUMN external_identity_id RESTRICT,
    DROP COLUMN application_session_id RESTRICT;
ALTER TABLE gmi.external_identities
    DROP CONSTRAINT uq_external_identities_user_id RESTRICT,
    DROP CONSTRAINT uq_external_identities_normalized_email RESTRICT,
    DROP CONSTRAINT ck_external_identities_issuer_auth_lexical RESTRICT,
    DROP CONSTRAINT ck_external_identities_subject_auth_lexical RESTRICT,
    DROP CONSTRAINT ck_external_identities_normalized_email_auth_lexical RESTRICT;
DROP TABLE gmi.authentication_control_state RESTRICT;

DO $g16l_downgrade_final_state$
DECLARE
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
BEGIN
    SELECT count(*) INTO table_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p');
    SELECT count(*) INTO column_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p')
       AND attribute.attnum > 0 AND NOT attribute.attisdropped;
    SELECT count(*) INTO index_count
      FROM pg_catalog.pg_index AS index_entry
      JOIN pg_catalog.pg_class AS relation ON relation.oid = index_entry.indrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO policy_count
      FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi';
    IF table_count <> 5 OR column_count <> 51 OR index_count <> 24
       OR policy_count <> 14 OR function_count <> 6 THEN
        RAISE EXCEPTION 'g16l downgrade final-state verification failed';
    END IF;
END;
$g16l_downgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")

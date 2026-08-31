"""add existing-binding sign-in and repeat application session

Revision ID: g16n0007
Revises: g16l0006
"""

from collections.abc import Sequence

from alembic import op

revision: str = "g16n0007"
down_revision: str | Sequence[str] | None = "g16l0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _execute(statement: str) -> None:
    op.execute(statement)


def upgrade() -> None:
    """Install the exact uncomposed AuthDB-2B hard-cap boundary."""

    _execute(
        """
DO $g16n_upgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    stable_role_count integer;
    safe_stable_role_count integer;
    capability_membership_count integer;
    login_membership_count integer;
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    invalid_rls_table_present boolean;
    auth_runtime_table_privilege boolean;
    new_object_count integer;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16n migration requires the session role';
    END IF;

    SELECT count(*), min(version_num)
      INTO version_row_count, version_value
      FROM public.gmi_alembic_version;
    IF version_row_count <> 1 OR version_value <> 'g16l0006' THEN
        RAISE EXCEPTION 'g16n revision precondition failed';
    END IF;

    SELECT count(*), count(*) FILTER (
               WHERE NOT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb
                 AND NOT rolcreaterole AND NOT rolreplication AND NOT rolbypassrls
           )
      INTO stable_role_count, safe_stable_role_count
      FROM pg_catalog.pg_roles
     WHERE rolname IN (
         'gmi_schema_owner', 'gmi_authenticated_runtime',
         'gmi_preauth_runtime', 'gmi_preauth_function_owner',
         'gmi_operator_runtime', 'gmi_operator_function_owner',
         'gmi_auth_runtime', 'gmi_auth_function_owner'
     );
    IF stable_role_count <> 8 OR safe_stable_role_count <> 8 THEN
        RAISE EXCEPTION 'g16n capability-role precondition failed';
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
        RAISE EXCEPTION 'g16n capability-membership precondition failed';
    END IF;

    SELECT count(*)
      INTO login_membership_count
      FROM pg_catalog.pg_auth_members AS membership
      JOIN pg_catalog.pg_roles AS granted ON granted.oid = membership.roleid
      JOIN pg_catalog.pg_roles AS member ON member.oid = membership.member
     WHERE member.rolcanlogin
       AND NOT member.rolsuper AND NOT member.rolcreatedb
       AND NOT member.rolcreaterole AND NOT member.rolreplication
       AND NOT member.rolbypassrls
       AND (
           (granted.rolname IN (
               'gmi_authenticated_runtime', 'gmi_preauth_runtime',
               'gmi_operator_runtime', 'gmi_auth_runtime'
           ) AND membership.inherit_option
              AND NOT membership.set_option AND NOT membership.admin_option)
           OR (granted.rolname = 'gmi_schema_owner'
               AND member.rolname = session_user
               AND NOT membership.inherit_option
               AND membership.set_option AND NOT membership.admin_option)
       );
    IF login_membership_count <> 5
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16n environment-role precondition failed';
    END IF;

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
    IF table_count <> 6 OR column_count <> 65 OR index_count <> 30
       OR policy_count <> 25 OR function_count <> 7 THEN
        RAISE EXCEPTION 'g16n current-catalog precondition failed';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM pg_catalog.pg_class AS relation
          JOIN pg_catalog.pg_namespace AS namespace
            ON namespace.oid = relation.relnamespace
         WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p')
           AND (pg_catalog.pg_get_userbyid(relation.relowner)
                    <> 'gmi_schema_owner'
                OR NOT relation.relrowsecurity OR NOT relation.relforcerowsecurity)
    ) INTO invalid_rls_table_present;
    IF invalid_rls_table_present
       OR NOT EXISTS (
           SELECT 1 FROM pg_catalog.pg_namespace AS namespace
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
        RAISE EXCEPTION 'g16n ownership or RLS precondition failed';
    END IF;

    SELECT EXISTS (
        SELECT 1
          FROM pg_catalog.pg_class AS relation
          JOIN pg_catalog.pg_namespace AS namespace
            ON namespace.oid = relation.relnamespace
         WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p')
           AND pg_catalog.has_any_column_privilege(
               'gmi_auth_runtime', relation.oid,
               'SELECT, INSERT, UPDATE, REFERENCES'
           )
    ) INTO auth_runtime_table_privilege;
    IF auth_runtime_table_privilege THEN
        RAISE EXCEPTION 'g16n auth-runtime privilege precondition failed';
    END IF;

    SELECT count(*) INTO new_object_count
      FROM (
          SELECT relation.oid
            FROM pg_catalog.pg_class AS relation
            JOIN pg_catalog.pg_namespace AS namespace
              ON namespace.oid = relation.relnamespace
           WHERE namespace.nspname = 'gmi'
             AND relation.relname = 'ix_application_sessions_user_active_order'
          UNION ALL
          SELECT proc.oid
            FROM pg_catalog.pg_proc AS proc
            JOIN pg_catalog.pg_namespace AS namespace
              ON namespace.oid = proc.pronamespace
           WHERE namespace.nspname = 'gmi'
             AND proc.proname
                 = 'sign_in_existing_binding_and_issue_application_session'
          UNION ALL
          SELECT attribute.attrelid
            FROM pg_catalog.pg_attribute AS attribute
            JOIN pg_catalog.pg_class AS relation
              ON relation.oid = attribute.attrelid
            JOIN pg_catalog.pg_namespace AS namespace
              ON namespace.oid = relation.relnamespace
           WHERE namespace.nspname = 'gmi'
             AND relation.relname = 'oidc_authorization_attempts'
             AND attribute.attname IN (
                 'sign_in_user_id', 'sign_in_external_identity_id',
                 'sign_in_session_id', 'sign_in_replay_digest'
             ) AND attribute.attnum > 0 AND NOT attribute.attisdropped
      ) AS new_objects;
    IF new_object_count <> 0 THEN
        RAISE EXCEPTION 'g16n new-object absence precondition failed';
    END IF;
END;
$g16n_upgrade_preconditions$;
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

SET LOCAL ROLE gmi_auth_function_owner;

DO $g16n_locked_preconditions$
DECLARE
    invalid_attempt_present boolean;
    invalid_audit_present boolean;
    over_capacity_user_present boolean;
    future_session_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.oidc_authorization_attempts AS attempt
         WHERE (attempt.completed_at IS NOT NULL AND (
                    attempt.intent <> 'sign_up'
                    OR attempt.activation_user_id IS NULL
                    OR attempt.activation_external_identity_id IS NULL
                    OR attempt.activation_session_id IS NULL
                    OR attempt.activation_replay_digest IS NULL
                ))
            OR (attempt.failure_category IN (
                    'registration_paused', 'activation_intent_rejected',
                    'identity_conflict', 'normalized_email_conflict',
                    'account_unavailable', 'session_issuance_conflict'
                ) AND (
                    (attempt.failure_category = 'activation_intent_rejected'
                     AND attempt.intent NOT IN ('sign_in', 'operator_step_up'))
                    OR (attempt.failure_category <> 'activation_intent_rejected'
                        AND attempt.intent <> 'sign_up')
                    OR attempt.activation_user_id IS NOT NULL
                    OR attempt.activation_external_identity_id IS NOT NULL
                    OR attempt.activation_session_id IS NOT NULL
                    OR attempt.activation_replay_digest IS NULL
                ))
    ) INTO invalid_attempt_present;
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events AS audit
         WHERE audit.event_name IN (
             'self_registration_completed', 'account_activated',
             'session_issued', 'self_registration_failed'
         ) AND (
             audit.authorization_attempt_id IS NULL OR audit.intent <> 'sign_up'
         )
    ) INTO invalid_audit_present;
    SELECT EXISTS (
        SELECT session_row.user_id
          FROM gmi.application_sessions AS session_row
         WHERE session_row.revoked_at IS NULL
           AND session_row.idle_expires_at > transaction_timestamp()
           AND session_row.absolute_expires_at > transaction_timestamp()
         GROUP BY session_row.user_id HAVING count(*) > 10
    ) INTO over_capacity_user_present;
    SELECT EXISTS (
        SELECT 1 FROM gmi.application_sessions AS session_row
         WHERE session_row.created_at > transaction_timestamp()
            OR session_row.last_seen_at > transaction_timestamp()
    ) INTO future_session_present;
    IF invalid_attempt_present OR invalid_audit_present
       OR over_capacity_user_present OR future_session_present THEN
        RAISE EXCEPTION 'g16n locked data precondition failed';
    END IF;
END;
$g16n_locked_preconditions$;

SET LOCAL ROLE gmi_schema_owner;

ALTER TABLE gmi.oidc_authorization_attempts
    ADD COLUMN sign_in_user_id uuid,
    ADD COLUMN sign_in_external_identity_id uuid,
    ADD COLUMN sign_in_session_id uuid,
    ADD COLUMN sign_in_replay_digest bytea;

CREATE INDEX ix_application_sessions_user_active_order
    ON gmi.application_sessions (
        user_id, last_seen_at, created_at, session_id
    ) WHERE revoked_at IS NULL;

ALTER TABLE gmi.oidc_authorization_attempts
    DROP CONSTRAINT ck_oidc_authorization_attempts_failure_category RESTRICT,
    DROP CONSTRAINT ck_oidc_authorization_attempts_activation_linkage RESTRICT,
    ADD CONSTRAINT ck_oidc_authorization_attempts_failure_category CHECK (
        failure_category IS NULL OR failure_category IN (
            'expired', 'state_mismatch', 'callback_rejected',
            'provider_unavailable', 'provider_rejected',
            'token_validation_failed', 'sealed_verifier_unavailable',
            'registration_paused', 'activation_intent_rejected',
            'identity_conflict', 'normalized_email_conflict',
            'account_unavailable', 'session_issuance_conflict',
            'sign_in_intent_rejected', 'identity_not_found',
            'session_capacity_reached'
        )
    ),
    ADD CONSTRAINT ck_oidc_authorization_attempts_sign_in_replay_digest_32
        CHECK (sign_in_replay_digest IS NULL
            OR octet_length(sign_in_replay_digest) = 32),
    ADD CONSTRAINT ck_oidc_authorization_attempts_completion_linkage CHECK (
        (completed_at IS NOT NULL AND intent = 'sign_up'
            AND activation_user_id IS NOT NULL
            AND activation_external_identity_id IS NOT NULL
            AND activation_session_id IS NOT NULL
            AND activation_replay_digest IS NOT NULL
            AND sign_in_user_id IS NULL
            AND sign_in_external_identity_id IS NULL
            AND sign_in_session_id IS NULL
            AND sign_in_replay_digest IS NULL)
        OR (completed_at IS NOT NULL AND intent = 'sign_in'
            AND activation_user_id IS NULL
            AND activation_external_identity_id IS NULL
            AND activation_session_id IS NULL
            AND activation_replay_digest IS NULL
            AND sign_in_user_id IS NOT NULL
            AND sign_in_external_identity_id IS NOT NULL
            AND sign_in_session_id IS NOT NULL
            AND sign_in_replay_digest IS NOT NULL)
        OR (failure_category = 'activation_intent_rejected'
            AND intent IN ('sign_in', 'operator_step_up')
            AND completed_at IS NULL
            AND activation_user_id IS NULL
            AND activation_external_identity_id IS NULL
            AND activation_session_id IS NULL
            AND activation_replay_digest IS NOT NULL
            AND sign_in_user_id IS NULL
            AND sign_in_external_identity_id IS NULL
            AND sign_in_session_id IS NULL
            AND sign_in_replay_digest IS NULL)
        OR (failure_category IN (
                'registration_paused', 'identity_conflict',
                'normalized_email_conflict',
                'account_unavailable', 'session_issuance_conflict'
            ) AND intent = 'sign_up' AND completed_at IS NULL
            AND activation_user_id IS NULL
            AND activation_external_identity_id IS NULL
            AND activation_session_id IS NULL
            AND activation_replay_digest IS NOT NULL
            AND sign_in_user_id IS NULL
            AND sign_in_external_identity_id IS NULL
            AND sign_in_session_id IS NULL
            AND sign_in_replay_digest IS NULL)
        OR (failure_category = 'sign_in_intent_rejected'
            AND intent IN ('sign_up', 'operator_step_up')
            AND completed_at IS NULL
            AND activation_user_id IS NULL
            AND activation_external_identity_id IS NULL
            AND activation_session_id IS NULL
            AND activation_replay_digest IS NULL
            AND sign_in_user_id IS NULL
            AND sign_in_external_identity_id IS NULL
            AND sign_in_session_id IS NULL
            AND sign_in_replay_digest IS NOT NULL)
        OR (failure_category IN (
                'identity_not_found',
                'account_unavailable', 'normalized_email_conflict',
                'session_issuance_conflict', 'session_capacity_reached'
            ) AND intent = 'sign_in' AND completed_at IS NULL
            AND activation_user_id IS NULL
            AND activation_external_identity_id IS NULL
            AND activation_session_id IS NULL
            AND activation_replay_digest IS NULL
            AND sign_in_user_id IS NULL
            AND sign_in_external_identity_id IS NULL
            AND sign_in_session_id IS NULL
            AND sign_in_replay_digest IS NOT NULL)
        OR (completed_at IS NULL
            AND (failure_category IS NULL OR failure_category NOT IN (
                'registration_paused', 'activation_intent_rejected',
                'identity_conflict', 'normalized_email_conflict',
                'account_unavailable', 'session_issuance_conflict',
                'sign_in_intent_rejected', 'identity_not_found',
                'session_capacity_reached'
            ))
            AND activation_user_id IS NULL
            AND activation_external_identity_id IS NULL
            AND activation_session_id IS NULL
            AND activation_replay_digest IS NULL
            AND sign_in_user_id IS NULL
            AND sign_in_external_identity_id IS NULL
            AND sign_in_session_id IS NULL
            AND sign_in_replay_digest IS NULL)
    );

ALTER TABLE gmi.security_audit_events
    DROP CONSTRAINT ck_security_audit_events_name RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_reason RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_intent RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_attempt RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_subject_links RESTRICT,
    ADD CONSTRAINT ck_security_audit_events_name CHECK (event_name IN (
        'oidc_authorization_started', 'self_registration_started',
        'oidc_authorization_consumed', 'oidc_callback_failed',
        'self_registration_completed', 'account_activated',
        'session_issued', 'self_registration_failed',
        'login_succeeded', 'login_failed'
    )),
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
                'account_activated', 'session_issued', 'login_succeeded')
            AND outcome = 'succeeded' AND reason_code IS NULL)
        OR (event_name = 'self_registration_failed' AND outcome = 'rejected'
            AND reason_code IN ('registration_paused',
                'activation_intent_rejected', 'identity_conflict',
                'normalized_email_conflict', 'account_unavailable',
                'session_issuance_conflict'))
        OR (event_name = 'login_failed' AND outcome = 'rejected'
            AND reason_code IN ('sign_in_intent_rejected',
                'identity_not_found', 'account_unavailable',
                'normalized_email_conflict', 'session_issuance_conflict',
                'session_capacity_reached'))
    ),
    ADD CONSTRAINT ck_security_audit_events_intent CHECK (
        (intent IS NULL OR intent IN ('sign_in', 'sign_up', 'operator_step_up'))
        AND (event_name NOT IN ('oidc_authorization_started',
            'self_registration_started', 'oidc_authorization_consumed')
            OR intent IS NOT NULL)
        AND (event_name <> 'self_registration_started' OR intent = 'sign_up')
        AND (event_name NOT IN ('self_registration_completed',
            'account_activated', 'self_registration_failed')
            OR intent = 'sign_up')
        AND (event_name <> 'session_issued'
            OR intent IN ('sign_up', 'sign_in'))
        AND (event_name NOT IN ('login_succeeded', 'login_failed')
            OR intent = 'sign_in')
    ),
    ADD CONSTRAINT ck_security_audit_events_attempt CHECK (
        (event_name NOT IN ('oidc_authorization_started',
            'self_registration_started', 'oidc_authorization_consumed')
            OR authorization_attempt_id IS NOT NULL)
        AND (event_name <> 'oidc_callback_failed'
            OR authorization_attempt_id IS NOT NULL
            OR reason_code = 'callback_rejected')
        AND (event_name NOT IN ('self_registration_completed',
            'account_activated', 'session_issued', 'self_registration_failed',
            'login_succeeded', 'login_failed')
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
        OR (event_name = 'login_succeeded'
            AND subject_user_id IS NOT NULL
            AND external_identity_id IS NOT NULL
            AND application_session_id IS NOT NULL)
        OR (event_name = 'login_failed'
            AND subject_user_id IS NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NULL)
        OR (event_name NOT IN ('self_registration_completed',
            'account_activated', 'session_issued', 'self_registration_failed',
            'login_succeeded', 'login_failed')
            AND subject_user_id IS NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NULL)
    );

GRANT SELECT (
    sign_in_user_id, sign_in_external_identity_id,
    sign_in_session_id, sign_in_replay_digest
) ON TABLE gmi.oidc_authorization_attempts TO gmi_auth_function_owner;
GRANT UPDATE (
    sign_in_user_id, sign_in_external_identity_id,
    sign_in_session_id, sign_in_replay_digest
) ON TABLE gmi.oidc_authorization_attempts TO gmi_auth_function_owner;
GRANT UPDATE (normalized_email, email_verified)
    ON TABLE gmi.external_identities TO gmi_auth_function_owner;
"""
    )

    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
CREATE FUNCTION gmi.sign_in_existing_binding_and_issue_application_session(
    p_authorization_attempt_id uuid,
    p_provider_subject text,
    p_normalized_email text,
    p_identity_lock_key bigint,
    p_email_lock_key bigint,
    p_user_session_set_lock_key bigint,
    p_session_digest_lock_key bigint,
    p_expected_external_identity_id uuid,
    p_expected_user_id uuid,
    p_session_id uuid,
    p_session_token_hash bytea,
    p_sign_in_replay_digest bytea,
    p_safe_client_metadata jsonb,
    p_observed_at timestamptz,
    p_login_succeeded_event_id uuid,
    p_session_issued_event_id uuid,
    p_login_failed_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    authorization_attempt_id uuid,
    user_id uuid,
    external_identity_id uuid,
    session_id uuid,
    signed_in_at timestamptz,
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
AS $g16n_sign_in$
DECLARE
    attempt gmi.oidc_authorization_attempts%ROWTYPE;
    subject_identity gmi.external_identities%ROWTYPE;
    email_identity gmi.external_identities%ROWTYPE;
    owning_user gmi.users%ROWTYPE;
    linked_session gmi.application_sessions%ROWTYPE;
    local_failure_reason text;
    event_lock_key bigint;
    active_session_count integer;
    matching_row_count integer;
    terminal_audit_count integer;
    session_collision_count integer;
    audit_id_collision boolean;
    future_session_present boolean;
BEGIN
    SELECT candidate.* INTO attempt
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
       OR octet_length(p_sign_in_replay_digest) <> 32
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
           SELECT 1 FROM pg_catalog.jsonb_each(p_safe_client_metadata) AS metadata
            WHERE metadata.key NOT IN (
                'client_kind', 'browser_family', 'operating_system_family'
            ) OR pg_catalog.jsonb_typeof(metadata.value) <> 'string'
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
        IF attempt.intent <> 'sign_in'
           OR attempt.sign_in_replay_digest IS DISTINCT FROM
                p_sign_in_replay_digest
           OR attempt.sign_in_user_id IS DISTINCT FROM p_expected_user_id
           OR attempt.sign_in_external_identity_id IS DISTINCT FROM
                p_expected_external_identity_id
           OR attempt.sign_in_session_id IS DISTINCT FROM p_session_id
           OR attempt.completed_at <> p_observed_at
           OR attempt.activation_user_id IS NOT NULL
           OR attempt.activation_external_identity_id IS NOT NULL
           OR attempt.activation_session_id IS NOT NULL
           OR attempt.activation_replay_digest IS NOT NULL THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
        END IF;
        SELECT count(*) INTO matching_row_count
          FROM gmi.users AS account
          JOIN gmi.external_identities AS identity
            ON identity.user_id = account.user_id
          JOIN gmi.application_sessions AS session_row
            ON session_row.user_id = account.user_id
         WHERE account.user_id = attempt.sign_in_user_id
           AND account.role IN ('user', 'operator_admin')
           AND account.status = 'active'
           AND identity.external_identity_id
                = attempt.sign_in_external_identity_id
           AND identity.issuer = attempt.provider_issuer
           AND identity.subject = p_provider_subject
           AND identity.normalized_email = p_normalized_email
           AND identity.email_verified
           AND identity.last_seen_at = attempt.completed_at
           AND session_row.session_id = attempt.sign_in_session_id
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
        SELECT count(*) INTO terminal_audit_count
          FROM gmi.security_audit_events AS audit
         WHERE audit.authorization_attempt_id = p_authorization_attempt_id
           AND audit.event_name IN ('login_succeeded', 'session_issued');
        IF matching_row_count <> 1 OR terminal_audit_count <> 2
           OR NOT EXISTS (
               SELECT 1 FROM gmi.security_audit_events AS audit
                WHERE audit.security_audit_event_id = p_login_succeeded_event_id
                  AND audit.occurred_at = attempt.completed_at
                  AND audit.event_name = 'login_succeeded'
                  AND audit.outcome = 'succeeded' AND audit.reason_code IS NULL
                  AND audit.authorization_attempt_id = p_authorization_attempt_id
                  AND audit.provider_alias = 'auth0' AND audit.intent = 'sign_in'
                  AND audit.correlation_id = p_correlation_id
                  AND audit.subject_user_id = p_expected_user_id
                  AND audit.external_identity_id
                        = p_expected_external_identity_id
                  AND audit.application_session_id = p_session_id
           )
           OR NOT EXISTS (
               SELECT 1 FROM gmi.security_audit_events AS audit
                WHERE audit.security_audit_event_id = p_session_issued_event_id
                  AND audit.occurred_at = attempt.completed_at
                  AND audit.event_name = 'session_issued'
                  AND audit.outcome = 'succeeded' AND audit.reason_code IS NULL
                  AND audit.authorization_attempt_id = p_authorization_attempt_id
                  AND audit.provider_alias = 'auth0' AND audit.intent = 'sign_in'
                  AND audit.correlation_id = p_correlation_id
                  AND audit.subject_user_id = p_expected_user_id
                  AND audit.external_identity_id IS NULL
                  AND audit.application_session_id = p_session_id
           ) THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
        END IF;
        SELECT session_row.* INTO linked_session
          FROM gmi.application_sessions AS session_row
         WHERE session_row.session_id = attempt.sign_in_session_id;
        RETURN QUERY SELECT
            'issued'::text,
            attempt.authorization_attempt_id,
            attempt.sign_in_user_id,
            attempt.sign_in_external_identity_id,
            attempt.sign_in_session_id,
            attempt.completed_at,
            linked_session.created_at,
            linked_session.idle_expires_at,
            linked_session.absolute_expires_at,
            true;
        RETURN;
    END IF;

    IF attempt.failed_at IS NOT NULL THEN
        IF (attempt.failure_category = 'sign_in_intent_rejected'
                AND attempt.intent IN ('sign_up', 'operator_step_up'))
           OR (attempt.intent = 'sign_in' AND attempt.failure_category IN (
               'identity_not_found', 'account_unavailable',
               'normalized_email_conflict', 'session_issuance_conflict',
               'session_capacity_reached'
           )) THEN
            SELECT count(*) INTO terminal_audit_count
              FROM gmi.security_audit_events AS audit
             WHERE audit.authorization_attempt_id = p_authorization_attempt_id
               AND audit.event_name = 'login_failed';
            IF attempt.sign_in_replay_digest IS DISTINCT FROM
                    p_sign_in_replay_digest
               OR attempt.sign_in_user_id IS NOT NULL
               OR attempt.sign_in_external_identity_id IS NOT NULL
               OR attempt.sign_in_session_id IS NOT NULL
               OR attempt.failed_at <> p_observed_at
               OR attempt.activation_user_id IS NOT NULL
               OR attempt.activation_external_identity_id IS NOT NULL
               OR attempt.activation_session_id IS NOT NULL
               OR attempt.activation_replay_digest IS NOT NULL
               OR terminal_audit_count <> 1
               OR NOT EXISTS (
                   SELECT 1 FROM gmi.security_audit_events AS audit
                    WHERE audit.security_audit_event_id = p_login_failed_event_id
                      AND audit.occurred_at = attempt.failed_at
                      AND audit.event_name = 'login_failed'
                      AND audit.outcome = 'rejected'
                      AND audit.reason_code = attempt.failure_category
                      AND audit.authorization_attempt_id
                            = p_authorization_attempt_id
                      AND audit.provider_alias = 'auth0'
                      AND audit.intent = 'sign_in'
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

    PERFORM pg_catalog.pg_advisory_xact_lock(p_identity_lock_key);
    PERFORM pg_catalog.pg_advisory_xact_lock(p_email_lock_key);
    PERFORM 1
      FROM gmi.external_identities AS identity
     WHERE (identity.issuer = attempt.provider_issuer
            AND identity.subject = p_provider_subject)
        OR identity.normalized_email = p_normalized_email
     ORDER BY identity.external_identity_id
     FOR UPDATE;
    SELECT identity.* INTO subject_identity
      FROM gmi.external_identities AS identity
     WHERE identity.issuer = attempt.provider_issuer
       AND identity.subject = p_provider_subject;
    SELECT identity.* INTO email_identity
      FROM gmi.external_identities AS identity
     WHERE identity.normalized_email = p_normalized_email
       AND (subject_identity.external_identity_id IS NULL
            OR identity.external_identity_id
                <> subject_identity.external_identity_id);

    PERFORM 1 FROM gmi.users AS account
     WHERE account.user_id IN (
         p_expected_user_id, subject_identity.user_id, email_identity.user_id
     ) ORDER BY account.user_id FOR UPDATE;
    SELECT account.* INTO owning_user
      FROM gmi.users AS account
     WHERE account.user_id = subject_identity.user_id;

    IF subject_identity.external_identity_id IS NOT NULL
       AND subject_identity.last_seen_at > p_observed_at THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    PERFORM pg_catalog.pg_advisory_xact_lock(p_user_session_set_lock_key);
    SELECT EXISTS (
        SELECT 1 FROM gmi.application_sessions AS session_row
         WHERE session_row.user_id = p_expected_user_id
           AND (session_row.created_at > p_observed_at
                OR session_row.last_seen_at > p_observed_at)
    ) INTO future_session_present;
    IF future_session_present THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;
    PERFORM 1 FROM gmi.application_sessions AS session_row
     WHERE session_row.user_id = p_expected_user_id
       AND session_row.revoked_at IS NULL
       AND session_row.idle_expires_at > p_observed_at
       AND session_row.absolute_expires_at > p_observed_at
     ORDER BY session_row.last_seen_at, session_row.created_at,
              session_row.session_id
     FOR UPDATE;
    SELECT count(*) INTO active_session_count
      FROM gmi.application_sessions AS session_row
     WHERE session_row.user_id = p_expected_user_id
       AND session_row.revoked_at IS NULL
       AND session_row.idle_expires_at > p_observed_at
       AND session_row.absolute_expires_at > p_observed_at;

    PERFORM pg_catalog.pg_advisory_xact_lock(p_session_digest_lock_key);
    PERFORM 1 FROM gmi.application_sessions AS session_row
     WHERE session_row.session_id = p_session_id
        OR session_row.session_token_hash = p_session_token_hash
     ORDER BY session_row.session_id FOR UPDATE;

    FOR event_lock_key IN
        SELECT candidate.lock_key
          FROM unnest(ARRAY[
              ('x' || substring(replace(
                  p_login_succeeded_event_id::text, '-', ''
              ) FROM 1 FOR 16))::bit(64)::bigint,
              ('x' || substring(replace(
                  p_session_issued_event_id::text, '-', ''
              ) FROM 1 FOR 16))::bit(64)::bigint,
              ('x' || substring(replace(
                  p_login_failed_event_id::text, '-', ''
              ) FROM 1 FOR 16))::bit(64)::bigint
          ]) AS candidate(lock_key)
         ORDER BY candidate.lock_key
    LOOP
        PERFORM pg_catalog.pg_advisory_xact_lock(event_lock_key);
    END LOOP;

    SELECT count(*) INTO session_collision_count
      FROM gmi.application_sessions AS session_row
     WHERE session_row.session_id = p_session_id
        OR session_row.session_token_hash = p_session_token_hash;
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id IN (
             p_login_succeeded_event_id,
             p_session_issued_event_id,
             p_login_failed_event_id
         )
    ) INTO audit_id_collision;
    IF audit_id_collision
       OR pg_catalog.cardinality(ARRAY[
           p_login_succeeded_event_id,
           p_session_issued_event_id,
           p_login_failed_event_id
       ]) <> (
           SELECT count(DISTINCT event_id)
             FROM unnest(ARRAY[
                 p_login_succeeded_event_id,
                 p_session_issued_event_id,
                 p_login_failed_event_id
             ]) AS event_ids(event_id)
       ) THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    IF attempt.intent <> 'sign_in' THEN
        local_failure_reason := 'sign_in_intent_rejected';
    ELSIF subject_identity.external_identity_id IS NULL
       OR subject_identity.external_identity_id
            <> p_expected_external_identity_id
       OR subject_identity.user_id <> p_expected_user_id
       OR owning_user.user_id IS NULL THEN
        local_failure_reason := 'identity_not_found';
    ELSIF owning_user.status <> 'active' THEN
        local_failure_reason := 'account_unavailable';
    ELSIF email_identity.external_identity_id IS NOT NULL THEN
        local_failure_reason := 'normalized_email_conflict';
    ELSIF session_collision_count > 0 THEN
        local_failure_reason := 'session_issuance_conflict';
    ELSIF active_session_count >= 10 THEN
        local_failure_reason := 'session_capacity_reached';
    END IF;

    BEGIN
        IF local_failure_reason IS NOT NULL THEN
            UPDATE gmi.oidc_authorization_attempts
               SET failed_at = p_observed_at,
                   failure_category = local_failure_reason,
                   sign_in_replay_digest = p_sign_in_replay_digest
             WHERE oidc_authorization_attempts.authorization_attempt_id
                    = p_authorization_attempt_id;
            INSERT INTO gmi.security_audit_events (
                security_audit_event_id, occurred_at, event_name, outcome,
                reason_code, authorization_attempt_id, provider_alias, intent,
                correlation_id, subject_user_id, external_identity_id,
                application_session_id
            ) VALUES (
                p_login_failed_event_id, p_observed_at,
                'login_failed', 'rejected', local_failure_reason,
                p_authorization_attempt_id, 'auth0', 'sign_in', p_correlation_id,
                NULL, NULL, NULL
            );
            RETURN QUERY SELECT
                'unavailable'::text,
                NULL::uuid, NULL::uuid, NULL::uuid, NULL::uuid,
                NULL::timestamptz, NULL::timestamptz,
                NULL::timestamptz, NULL::timestamptz, false;
            RETURN;
        END IF;

        UPDATE gmi.external_identities
           SET normalized_email = p_normalized_email,
               email_verified = true,
               last_seen_at = p_observed_at
         WHERE external_identities.external_identity_id
                = p_expected_external_identity_id;
        INSERT INTO gmi.application_sessions (
            session_id, user_id, session_token_hash, created_at, last_seen_at,
            idle_expires_at, absolute_expires_at, revoked_at,
            revocation_reason, rotation_counter, safe_client_metadata
        ) VALUES (
            p_session_id, p_expected_user_id, p_session_token_hash,
            p_observed_at, p_observed_at,
            p_observed_at + INTERVAL '12 hours',
            p_observed_at + INTERVAL '30 days',
            NULL, NULL, 0, p_safe_client_metadata
        );
        UPDATE gmi.oidc_authorization_attempts
           SET completed_at = p_observed_at,
               sign_in_user_id = p_expected_user_id,
               sign_in_external_identity_id = p_expected_external_identity_id,
               sign_in_session_id = p_session_id,
               sign_in_replay_digest = p_sign_in_replay_digest
         WHERE oidc_authorization_attempts.authorization_attempt_id
                = p_authorization_attempt_id;
        INSERT INTO gmi.security_audit_events (
            security_audit_event_id, occurred_at, event_name, outcome,
            reason_code, authorization_attempt_id, provider_alias, intent,
            correlation_id, subject_user_id, external_identity_id,
            application_session_id
        ) VALUES
            (p_login_succeeded_event_id, p_observed_at,
             'login_succeeded', 'succeeded', NULL,
             p_authorization_attempt_id, 'auth0', 'sign_in', p_correlation_id,
             p_expected_user_id, p_expected_external_identity_id, p_session_id),
            (p_session_issued_event_id, p_observed_at,
             'session_issued', 'succeeded', NULL,
             p_authorization_attempt_id, 'auth0', 'sign_in', p_correlation_id,
             p_expected_user_id, NULL, p_session_id);
    EXCEPTION WHEN unique_violation THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END;

    RETURN QUERY SELECT
        'issued'::text,
        p_authorization_attempt_id,
        p_expected_user_id,
        p_expected_external_identity_id,
        p_session_id,
        p_observed_at,
        p_observed_at,
        p_observed_at + INTERVAL '12 hours',
        p_observed_at + INTERVAL '30 days',
        false;
END;
$g16n_sign_in$;
REVOKE EXECUTE ON FUNCTION
    gmi.sign_in_existing_binding_and_issue_application_session(
        uuid, text, text, bigint, bigint, bigint, bigint, uuid, uuid, uuid,
        bytea, bytea, jsonb, timestamptz, uuid, uuid, uuid, uuid
    ) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    gmi.sign_in_existing_binding_and_issue_application_session(
        uuid, text, text, bigint, bigint, bigint, bigint, uuid, uuid, uuid,
        bytea, bytea, jsonb, timestamptz, uuid, uuid, uuid, uuid
    ) TO gmi_auth_runtime;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
DO $g16n_upgrade_final_state$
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
          coalesce(proc.proacl, pg_catalog.acldefault('f', proc.proowner))
      ) AS privilege
     WHERE namespace.nspname = 'gmi'
       AND proc.proname
            = 'sign_in_existing_binding_and_issue_application_session'
       AND privilege.grantee = 0 AND privilege.privilege_type = 'EXECUTE';
    IF table_count <> 6 OR owned_rls_table_count <> 6
       OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 8
       OR public_execute_count <> 0
       OR NOT pg_catalog.has_function_privilege(
           'gmi_auth_runtime',
           'gmi.sign_in_existing_binding_and_issue_application_session(uuid,text,text,bigint,bigint,bigint,bigint,uuid,uuid,uuid,bytea,bytea,jsonb,timestamptz,uuid,uuid,uuid,uuid)',
           'EXECUTE'
       ) THEN
        RAISE EXCEPTION 'g16n final-state verification failed';
    END IF;
END;
$g16n_upgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Remove G16O markers while preserving G16L-compatible identity/session data."""

    _execute(
        """
DO $g16n_downgrade_preconditions$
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
        RAISE EXCEPTION 'g16n downgrade requires the session role';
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
    IF version_row_count <> 1 OR version_value <> 'g16n0007'
       OR table_count <> 6 OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 8
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16n downgrade precondition failed';
    END IF;
END;
$g16n_downgrade_preconditions$;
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
DO $g16n_preservation_guard$
DECLARE
    incompatible_attempt_present boolean;
    incompatible_audit_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.oidc_authorization_attempts AS attempt
         WHERE attempt.sign_in_user_id IS NOT NULL
            OR attempt.sign_in_external_identity_id IS NOT NULL
            OR attempt.sign_in_session_id IS NOT NULL
            OR attempt.sign_in_replay_digest IS NOT NULL
            OR attempt.failure_category IN (
                'sign_in_intent_rejected', 'identity_not_found',
                'session_capacity_reached'
            )
    ) INTO incompatible_attempt_present;
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events AS audit
         WHERE audit.event_name IN ('login_succeeded', 'login_failed')
            OR (audit.event_name = 'session_issued'
                AND audit.intent = 'sign_in')
    ) INTO incompatible_audit_present;
    IF incompatible_attempt_present OR incompatible_audit_present THEN
        RAISE EXCEPTION 'g16n downgrade has incompatible sign-in state';
    END IF;
END;
$g16n_preservation_guard$;

REVOKE EXECUTE ON FUNCTION
    gmi.sign_in_existing_binding_and_issue_application_session(
        uuid, text, text, bigint, bigint, bigint, bigint, uuid, uuid, uuid,
        bytea, bytea, jsonb, timestamptz, uuid, uuid, uuid, uuid
    ) FROM gmi_auth_runtime;
DROP FUNCTION gmi.sign_in_existing_binding_and_issue_application_session(
    uuid, text, text, bigint, bigint, bigint, bigint, uuid, uuid, uuid,
    bytea, bytea, jsonb, timestamptz, uuid, uuid, uuid, uuid
) RESTRICT;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
REVOKE SELECT (
    sign_in_user_id, sign_in_external_identity_id,
    sign_in_session_id, sign_in_replay_digest
) ON TABLE gmi.oidc_authorization_attempts FROM gmi_auth_function_owner;
REVOKE UPDATE (
    sign_in_user_id, sign_in_external_identity_id,
    sign_in_session_id, sign_in_replay_digest
) ON TABLE gmi.oidc_authorization_attempts FROM gmi_auth_function_owner;
REVOKE UPDATE (normalized_email, email_verified)
    ON TABLE gmi.external_identities FROM gmi_auth_function_owner;

DROP INDEX gmi.ix_application_sessions_user_active_order RESTRICT;

ALTER TABLE gmi.security_audit_events
    DROP CONSTRAINT ck_security_audit_events_name RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_reason RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_intent RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_attempt RESTRICT,
    DROP CONSTRAINT ck_security_audit_events_subject_links RESTRICT,
    ADD CONSTRAINT ck_security_audit_events_name CHECK (event_name IN (
        'oidc_authorization_started', 'self_registration_started',
        'oidc_authorization_consumed', 'oidc_callback_failed',
        'self_registration_completed', 'account_activated',
        'session_issued', 'self_registration_failed'
    )),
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

ALTER TABLE gmi.oidc_authorization_attempts
    DROP CONSTRAINT ck_oidc_authorization_attempts_completion_linkage RESTRICT,
    DROP CONSTRAINT ck_oidc_authorization_attempts_sign_in_replay_digest_32
        RESTRICT,
    DROP CONSTRAINT ck_oidc_authorization_attempts_failure_category RESTRICT,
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

ALTER TABLE gmi.oidc_authorization_attempts
    DROP COLUMN sign_in_user_id RESTRICT,
    DROP COLUMN sign_in_external_identity_id RESTRICT,
    DROP COLUMN sign_in_session_id RESTRICT,
    DROP COLUMN sign_in_replay_digest RESTRICT;

DO $g16n_downgrade_final_state$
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
    IF table_count <> 6 OR column_count <> 65 OR index_count <> 30
       OR policy_count <> 25 OR function_count <> 7 THEN
        RAISE EXCEPTION 'g16n downgrade final-state verification failed';
    END IF;
END;
$g16n_downgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")

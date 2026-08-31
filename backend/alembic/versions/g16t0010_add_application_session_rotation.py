"""add application-session rotation

Revision ID: g16t0010
Revises: g16r0009
"""

from collections.abc import Sequence

from alembic import op

revision: str = "g16t0010"
down_revision: str | Sequence[str] | None = "g16r0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _execute(statement: str) -> None:
    op.execute(statement)


_TARGET_AUDIT_CONSTRAINTS = """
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
        'login_succeeded', 'login_failed', 'session_evicted',
        'session_touched', 'session_rotated', 'session_revoked'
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
        OR (event_name = 'session_evicted' AND outcome = 'succeeded'
            AND reason_code = 'session_capacity_eviction')
        OR (event_name = 'session_touched' AND outcome = 'succeeded'
            AND reason_code IS NULL)
        OR (event_name = 'session_rotated' AND outcome = 'succeeded'
            AND reason_code IS NULL)
        OR (event_name = 'session_revoked' AND outcome = 'succeeded'
            AND reason_code = 'user_logout')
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
        AND (event_name NOT IN (
            'login_succeeded', 'login_failed', 'session_evicted'
        ) OR intent = 'sign_in')
        AND (event_name NOT IN (
            'session_touched', 'session_rotated', 'session_revoked'
        ) OR intent IS NULL)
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
            'login_succeeded', 'login_failed', 'session_evicted')
            OR authorization_attempt_id IS NOT NULL)
        AND (event_name NOT IN (
            'session_touched', 'session_rotated', 'session_revoked'
        ) OR authorization_attempt_id IS NULL)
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
        OR (event_name IN (
                'session_evicted', 'session_touched',
                'session_rotated', 'session_revoked'
            )
            AND subject_user_id IS NOT NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NOT NULL)
        OR (event_name NOT IN ('self_registration_completed',
            'account_activated', 'session_issued', 'self_registration_failed',
            'login_succeeded', 'login_failed', 'session_evicted',
            'session_touched', 'session_rotated', 'session_revoked')
            AND subject_user_id IS NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NULL)
    );
"""


_PREDECESSOR_AUDIT_CONSTRAINTS = """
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
        'login_succeeded', 'login_failed', 'session_evicted',
        'session_touched', 'session_revoked'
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
        OR (event_name = 'session_evicted' AND outcome = 'succeeded'
            AND reason_code = 'session_capacity_eviction')
        OR (event_name = 'session_touched' AND outcome = 'succeeded'
            AND reason_code IS NULL)
        OR (event_name = 'session_revoked' AND outcome = 'succeeded'
            AND reason_code = 'user_logout')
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
        AND (event_name NOT IN (
            'login_succeeded', 'login_failed', 'session_evicted'
        ) OR intent = 'sign_in')
        AND (event_name NOT IN ('session_touched', 'session_revoked')
            OR intent IS NULL)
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
            'login_succeeded', 'login_failed', 'session_evicted')
            OR authorization_attempt_id IS NOT NULL)
        AND (event_name NOT IN ('session_touched', 'session_revoked')
            OR authorization_attempt_id IS NULL)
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
        OR (event_name IN ('session_evicted', 'session_touched', 'session_revoked')
            AND subject_user_id IS NOT NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NOT NULL)
        OR (event_name NOT IN ('self_registration_completed',
            'account_activated', 'session_issued', 'self_registration_failed',
            'login_succeeded', 'login_failed', 'session_evicted',
            'session_touched', 'session_revoked')
            AND subject_user_id IS NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NULL)
    );
"""


def upgrade() -> None:
    """Install the exact uncomposed same-row rotation boundary."""

    _execute(
        """
DO $g16t_upgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    rotation_function_count integer;
    provider_column_count integer;
    provider_constraint_count integer;
    token_unique_count integer;
    rotation_counter_count integer;
    predecessor_audit_constraint_count integer;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16t migration requires the session role';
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
    SELECT count(*) INTO rotation_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'rotate_application_session';
    SELECT count(*) INTO provider_column_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND attribute.attname = 'provider_alias'
       AND pg_catalog.format_type(attribute.atttypid, attribute.atttypmod) = 'text'
       AND attribute.attnotnull AND NOT attribute.attisdropped;
    SELECT count(*) INTO provider_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname = 'ck_security_audit_events_provider'
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
            = 'CHECK ((provider_alias = ''auth0''::text))';
    SELECT count(*) INTO token_unique_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'application_sessions'
       AND constraint_row.conname = 'uq_application_sessions_session_token_hash'
       AND constraint_row.contype = 'u';
    SELECT count(*) INTO rotation_counter_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'application_sessions'
       AND attribute.attname = 'rotation_counter'
       AND pg_catalog.format_type(attribute.atttypid, attribute.atttypmod)
            = 'integer'
       AND attribute.attnotnull AND NOT attribute.attisdropped;
    SELECT count(*) INTO predecessor_audit_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname IN (
           'ck_security_audit_events_name',
           'ck_security_audit_events_reason',
           'ck_security_audit_events_intent',
           'ck_security_audit_events_attempt',
           'ck_security_audit_events_subject_links'
       )
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           LIKE '%session_touched%'
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           LIKE '%session_revoked%'
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           NOT LIKE '%session_rotated%';
    IF version_row_count <> 1 OR version_value <> 'g16r0009'
       OR table_count <> 6 OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 10
       OR rotation_function_count <> 0 OR provider_column_count <> 1
       OR provider_constraint_count <> 1 OR token_unique_count <> 1
       OR rotation_counter_count <> 1
       OR predecessor_audit_constraint_count <> 5
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16t upgrade precondition failed';
    END IF;
END;
$g16t_upgrade_preconditions$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;

SET LOCAL ROLE gmi_auth_function_owner;

DO $g16t_locked_preconditions$
DECLARE
    unexpected_marker_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events
         WHERE event_name = 'session_rotated'
    ) INTO unexpected_marker_present;
    IF unexpected_marker_present THEN
        RAISE EXCEPTION 'g16t locked data precondition failed';
    END IF;
END;
$g16t_locked_preconditions$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(_TARGET_AUDIT_CONSTRAINTS)
    _execute(
        """
GRANT UPDATE (
    session_token_hash,
    last_seen_at,
    idle_expires_at,
    rotation_counter,
    safe_client_metadata
)
ON TABLE gmi.application_sessions
TO gmi_auth_function_owner;
"""
    )

    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
CREATE FUNCTION gmi.rotate_application_session(
    p_expected_user_id uuid,
    p_current_session_id uuid,
    p_current_session_token_hash bytea,
    p_new_session_token_hash bytea,
    p_user_session_set_lock_key bigint,
    p_new_session_digest_lock_key bigint,
    p_safe_client_metadata jsonb,
    p_observed_at timestamptz,
    p_session_rotated_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    user_id uuid,
    session_id uuid,
    last_seen_at timestamptz,
    idle_expires_at timestamptz,
    absolute_expires_at timestamptz,
    rotation_counter integer
)
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16t_rotate$
DECLARE
    account gmi.users%ROWTYPE;
    current_session gmi.application_sessions%ROWTYPE;
    event_lock_key bigint;
    digest_collision boolean;
    audit_id_collision boolean;
    updated_count integer;
BEGIN
    IF octet_length(p_current_session_token_hash) <> 32
       OR octet_length(p_new_session_token_hash) <> 32
       OR p_current_session_token_hash = p_new_session_token_hash
       OR NOT isfinite(p_observed_at)
       OR p_observed_at > transaction_timestamp() + INTERVAL '5 minutes'
       OR jsonb_typeof(p_safe_client_metadata) <> 'object'
       OR octet_length(p_safe_client_metadata::text) > 512
       OR NOT (p_safe_client_metadata ? 'client_kind')
       OR p_safe_client_metadata ->> 'client_kind' <> 'browser'
       OR EXISTS (
           SELECT 1
             FROM pg_catalog.jsonb_each(p_safe_client_metadata) AS metadata
            WHERE metadata.key NOT IN (
                'client_kind', 'browser_family', 'operating_system_family'
            ) OR pg_catalog.jsonb_typeof(metadata.value) <> 'string'
       )
       OR (
           p_safe_client_metadata ? 'browser_family'
           AND p_safe_client_metadata ->> 'browser_family' NOT IN (
               'chrome', 'edge', 'firefox', 'safari', 'other'
           )
       )
       OR (
           p_safe_client_metadata ? 'operating_system_family'
           AND p_safe_client_metadata ->> 'operating_system_family' NOT IN (
               'windows', 'macos', 'linux', 'ios', 'android', 'other'
           )
       ) THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    SELECT candidate.* INTO account
      FROM gmi.users AS candidate
     WHERE candidate.user_id = p_expected_user_id
     FOR UPDATE;

    PERFORM pg_catalog.pg_advisory_xact_lock(p_user_session_set_lock_key);

    SELECT candidate.* INTO current_session
      FROM gmi.application_sessions AS candidate
     WHERE candidate.session_id = p_current_session_id
     FOR UPDATE;

    IF account.user_id IS NULL
       OR account.status <> 'active'
       OR current_session.session_id IS NULL
       OR current_session.user_id <> p_expected_user_id
       OR current_session.session_token_hash
            IS DISTINCT FROM p_current_session_token_hash
       OR current_session.revoked_at IS NOT NULL
       OR current_session.idle_expires_at <= p_observed_at
       OR current_session.absolute_expires_at <= p_observed_at
       OR p_observed_at < current_session.last_seen_at
       OR current_session.rotation_counter < 0 THEN
        RETURN QUERY SELECT
            'unavailable'::text,
            NULL::uuid, NULL::uuid, NULL::timestamptz,
            NULL::timestamptz, NULL::timestamptz, NULL::integer;
        RETURN;
    END IF;

    IF current_session.rotation_counter = 2147483647 THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    PERFORM pg_catalog.pg_advisory_xact_lock(p_new_session_digest_lock_key);

    SELECT EXISTS (
        SELECT 1
          FROM gmi.application_sessions AS candidate
         WHERE candidate.session_token_hash = p_new_session_token_hash
    ) INTO digest_collision;
    IF digest_collision THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    event_lock_key := ('x' || substring(replace(
        p_session_rotated_event_id::text, '-', ''
    ) FROM 1 FOR 16))::bit(64)::bigint;
    PERFORM pg_catalog.pg_advisory_xact_lock(event_lock_key);
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id = p_session_rotated_event_id
    ) INTO audit_id_collision;
    IF audit_id_collision THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    BEGIN
        UPDATE gmi.application_sessions AS session_row
           SET session_token_hash = p_new_session_token_hash,
               last_seen_at = p_observed_at,
               idle_expires_at = LEAST(
                   p_observed_at + INTERVAL '12 hours',
                   session_row.absolute_expires_at
               ),
               rotation_counter = session_row.rotation_counter + 1,
               safe_client_metadata = p_safe_client_metadata
         WHERE session_row.session_id = p_current_session_id
           AND session_row.user_id = p_expected_user_id
           AND session_row.session_token_hash = p_current_session_token_hash
         RETURNING session_row.* INTO current_session;
        GET DIAGNOSTICS updated_count = ROW_COUNT;
        IF updated_count <> 1 THEN
            RAISE EXCEPTION 'auth persistence input rejected'
                USING ERRCODE = '23514';
        END IF;

        INSERT INTO gmi.security_audit_events (
            security_audit_event_id, occurred_at, event_name, outcome,
            reason_code, authorization_attempt_id, provider_alias, intent,
            correlation_id, subject_user_id, external_identity_id,
            application_session_id
        ) VALUES (
            p_session_rotated_event_id, p_observed_at,
            'session_rotated', 'succeeded', NULL, NULL, 'auth0', NULL,
            p_correlation_id, p_expected_user_id, NULL, p_current_session_id
        );
    EXCEPTION
        WHEN unique_violation THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END;

    RETURN QUERY SELECT
        'rotated'::text,
        current_session.user_id,
        current_session.session_id,
        current_session.last_seen_at,
        current_session.idle_expires_at,
        current_session.absolute_expires_at,
        current_session.rotation_counter;
END;
$g16t_rotate$;
REVOKE EXECUTE ON FUNCTION gmi.rotate_application_session(
    uuid, uuid, bytea, bytea, bigint, bigint, jsonb,
    timestamptz, uuid, uuid
) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.rotate_application_session(
    uuid, uuid, bytea, bytea, bigint, bigint, jsonb,
    timestamptz, uuid, uuid
) TO gmi_auth_runtime;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
DO $g16t_upgrade_final_state$
DECLARE
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    rotation_function_count integer;
    public_execute_count integer;
    runtime_execute_count integer;
    provider_constraint_count integer;
    rotation_update_column_count integer;
    table_update_count integer;
    target_audit_constraint_count integer;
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
    SELECT count(*) INTO rotation_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'rotate_application_session'
       AND pg_catalog.oidvectortypes(proc.proargtypes)
            = 'uuid, uuid, bytea, bytea, bigint, bigint, jsonb, '
              'timestamp with time zone, uuid, uuid'
       AND pg_catalog.pg_get_function_result(proc.oid) =
            'TABLE(outcome text, user_id uuid, session_id uuid, '
            'last_seen_at timestamp with time zone, idle_expires_at '
            'timestamp with time zone, absolute_expires_at '
            'timestamp with time zone, rotation_counter integer)'
       AND pg_catalog.pg_get_userbyid(proc.proowner)
            = 'gmi_auth_function_owner'
       AND proc.prosecdef AND proc.provolatile = 'v'
       AND proc.proparallel = 'u' AND proc.proisstrict
       AND NOT proc.proleakproof
       AND proc.proconfig = ARRAY['search_path=pg_catalog, gmi, pg_temp'];
    SELECT count(*) INTO public_execute_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'rotate_application_session'
       AND pg_catalog.has_function_privilege('public', proc.oid, 'EXECUTE');
    SELECT count(*) INTO runtime_execute_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'rotate_application_session'
       AND pg_catalog.has_function_privilege(
           'gmi_auth_runtime', proc.oid, 'EXECUTE'
       );
    SELECT count(*) INTO provider_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname = 'ck_security_audit_events_provider'
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
            = 'CHECK ((provider_alias = ''auth0''::text))';
    SELECT count(*) INTO rotation_update_column_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
      CROSS JOIN LATERAL pg_catalog.aclexplode(attribute.attacl) AS privilege
      JOIN pg_catalog.pg_roles AS grantee ON grantee.oid = privilege.grantee
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'application_sessions'
       AND attribute.attname IN (
           'session_token_hash', 'last_seen_at', 'idle_expires_at',
           'rotation_counter', 'safe_client_metadata'
       )
       AND grantee.rolname = 'gmi_auth_function_owner'
       AND privilege.privilege_type = 'UPDATE'
       AND NOT privilege.is_grantable;
    SELECT count(*) INTO table_update_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
      CROSS JOIN LATERAL pg_catalog.aclexplode(relation.relacl) AS privilege
      JOIN pg_catalog.pg_roles AS grantee ON grantee.oid = privilege.grantee
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'application_sessions'
       AND grantee.rolname = 'gmi_auth_function_owner'
       AND privilege.privilege_type = 'UPDATE';
    SELECT count(*) INTO target_audit_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname IN (
           'ck_security_audit_events_name',
           'ck_security_audit_events_reason',
           'ck_security_audit_events_intent',
           'ck_security_audit_events_attempt',
           'ck_security_audit_events_subject_links'
       )
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           LIKE '%session_rotated%';
    IF table_count <> 6 OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 11
       OR rotation_function_count <> 1 OR public_execute_count <> 0
       OR runtime_execute_count <> 1 OR provider_constraint_count <> 1
       OR rotation_update_column_count <> 5 OR table_update_count <> 0
       OR target_audit_constraint_count <> 5 THEN
        RAISE EXCEPTION 'g16t final-state verification failed';
    END IF;
END;
$g16t_upgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Restore exact G16S state only when rotation history is absent."""

    _execute(
        """
DO $g16t_downgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    rotation_function_count integer;
    target_audit_constraint_count integer;
    provider_constraint_count integer;
    runtime_execute_count integer;
    public_execute_count integer;
    rotation_update_column_count integer;
    table_update_count integer;
    dependency_present boolean;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16t downgrade requires the session role';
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
    SELECT count(*) INTO rotation_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'rotate_application_session'
       AND pg_catalog.oidvectortypes(proc.proargtypes)
            = 'uuid, uuid, bytea, bytea, bigint, bigint, jsonb, '
              'timestamp with time zone, uuid, uuid'
       AND pg_catalog.pg_get_userbyid(proc.proowner)
            = 'gmi_auth_function_owner'
       AND proc.prosecdef AND proc.provolatile = 'v'
       AND proc.proparallel = 'u' AND proc.proisstrict
       AND NOT proc.proleakproof
       AND proc.proconfig = ARRAY['search_path=pg_catalog, gmi, pg_temp'];
    SELECT count(*) INTO target_audit_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname IN (
           'ck_security_audit_events_name',
           'ck_security_audit_events_reason',
           'ck_security_audit_events_intent',
           'ck_security_audit_events_attempt',
           'ck_security_audit_events_subject_links'
       )
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           LIKE '%session_rotated%';
    SELECT count(*) INTO provider_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname = 'ck_security_audit_events_provider'
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
            = 'CHECK ((provider_alias = ''auth0''::text))';
    SELECT count(*) INTO runtime_execute_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'rotate_application_session'
       AND pg_catalog.has_function_privilege(
           'gmi_auth_runtime', proc.oid, 'EXECUTE'
       );
    SELECT count(*) INTO public_execute_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'rotate_application_session'
       AND pg_catalog.has_function_privilege('public', proc.oid, 'EXECUTE');
    SELECT count(*) INTO rotation_update_column_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
      CROSS JOIN LATERAL pg_catalog.aclexplode(attribute.attacl) AS privilege
      JOIN pg_catalog.pg_roles AS grantee ON grantee.oid = privilege.grantee
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'application_sessions'
       AND attribute.attname IN (
           'session_token_hash', 'last_seen_at', 'idle_expires_at',
           'rotation_counter', 'safe_client_metadata'
       )
       AND grantee.rolname = 'gmi_auth_function_owner'
       AND privilege.privilege_type = 'UPDATE'
       AND NOT privilege.is_grantable;
    SELECT count(*) INTO table_update_count
      FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
      CROSS JOIN LATERAL pg_catalog.aclexplode(relation.relacl) AS privilege
      JOIN pg_catalog.pg_roles AS grantee ON grantee.oid = privilege.grantee
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'application_sessions'
       AND grantee.rolname = 'gmi_auth_function_owner'
       AND privilege.privilege_type = 'UPDATE';
    SELECT EXISTS (
        SELECT 1
          FROM pg_catalog.pg_depend AS dependency
         WHERE dependency.refobjid IN (
             SELECT proc.oid
               FROM pg_catalog.pg_proc AS proc
               JOIN pg_catalog.pg_namespace AS namespace
                 ON namespace.oid = proc.pronamespace
              WHERE namespace.nspname = 'gmi'
                AND proc.proname = 'rotate_application_session'
         ) AND dependency.deptype NOT IN ('i', 'e')
    ) INTO dependency_present;
    IF version_row_count <> 1 OR version_value <> 'g16t0010'
       OR table_count <> 6 OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 11
       OR rotation_function_count <> 1
       OR target_audit_constraint_count <> 5
       OR provider_constraint_count <> 1
       OR runtime_execute_count <> 1 OR public_execute_count <> 0
       OR rotation_update_column_count <> 5 OR table_update_count <> 0
       OR dependency_present
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16t downgrade precondition failed';
    END IF;
END;
$g16t_downgrade_preconditions$;
"""
    )

    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
DO $g16t_downgrade_prelock_guard$
DECLARE
    incompatible_history_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events
         WHERE event_name = 'session_rotated'
    ) INTO incompatible_history_present;
    IF incompatible_history_present THEN
        RAISE EXCEPTION 'g16t downgrade compatibility guard failed';
    END IF;
END;
$g16t_downgrade_prelock_guard$;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;

SET LOCAL ROLE gmi_auth_function_owner;

DO $g16t_downgrade_locked_guard$
DECLARE
    incompatible_history_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events
         WHERE event_name = 'session_rotated'
    ) INTO incompatible_history_present;
    IF incompatible_history_present THEN
        RAISE EXCEPTION 'g16t downgrade compatibility guard failed';
    END IF;
END;
$g16t_downgrade_locked_guard$;
"""
    )

    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
REVOKE EXECUTE ON FUNCTION gmi.rotate_application_session(
    uuid, uuid, bytea, bytea, bigint, bigint, jsonb,
    timestamptz, uuid, uuid
) FROM gmi_auth_runtime;
DROP FUNCTION gmi.rotate_application_session(
    uuid, uuid, bytea, bytea, bigint, bigint, jsonb,
    timestamptz, uuid, uuid
) RESTRICT;
"""
    )

    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
REVOKE UPDATE (
    session_token_hash,
    last_seen_at,
    idle_expires_at,
    rotation_counter,
    safe_client_metadata
)
ON TABLE gmi.application_sessions
FROM gmi_auth_function_owner;
GRANT UPDATE (last_seen_at, idle_expires_at)
ON TABLE gmi.application_sessions
TO gmi_auth_function_owner;
"""
    )
    _execute(_PREDECESSOR_AUDIT_CONSTRAINTS)
    _execute(
        """
DO $g16t_downgrade_final_state$
DECLARE
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    rotation_function_count integer;
    provider_constraint_count integer;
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
    SELECT count(*) INTO rotation_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname = 'rotate_application_session';
    SELECT count(*) INTO provider_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname = 'ck_security_audit_events_provider'
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
            = 'CHECK ((provider_alias = ''auth0''::text))';
    IF table_count <> 6 OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 10
       OR rotation_function_count <> 0 OR provider_constraint_count <> 1
       OR NOT pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.application_sessions',
           'last_seen_at', 'UPDATE'
       )
       OR NOT pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.application_sessions',
           'idle_expires_at', 'UPDATE'
       )
       OR pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.application_sessions',
           'session_token_hash', 'UPDATE'
       )
       OR pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.application_sessions',
           'rotation_counter', 'UPDATE'
       )
       OR pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.application_sessions',
           'safe_client_metadata', 'UPDATE'
       ) THEN
        RAISE EXCEPTION 'g16t downgrade final-state verification failed';
    END IF;
END;
$g16t_downgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")

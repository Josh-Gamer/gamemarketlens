"""add own-session inventory and revocation

Revision ID: g16v0011
Revises: g16t0010
"""

import hashlib
from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "g16v0011"
down_revision: str | Sequence[str] | None = "g16t0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PREDECESSOR_HASHES = {
    "g16b0001_create_gmi_schema.py": (
        "980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a"
    ),
    "g16c0002_create_account_identity_invitation_session_foundation.py": (
        "c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804"
    ),
    "g16g0003_add_account_rls_and_preauth_resolvers.py": (
        "27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8"
    ),
    "g16i0004_remove_dormant_invitation_surface.py": (
        "f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7"
    ),
    "g16j0005_add_oidc_attempt_and_security_audit_foundation.py": (
        "f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f"
    ),
    "g16l0006_add_verified_activation_and_first_session.py": (
        "d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564"
    ),
    "g16n0007_add_existing_binding_sign_in_and_repeat_session.py": (
        "92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8"
    ),
    "g16p0008_add_stable_session_eviction.py": (
        "b24f9719d32fd3a79fbc453cbc225256d8baa9b7f2964fc599997562990d896c"
    ),
    "g16r0009_add_current_session_touch_and_revocation.py": (
        "784694d9a59a721ea0d6d708b47d8ec2afc3942b39a17aa44a922dca73aa272d"
    ),
    "g16t0010_add_application_session_rotation.py": (
        "6379f6ee0872766089be3cfa3a871827a2b03deb9bdeec5ff2949063405591f1"
    ),
}


def _execute(statement: str) -> None:
    op.execute(statement)


def _assert_predecessor_hashes() -> None:
    versions = Path(__file__).resolve().parent
    actual = {
        name: hashlib.sha256((versions / name).read_bytes()).hexdigest()
        for name in _PREDECESSOR_HASHES
    }
    if actual != _PREDECESSOR_HASHES:
        raise RuntimeError("g16v immutable predecessor verification failed")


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
        'session_touched', 'session_rotated', 'session_revoked',
        'all_sessions_revoked'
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
            AND reason_code IN ('user_logout', 'user_revoked_session'))
        OR (event_name = 'all_sessions_revoked' AND outcome = 'succeeded'
            AND reason_code = 'user_revoked_all_sessions')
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
            'session_touched', 'session_rotated', 'session_revoked',
            'all_sessions_revoked'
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
            'session_touched', 'session_rotated', 'session_revoked',
            'all_sessions_revoked'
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
        OR (event_name IN ('session_evicted', 'session_touched',
                'session_rotated', 'session_revoked')
            AND subject_user_id IS NOT NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NOT NULL)
        OR (event_name = 'all_sessions_revoked'
            AND subject_user_id IS NOT NULL
            AND external_identity_id IS NULL
            AND application_session_id IS NULL)
        OR (event_name NOT IN ('self_registration_completed',
            'account_activated', 'session_issued', 'self_registration_failed',
            'login_succeeded', 'login_failed', 'session_evicted',
            'session_touched', 'session_rotated', 'session_revoked',
            'all_sessions_revoked')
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
        OR (event_name IN ('session_evicted', 'session_touched',
                'session_rotated', 'session_revoked')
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


_UPGRADE_PRECONDITIONS = """
DO $g16v_upgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    new_function_count integer;
    auth_runtime_execute_count integer;
    direct_auth_function_owner_acl_group_count integer;
    auth_function_owner_acl_group_count integer;
    predecessor_audit_constraint_count integer;
    provider_constraint_count integer;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16v migration requires the session role';
    END IF;
    SELECT count(*), min(version_num)
      INTO version_row_count, version_value FROM public.gmi_alembic_version;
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
    SELECT count(*) INTO new_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname IN ('revoke_one_other_own_application_session',
                            'revoke_all_application_sessions');
    SELECT count(*) INTO auth_runtime_execute_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND pg_catalog.has_function_privilege(
           'gmi_auth_runtime', proc.oid, 'EXECUTE'
       );
    SELECT count(*) INTO direct_auth_function_owner_acl_group_count
      FROM (
        SELECT relation.relname, privilege.privilege_type
          FROM pg_catalog.pg_class AS relation
          JOIN pg_catalog.pg_namespace AS namespace
            ON namespace.oid = relation.relnamespace
          CROSS JOIN LATERAL pg_catalog.aclexplode(relation.relacl) AS privilege
          JOIN pg_catalog.pg_roles AS grantee ON grantee.oid = privilege.grantee
         WHERE namespace.nspname = 'gmi'
           AND grantee.rolname = 'gmi_auth_function_owner'
        UNION ALL
        SELECT relation.relname, privilege.privilege_type
          FROM pg_catalog.pg_attribute AS attribute
          JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
          JOIN pg_catalog.pg_namespace AS namespace
            ON namespace.oid = relation.relnamespace
          CROSS JOIN LATERAL pg_catalog.aclexplode(attribute.attacl) AS privilege
          JOIN pg_catalog.pg_roles AS grantee ON grantee.oid = privilege.grantee
         WHERE namespace.nspname = 'gmi'
           AND grantee.rolname = 'gmi_auth_function_owner'
         GROUP BY relation.relname, privilege.privilege_type
      ) AS acl_groups;
    auth_function_owner_acl_group_count :=
        direct_auth_function_owner_acl_group_count + 10;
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
           LIKE '%session_rotated%'
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           NOT LIKE '%all_sessions_revoked%';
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
    IF version_row_count <> 1 OR version_value <> 'g16t0010'
       OR table_count <> 6 OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 11
       OR new_function_count <> 0 OR auth_runtime_execute_count <> 9
       OR direct_auth_function_owner_acl_group_count <> 17
       OR auth_function_owner_acl_group_count <> 27
       OR predecessor_audit_constraint_count <> 5
       OR provider_constraint_count <> 1
       OR NOT EXISTS (
           SELECT 1
             FROM pg_catalog.pg_class AS relation
             JOIN pg_catalog.pg_namespace AS namespace
               ON namespace.oid = relation.relnamespace
            WHERE namespace.nspname = 'gmi'
              AND relation.relname = 'application_sessions'
              AND pg_catalog.has_table_privilege(
                  'gmi_authenticated_runtime', relation.oid, 'SELECT'
              )
       )
       OR NOT EXISTS (
           SELECT 1
             FROM pg_catalog.pg_attribute AS attribute
             JOIN pg_catalog.pg_class AS relation
               ON relation.oid = attribute.attrelid
             JOIN pg_catalog.pg_namespace AS namespace
               ON namespace.oid = relation.relnamespace
            WHERE namespace.nspname = 'gmi'
              AND relation.relname = 'application_sessions'
              AND attribute.attname = 'session_token_hash'
              AND pg_catalog.has_column_privilege(
                  'gmi_authenticated_runtime', relation.oid,
                  attribute.attnum, 'UPDATE'
              )
       )
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16v upgrade precondition failed';
    END IF;
END;
$g16v_upgrade_preconditions$;
"""


_REVOKE_ONE_FUNCTION = """
CREATE FUNCTION gmi.revoke_one_other_own_application_session(
    p_expected_user_id uuid,
    p_current_session_id uuid,
    p_current_session_token_hash bytea,
    p_target_session_id uuid,
    p_user_session_set_lock_key bigint,
    p_observed_at timestamptz,
    p_session_revoked_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    user_id uuid,
    session_id uuid,
    revoked_at timestamptz,
    revocation_reason text
)
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16v_revoke_one$
DECLARE
    account gmi.users%ROWTYPE;
    current_session gmi.application_sessions%ROWTYPE;
    target_session gmi.application_sessions%ROWTYPE;
    future_time_present boolean;
    audit_id_collision boolean;
    event_lock_key bigint;
    updated_count integer;
BEGIN
    IF octet_length(p_current_session_token_hash) <> 32
       OR NOT isfinite(p_observed_at)
       OR p_observed_at > transaction_timestamp() + INTERVAL '5 minutes' THEN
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
       AND candidate.user_id = p_expected_user_id
     FOR UPDATE;

    IF account.user_id IS NULL OR account.status <> 'active'
       OR current_session.session_id IS NULL
       OR current_session.session_token_hash
            IS DISTINCT FROM p_current_session_token_hash
       OR current_session.revoked_at IS NOT NULL
       OR current_session.idle_expires_at <= p_observed_at
       OR current_session.absolute_expires_at <= p_observed_at
       OR p_observed_at < current_session.last_seen_at THEN
        RETURN QUERY SELECT 'unavailable'::text, NULL::uuid, NULL::uuid,
            NULL::timestamptz, NULL::text;
        RETURN;
    END IF;

    SELECT EXISTS (
        SELECT 1 FROM gmi.application_sessions AS own_session
         WHERE own_session.user_id = p_expected_user_id
           AND (own_session.created_at > p_observed_at
                OR own_session.last_seen_at > p_observed_at)
    ) INTO future_time_present;
    IF future_time_present THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    SELECT candidate.* INTO target_session
      FROM gmi.application_sessions AS candidate
     WHERE candidate.session_id = p_target_session_id
       AND candidate.user_id = p_expected_user_id
       AND candidate.session_id <> p_current_session_id
       AND candidate.revoked_at IS NULL
       AND candidate.idle_expires_at > p_observed_at
       AND candidate.absolute_expires_at > p_observed_at
     FOR UPDATE;
    IF target_session.session_id IS NULL THEN
        RETURN QUERY SELECT 'unavailable'::text, NULL::uuid, NULL::uuid,
            NULL::timestamptz, NULL::text;
        RETURN;
    END IF;

    event_lock_key := ('x' || substring(replace(
        p_session_revoked_event_id::text, '-', ''
    ) FROM 1 FOR 16))::bit(64)::bigint;
    PERFORM pg_catalog.pg_advisory_xact_lock(event_lock_key);
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id = p_session_revoked_event_id
    ) INTO audit_id_collision;
    IF audit_id_collision THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    BEGIN
        UPDATE gmi.application_sessions AS session_row
           SET revoked_at = p_observed_at,
               revocation_reason = 'user_revoked_session'
         WHERE session_row.session_id = p_target_session_id
           AND session_row.user_id = p_expected_user_id
           AND session_row.session_id <> p_current_session_id
           AND session_row.revoked_at IS NULL
           AND session_row.idle_expires_at > p_observed_at
           AND session_row.absolute_expires_at > p_observed_at
         RETURNING session_row.* INTO target_session;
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
            p_session_revoked_event_id, p_observed_at,
            'session_revoked', 'succeeded', 'user_revoked_session',
            NULL, 'auth0', NULL, p_correlation_id, p_expected_user_id,
            NULL, p_target_session_id
        );
    EXCEPTION
        WHEN unique_violation THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END;
    RETURN QUERY SELECT 'revoked'::text, target_session.user_id,
        target_session.session_id, target_session.revoked_at,
        target_session.revocation_reason::text;
END;
$g16v_revoke_one$;
REVOKE EXECUTE ON FUNCTION gmi.revoke_one_other_own_application_session(
    uuid, uuid, bytea, uuid, bigint, timestamptz, uuid, uuid
) FROM PUBLIC;
"""


_REVOKE_ALL_FUNCTION = """
CREATE FUNCTION gmi.revoke_all_application_sessions(
    p_expected_user_id uuid,
    p_current_session_id uuid,
    p_current_session_token_hash bytea,
    p_user_session_set_lock_key bigint,
    p_observed_at timestamptz,
    p_all_sessions_revoked_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    user_id uuid,
    revoked_at timestamptz,
    revoked_count integer
)
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
STRICT
SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g16v_revoke_all$
DECLARE
    account gmi.users%ROWTYPE;
    current_session gmi.application_sessions%ROWTYPE;
    future_time_present boolean;
    active_session_ids uuid[];
    active_count integer;
    current_count integer;
    audit_id_collision boolean;
    event_lock_key bigint;
    updated_count integer;
BEGIN
    IF octet_length(p_current_session_token_hash) <> 32
       OR NOT isfinite(p_observed_at)
       OR p_observed_at > transaction_timestamp() + INTERVAL '5 minutes' THEN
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
       AND candidate.user_id = p_expected_user_id
     FOR UPDATE;

    IF account.user_id IS NULL OR account.status <> 'active'
       OR current_session.session_id IS NULL
       OR current_session.session_token_hash
            IS DISTINCT FROM p_current_session_token_hash
       OR current_session.revoked_at IS NOT NULL
       OR current_session.idle_expires_at <= p_observed_at
       OR current_session.absolute_expires_at <= p_observed_at
       OR p_observed_at < current_session.last_seen_at THEN
        RETURN QUERY SELECT 'unavailable'::text, NULL::uuid,
            NULL::timestamptz, NULL::integer;
        RETURN;
    END IF;

    SELECT EXISTS (
        SELECT 1 FROM gmi.application_sessions AS own_session
         WHERE own_session.user_id = p_expected_user_id
           AND (own_session.created_at > p_observed_at
                OR own_session.last_seen_at > p_observed_at)
    ) INTO future_time_present;
    IF future_time_present THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    SELECT array_agg(locked.session_id ORDER BY locked.session_id),
           count(*)::integer,
           count(*) FILTER (
               WHERE locked.session_id = p_current_session_id
           )::integer
      INTO active_session_ids, active_count, current_count
      FROM (
        SELECT candidate.session_id
          FROM gmi.application_sessions AS candidate
         WHERE candidate.user_id = p_expected_user_id
           AND candidate.revoked_at IS NULL
           AND candidate.idle_expires_at > p_observed_at
           AND candidate.absolute_expires_at > p_observed_at
         ORDER BY candidate.session_id ASC
         FOR UPDATE
      ) AS locked;
    IF active_count NOT BETWEEN 1 AND 10 OR current_count <> 1 THEN
        RAISE EXCEPTION 'auth persistence input rejected' USING ERRCODE = '23514';
    END IF;

    event_lock_key := ('x' || substring(replace(
        p_all_sessions_revoked_event_id::text, '-', ''
    ) FROM 1 FOR 16))::bit(64)::bigint;
    PERFORM pg_catalog.pg_advisory_xact_lock(event_lock_key);
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events AS audit
         WHERE audit.security_audit_event_id = p_all_sessions_revoked_event_id
    ) INTO audit_id_collision;
    IF audit_id_collision THEN
        RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END IF;

    BEGIN
        UPDATE gmi.application_sessions AS session_row
           SET revoked_at = p_observed_at,
               revocation_reason = 'user_revoked_all_sessions'
         WHERE session_row.session_id = ANY(active_session_ids)
           AND session_row.user_id = p_expected_user_id
           AND session_row.revoked_at IS NULL
           AND session_row.idle_expires_at > p_observed_at
           AND session_row.absolute_expires_at > p_observed_at;
        GET DIAGNOSTICS updated_count = ROW_COUNT;
        IF updated_count <> active_count THEN
            RAISE EXCEPTION 'auth persistence input rejected'
                USING ERRCODE = '23514';
        END IF;
        INSERT INTO gmi.security_audit_events (
            security_audit_event_id, occurred_at, event_name, outcome,
            reason_code, authorization_attempt_id, provider_alias, intent,
            correlation_id, subject_user_id, external_identity_id,
            application_session_id
        ) VALUES (
            p_all_sessions_revoked_event_id, p_observed_at,
            'all_sessions_revoked', 'succeeded', 'user_revoked_all_sessions',
            NULL, 'auth0', NULL, p_correlation_id, p_expected_user_id,
            NULL, NULL
        );
    EXCEPTION
        WHEN unique_violation THEN
            RAISE EXCEPTION 'auth persistence conflict' USING ERRCODE = '23505';
    END;
    RETURN QUERY SELECT 'revoked'::text, p_expected_user_id,
        p_observed_at, active_count;
END;
$g16v_revoke_all$;
REVOKE EXECUTE ON FUNCTION gmi.revoke_all_application_sessions(
    uuid, uuid, bytea, bigint, timestamptz, uuid, uuid
) FROM PUBLIC;
"""


def upgrade() -> None:
    """Install the exact uncomposed owner-session management boundary."""

    _assert_predecessor_hashes()
    _execute(_UPGRADE_PRECONDITIONS)
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;

SET LOCAL ROLE gmi_auth_function_owner;
DO $g16v_locked_preconditions$
DECLARE
    unexpected_marker_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events
         WHERE event_name = 'all_sessions_revoked'
            OR (event_name = 'session_revoked'
                AND reason_code = 'user_revoked_session')
    ) OR EXISTS (
        SELECT 1 FROM gmi.application_sessions
         WHERE revocation_reason IN (
             'user_revoked_session', 'user_revoked_all_sessions'
         )
    ) INTO unexpected_marker_present;
    IF unexpected_marker_present THEN
        RAISE EXCEPTION 'g16v locked data precondition failed';
    END IF;
END;
$g16v_locked_preconditions$;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(_TARGET_AUDIT_CONSTRAINTS)
    _execute(
        """
REVOKE SELECT ON TABLE gmi.application_sessions
FROM gmi_authenticated_runtime;
REVOKE UPDATE (
    session_token_hash, last_seen_at, idle_expires_at, revoked_at,
    revocation_reason, rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions FROM gmi_authenticated_runtime;
GRANT SELECT (
    session_id, user_id, created_at, last_seen_at, idle_expires_at,
    absolute_expires_at, revoked_at, safe_client_metadata
) ON TABLE gmi.application_sessions TO gmi_authenticated_runtime;
"""
    )
    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(_REVOKE_ONE_FUNCTION)
    _execute(_REVOKE_ALL_FUNCTION)
    _execute(
        """
GRANT EXECUTE ON FUNCTION gmi.revoke_one_other_own_application_session(
    uuid, uuid, bytea, uuid, bigint, timestamptz, uuid, uuid
) TO gmi_auth_runtime;
GRANT EXECUTE ON FUNCTION gmi.revoke_all_application_sessions(
    uuid, uuid, bytea, bigint, timestamptz, uuid, uuid
) TO gmi_auth_runtime;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
DO $g16v_upgrade_final_state$
DECLARE
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    exact_function_count integer;
    public_execute_count integer;
    auth_runtime_execute_count integer;
    safe_select_count integer;
    authenticated_update_count integer;
    target_audit_constraint_count integer;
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
    SELECT count(*) INTO exact_function_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND ((proc.proname = 'revoke_one_other_own_application_session'
             AND pg_catalog.oidvectortypes(proc.proargtypes) =
                 'uuid, uuid, bytea, uuid, bigint, timestamp with time zone, uuid, uuid'
             AND pg_catalog.pg_get_function_result(proc.oid) =
                 'TABLE(outcome text, user_id uuid, session_id uuid, '
                 'revoked_at timestamp with time zone, revocation_reason text)')
         OR (proc.proname = 'revoke_all_application_sessions'
             AND pg_catalog.oidvectortypes(proc.proargtypes) =
                 'uuid, uuid, bytea, bigint, timestamp with time zone, uuid, uuid'
             AND pg_catalog.pg_get_function_result(proc.oid) =
                 'TABLE(outcome text, user_id uuid, revoked_at '
                 'timestamp with time zone, revoked_count integer)'))
       AND pg_catalog.pg_get_userbyid(proc.proowner) = 'gmi_auth_function_owner'
       AND proc.prosecdef AND proc.provolatile = 'v'
       AND proc.proparallel = 'u' AND proc.proisstrict
       AND NOT proc.proleakproof
       AND proc.proconfig = ARRAY['search_path=pg_catalog, gmi, pg_temp'];
    SELECT count(*) INTO public_execute_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname IN ('revoke_one_other_own_application_session',
                            'revoke_all_application_sessions')
       AND pg_catalog.has_function_privilege('public', proc.oid, 'EXECUTE');
    SELECT count(*) INTO auth_runtime_execute_count
      FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND pg_catalog.has_function_privilege(
           'gmi_auth_runtime', proc.oid, 'EXECUTE'
       );
    SELECT count(*) INTO safe_select_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'application_sessions'
       AND attribute.attname IN ('session_id', 'user_id', 'created_at',
           'last_seen_at', 'idle_expires_at', 'absolute_expires_at',
           'revoked_at', 'safe_client_metadata')
       AND pg_catalog.has_column_privilege(
           'gmi_authenticated_runtime', relation.oid, attribute.attnum, 'SELECT'
       );
    SELECT count(*) INTO authenticated_update_count
      FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'application_sessions'
       AND pg_catalog.has_column_privilege(
           'gmi_authenticated_runtime', relation.oid, attribute.attnum, 'UPDATE'
       );
    SELECT count(*) INTO target_audit_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname IN ('ck_security_audit_events_name',
           'ck_security_audit_events_reason', 'ck_security_audit_events_intent',
           'ck_security_audit_events_attempt',
           'ck_security_audit_events_subject_links')
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           LIKE '%all_sessions_revoked%';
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
       OR policy_count <> 25 OR function_count <> 13
       OR exact_function_count <> 2 OR public_execute_count <> 0
       OR auth_runtime_execute_count <> 11 OR safe_select_count <> 8
       OR authenticated_update_count <> 0
       OR pg_catalog.has_table_privilege(
           'gmi_authenticated_runtime', 'gmi.application_sessions', 'SELECT'
       )
       OR target_audit_constraint_count <> 5
       OR provider_constraint_count <> 1 THEN
        RAISE EXCEPTION 'g16v final-state verification failed';
    END IF;
END;
$g16v_upgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Restore exact G16U state only when G16W history is absent."""

    _assert_predecessor_hashes()
    _execute(
        """
DO $g16v_downgrade_preconditions$
DECLARE
    version_row_count integer;
    version_value text;
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    exact_function_count integer;
    auth_runtime_execute_count integer;
    target_audit_constraint_count integer;
    dependency_present boolean;
BEGIN
    IF current_user <> session_user THEN
        RAISE EXCEPTION 'g16v downgrade requires the session role';
    END IF;
    SELECT count(*), min(version_num)
      INTO version_row_count, version_value FROM public.gmi_alembic_version;
    SELECT count(*) INTO table_count FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p');
    SELECT count(*) INTO column_count FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p')
       AND attribute.attnum > 0 AND NOT attribute.attisdropped;
    SELECT count(*) INTO index_count FROM pg_catalog.pg_index AS index_entry
      JOIN pg_catalog.pg_class AS relation ON relation.oid = index_entry.indrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO policy_count FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO function_count FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO exact_function_count FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname IN ('revoke_one_other_own_application_session',
                            'revoke_all_application_sessions')
       AND pg_catalog.pg_get_userbyid(proc.proowner) = 'gmi_auth_function_owner'
       AND proc.prosecdef AND proc.provolatile = 'v'
       AND proc.proparallel = 'u' AND proc.proisstrict
       AND NOT proc.proleakproof
       AND proc.proconfig = ARRAY['search_path=pg_catalog, gmi, pg_temp'];
    SELECT count(*) INTO auth_runtime_execute_count FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND pg_catalog.has_function_privilege(
           'gmi_auth_runtime', proc.oid, 'EXECUTE'
       );
    SELECT count(*) INTO target_audit_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname IN ('ck_security_audit_events_name',
           'ck_security_audit_events_reason', 'ck_security_audit_events_intent',
           'ck_security_audit_events_attempt',
           'ck_security_audit_events_subject_links')
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           LIKE '%all_sessions_revoked%';
    SELECT EXISTS (
        SELECT 1 FROM pg_catalog.pg_depend AS dependency
         WHERE dependency.refobjid IN (
             SELECT proc.oid FROM pg_catalog.pg_proc AS proc
             JOIN pg_catalog.pg_namespace AS namespace
               ON namespace.oid = proc.pronamespace
             WHERE namespace.nspname = 'gmi'
               AND proc.proname IN ('revoke_one_other_own_application_session',
                                    'revoke_all_application_sessions')
         ) AND dependency.deptype NOT IN ('i', 'e')
    ) INTO dependency_present;
    IF version_row_count <> 1 OR version_value <> 'g16v0011'
       OR table_count <> 6 OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 13
       OR exact_function_count <> 2 OR auth_runtime_execute_count <> 11
       OR target_audit_constraint_count <> 5 OR dependency_present
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       ) THEN
        RAISE EXCEPTION 'g16v downgrade precondition failed';
    END IF;
END;
$g16v_downgrade_preconditions$;
"""
    )
    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
DO $g16v_downgrade_prelock_guard$
DECLARE
    incompatible_history_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events
         WHERE event_name = 'all_sessions_revoked'
            OR (event_name = 'session_revoked'
                AND reason_code = 'user_revoked_session')
    ) OR EXISTS (
        SELECT 1 FROM gmi.application_sessions
         WHERE revocation_reason IN (
             'user_revoked_session', 'user_revoked_all_sessions'
         )
    ) INTO incompatible_history_present;
    IF incompatible_history_present THEN
        RAISE EXCEPTION 'g16v downgrade compatibility guard failed';
    END IF;
END;
$g16v_downgrade_prelock_guard$;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;
LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;
SET LOCAL ROLE gmi_auth_function_owner;
DO $g16v_downgrade_locked_guard$
DECLARE
    incompatible_history_present boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM gmi.security_audit_events
         WHERE event_name = 'all_sessions_revoked'
            OR (event_name = 'session_revoked'
                AND reason_code = 'user_revoked_session')
    ) OR EXISTS (
        SELECT 1 FROM gmi.application_sessions
         WHERE revocation_reason IN (
             'user_revoked_session', 'user_revoked_all_sessions'
         )
    ) INTO incompatible_history_present;
    IF incompatible_history_present THEN
        RAISE EXCEPTION 'g16v downgrade compatibility guard failed';
    END IF;
END;
$g16v_downgrade_locked_guard$;
"""
    )
    _execute("SET LOCAL ROLE gmi_auth_function_owner")
    _execute(
        """
REVOKE EXECUTE ON FUNCTION gmi.revoke_one_other_own_application_session(
    uuid, uuid, bytea, uuid, bigint, timestamptz, uuid, uuid
) FROM gmi_auth_runtime;
REVOKE EXECUTE ON FUNCTION gmi.revoke_all_application_sessions(
    uuid, uuid, bytea, bigint, timestamptz, uuid, uuid
) FROM gmi_auth_runtime;
DROP FUNCTION gmi.revoke_one_other_own_application_session(
    uuid, uuid, bytea, uuid, bigint, timestamptz, uuid, uuid
) RESTRICT;
DROP FUNCTION gmi.revoke_all_application_sessions(
    uuid, uuid, bytea, bigint, timestamptz, uuid, uuid
) RESTRICT;
"""
    )
    _execute("SET LOCAL ROLE gmi_schema_owner")
    _execute(
        """
REVOKE SELECT (
    session_id, user_id, created_at, last_seen_at, idle_expires_at,
    absolute_expires_at, revoked_at, safe_client_metadata
) ON TABLE gmi.application_sessions FROM gmi_authenticated_runtime;
GRANT SELECT ON TABLE gmi.application_sessions TO gmi_authenticated_runtime;
GRANT UPDATE (
    session_token_hash, last_seen_at, idle_expires_at, revoked_at,
    revocation_reason, rotation_counter, safe_client_metadata
) ON TABLE gmi.application_sessions TO gmi_authenticated_runtime;
"""
    )
    _execute(_PREDECESSOR_AUDIT_CONSTRAINTS)
    _execute(
        """
DO $g16v_downgrade_final_state$
DECLARE
    table_count integer;
    column_count integer;
    index_count integer;
    policy_count integer;
    function_count integer;
    removed_function_count integer;
    auth_runtime_execute_count integer;
    predecessor_audit_constraint_count integer;
BEGIN
    SELECT count(*) INTO table_count FROM pg_catalog.pg_class AS relation
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p');
    SELECT count(*) INTO column_count FROM pg_catalog.pg_attribute AS attribute
      JOIN pg_catalog.pg_class AS relation ON relation.oid = attribute.attrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi' AND relation.relkind IN ('r', 'p')
       AND attribute.attnum > 0 AND NOT attribute.attisdropped;
    SELECT count(*) INTO index_count FROM pg_catalog.pg_index AS index_entry
      JOIN pg_catalog.pg_class AS relation ON relation.oid = index_entry.indrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO policy_count FROM pg_catalog.pg_policy AS policy
      JOIN pg_catalog.pg_class AS relation ON relation.oid = policy.polrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO function_count FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi';
    SELECT count(*) INTO removed_function_count FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND proc.proname IN ('revoke_one_other_own_application_session',
                            'revoke_all_application_sessions');
    SELECT count(*) INTO auth_runtime_execute_count FROM pg_catalog.pg_proc AS proc
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = proc.pronamespace
     WHERE namespace.nspname = 'gmi'
       AND pg_catalog.has_function_privilege(
           'gmi_auth_runtime', proc.oid, 'EXECUTE'
       );
    SELECT count(*) INTO predecessor_audit_constraint_count
      FROM pg_catalog.pg_constraint AS constraint_row
      JOIN pg_catalog.pg_class AS relation
        ON relation.oid = constraint_row.conrelid
      JOIN pg_catalog.pg_namespace AS namespace
        ON namespace.oid = relation.relnamespace
     WHERE namespace.nspname = 'gmi'
       AND relation.relname = 'security_audit_events'
       AND constraint_row.conname IN ('ck_security_audit_events_name',
           'ck_security_audit_events_reason', 'ck_security_audit_events_intent',
           'ck_security_audit_events_attempt',
           'ck_security_audit_events_subject_links')
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           LIKE '%session_rotated%'
       AND pg_catalog.pg_get_constraintdef(constraint_row.oid)
           NOT LIKE '%all_sessions_revoked%';
    IF table_count <> 6 OR column_count <> 69 OR index_count <> 31
       OR policy_count <> 25 OR function_count <> 11
       OR removed_function_count <> 0 OR auth_runtime_execute_count <> 9
       OR predecessor_audit_constraint_count <> 5
       OR NOT pg_catalog.has_table_privilege(
           'gmi_authenticated_runtime', 'gmi.application_sessions', 'SELECT'
       )
       OR NOT pg_catalog.has_column_privilege(
           'gmi_authenticated_runtime', 'gmi.application_sessions',
           'session_token_hash', 'UPDATE'
       ) THEN
        RAISE EXCEPTION 'g16v downgrade final-state verification failed';
    END IF;
END;
$g16v_downgrade_final_state$;
"""
    )
    _execute("SET LOCAL ROLE NONE")

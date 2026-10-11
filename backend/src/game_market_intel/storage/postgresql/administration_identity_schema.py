"""Restricted administration identity, challenge and assurance persistence.

Installed only by a controlled successor migration. No administrator, database
login, capability grant or public-account parameter is activated here.
"""

TABLES = (
    "administration_grants",
    "administration_challenges",
    "administration_assurances",
    "administration_audit",
)

DDL = """
CREATE TABLE gmi.administration_grants (
    user_id uuid PRIMARY KEY REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    external_identity_id uuid NOT NULL
        REFERENCES gmi.external_identities(external_identity_id) ON DELETE RESTRICT,
    issuer_sha256 text NOT NULL CHECK(issuer_sha256 ~ '^[0-9a-f]{64}$'),
    subject_sha256 text NOT NULL CHECK(subject_sha256 ~ '^[0-9a-f]{64}$'),
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 2147483647),
    capabilities text[] NOT NULL CHECK(capabilities IN (
        ARRAY[]::text[],ARRAY['observe'],
        ARRAY['adjust_allowance','observe'],ARRAY['manual_recovery','observe'],
        ARRAY['adjust_allowance','manual_recovery','observe'])),
    changed_at timestamptz NOT NULL CHECK(isfinite(changed_at))
);
CREATE TABLE gmi.administration_challenges (
    owner_user_id uuid PRIMARY KEY REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    -- Retain the binding without preventing expiry of temporary OIDC records.
    authorization_attempt_id uuid NOT NULL UNIQUE,
    initiation_request_id uuid NOT NULL UNIQUE,
    prior_session_id uuid NOT NULL
        REFERENCES gmi.application_sessions(session_id) ON DELETE RESTRICT,
    grant_revision integer NOT NULL CHECK(grant_revision>0),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    expires_at timestamptz NOT NULL CHECK(isfinite(expires_at)
        AND expires_at>created_at AND expires_at<=created_at+interval '5 minutes'),
    completed_session_id uuid UNIQUE
        REFERENCES gmi.application_sessions(session_id) ON DELETE RESTRICT,
    completion_request_id uuid UNIQUE,
    CHECK((completed_session_id IS NULL)=(completion_request_id IS NULL))
);
CREATE TABLE gmi.administration_assurances (
    session_id uuid PRIMARY KEY
        REFERENCES gmi.application_sessions(session_id) ON DELETE RESTRICT,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    authorization_attempt_id uuid NOT NULL UNIQUE,
    grant_revision integer NOT NULL CHECK(grant_revision>0),
    authenticated_at timestamptz NOT NULL CHECK(isfinite(authenticated_at)),
    verified_at timestamptz NOT NULL CHECK(isfinite(verified_at)
        AND verified_at>=authenticated_at),
    expires_at timestamptz NOT NULL CHECK(isfinite(expires_at)
        AND expires_at>verified_at)
);
CREATE TABLE gmi.administration_audit (
    request_id uuid PRIMARY KEY,
    actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    subject_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    kind text NOT NULL CHECK(kind IN (
        'access_read','allowance_read','incident_acknowledged',
        'incident_attention_acknowledged',
        'reauthentication_started','reauthentication_completed')),
    observed_at timestamptz NOT NULL CHECK(isfinite(observed_at)),
    basis jsonb NOT NULL CHECK(jsonb_typeof(basis)='object'
        AND octet_length(basis::text)<=4096)
);
CREATE INDEX administration_assurances_owner
    ON gmi.administration_assurances(owner_user_id,expires_at);
CREATE INDEX administration_audit_actor
    ON gmi.administration_audit(actor_user_id,observed_at,request_id);
"""

IDENTITY = """
CREATE FUNCTION gmi.administration_identity(p_actor uuid)
RETURNS gmi.administration_grants
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin$
DECLARE item gmi.administration_grants%ROWTYPE; stamp timestamptz;
BEGIN
    IF p_actor IS NULL
       OR NULLIF(current_setting('app.password_session_id',true),'') IS NULL
       OR gmi.password_policy_lock() IS DISTINCT FROM true
       OR gmi.password_business_guard(p_actor) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Administration access denied.' USING ERRCODE='42501'; END IF;
    -- The password guard holds policy -> owner -> current-session locks.
    -- Grant mutation must acquire that owner before its grant row as well.
    PERFORM user_id FROM gmi.users WHERE user_id=p_actor
        AND role='operator_admin' AND status='active' AND deleted_at IS NULL;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Administration access denied.' USING ERRCODE='42501';
    END IF;
    stamp:=clock_timestamp();
    PERFORM session_id FROM gmi.application_sessions WHERE user_id=p_actor
        AND session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid
        AND session_token_hash=decode(NULLIF(
            current_setting('app.password_credential_digest',true),''),'hex')
        AND revoked_at IS NULL AND idle_expires_at>stamp
        AND absolute_expires_at>stamp;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Administration access denied.' USING ERRCODE='42501';
    END IF;
    SELECT * INTO item FROM gmi.administration_grants
        WHERE user_id=p_actor FOR SHARE;
    IF item.user_id IS NULL OR NOT 'observe'=ANY(item.capabilities)
        OR item.changed_at>stamp THEN
        RAISE EXCEPTION 'Administration access denied.' USING ERRCODE='42501';
    END IF;
    PERFORM external_identity_id FROM gmi.external_identities
        WHERE user_id=p_actor AND external_identity_id=item.external_identity_id
        AND encode(sha256(convert_to(issuer,'UTF8')),'hex')=item.issuer_sha256
        AND encode(sha256(convert_to(subject,'UTF8')),'hex')=item.subject_sha256;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Administration access denied.' USING ERRCODE='42501';
    END IF;
    RETURN item;
END $admin$;
"""

AUDIT = """
CREATE FUNCTION gmi.administration_record(p_request uuid,p_actor uuid,p_kind text,
    p_basis jsonb) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin$
DECLARE existing gmi.administration_audit%ROWTYPE;
BEGIN
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Administration request invalid.'; END IF;
    INSERT INTO gmi.administration_audit
        (request_id,actor_user_id,subject_user_id,kind,observed_at,basis)
        VALUES(p_request,p_actor,p_actor,p_kind,clock_timestamp(),p_basis)
        ON CONFLICT DO NOTHING;
    IF FOUND THEN RETURN true; END IF;
    SELECT * INTO existing FROM gmi.administration_audit WHERE request_id=p_request;
    IF existing.actor_user_id IS DISTINCT FROM p_actor
        OR existing.subject_user_id IS DISTINCT FROM p_actor
        OR existing.kind IS DISTINCT FROM p_kind
        OR existing.basis IS DISTINCT FROM p_basis
    THEN RAISE EXCEPTION 'Administration request conflict.'; END IF;
    RETURN false;
END $admin$;
"""

GUARD = """
CREATE FUNCTION gmi.administration_guard(p_actor uuid,p_capability text)
RETURNS gmi.administration_grants
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin$
DECLARE item gmi.administration_grants%ROWTYPE; stamp timestamptz;
BEGIN
    item:=gmi.administration_identity(p_actor);
    IF p_capability IS NULL OR NOT p_capability=ANY(item.capabilities) THEN
        RAISE EXCEPTION 'Administration access denied.' USING ERRCODE='42501';
    END IF;
    stamp:=clock_timestamp();
    PERFORM session_id FROM gmi.administration_assurances
        WHERE owner_user_id=p_actor
        AND session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid
        AND grant_revision=item.revision AND verified_at>=item.changed_at
        AND authenticated_at<=verified_at AND verified_at<=stamp AND expires_at>stamp
        AND (p_capability='observe' OR authenticated_at+interval '5 minutes'>stamp);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Administrator reauthentication required.'
            USING ERRCODE='42501';
    END IF;
    RETURN item;
END $admin$;
"""

READ_ACCESS = """
CREATE FUNCTION gmi.read_administration_access(p_actor uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin$
DECLARE item gmi.administration_grants%ROWTYPE; stamp timestamptz; verified boolean;
BEGIN
    item:=gmi.administration_identity(p_actor);
    stamp:=clock_timestamp();
    SELECT EXISTS(SELECT 1 FROM gmi.administration_assurances
        WHERE owner_user_id=p_actor
        AND session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid
        AND grant_revision=item.revision AND verified_at>=item.changed_at
        AND authenticated_at<=verified_at AND verified_at<=stamp AND expires_at>stamp)
        INTO verified;
    PERFORM gmi.administration_record(p_request,p_actor,'access_read',
        jsonb_build_object('grant_revision',item.revision,'reauthenticated',verified));
    RETURN jsonb_build_object('capabilities',item.capabilities,
        'reauthenticated',verified);
END $admin$;
"""

BEGIN_CHALLENGE = """
CREATE FUNCTION gmi.begin_administration_challenge(p_actor uuid,p_attempt uuid,
    p_request uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin$
DECLARE item gmi.administration_grants%ROWTYPE;
    challenge gmi.administration_challenges%ROWTYPE; stamp timestamptz; created boolean;
BEGIN
    item:=gmi.administration_identity(p_actor);
    stamp:=clock_timestamp();
    PERFORM authorization_attempt_id FROM gmi.oidc_authorization_attempts
        WHERE authorization_attempt_id=p_attempt AND intent='sign_in'
        AND return_destination='administration' AND created_at<=stamp
        AND expires_at>stamp AND consumed_at IS NULL
        AND completed_at IS NULL AND failed_at IS NULL;
    IF NOT FOUND THEN RAISE EXCEPTION 'Administrator challenge refused.'; END IF;
    created:=gmi.administration_record(p_request,p_actor,'reauthentication_started',
        jsonb_build_object('attempt_id',p_attempt,'grant_revision',item.revision));
    IF created THEN
        IF EXISTS(SELECT 1 FROM gmi.administration_challenges
            WHERE owner_user_id=p_actor AND authorization_attempt_id=p_attempt) THEN
            RAISE EXCEPTION 'Administrator challenge request conflict.';
        END IF;
        INSERT INTO gmi.administration_challenges(owner_user_id,
            authorization_attempt_id,initiation_request_id,prior_session_id,
            grant_revision,created_at,expires_at)
            VALUES(p_actor,p_attempt,p_request,
                NULLIF(current_setting('app.password_session_id',true),'')::uuid,
                item.revision,stamp,stamp+interval '5 minutes')
            ON CONFLICT(owner_user_id) DO UPDATE SET
                authorization_attempt_id=EXCLUDED.authorization_attempt_id,
                initiation_request_id=EXCLUDED.initiation_request_id,
                prior_session_id=EXCLUDED.prior_session_id,
                grant_revision=EXCLUDED.grant_revision,
                created_at=EXCLUDED.created_at,expires_at=EXCLUDED.expires_at,
                completed_session_id=NULL,completion_request_id=NULL;
    END IF;
    SELECT * INTO challenge FROM gmi.administration_challenges
        WHERE owner_user_id=p_actor;
    IF challenge.authorization_attempt_id IS DISTINCT FROM p_attempt
       OR challenge.initiation_request_id IS DISTINCT FROM p_request
       OR challenge.grant_revision IS DISTINCT FROM item.revision
       OR challenge.prior_session_id IS DISTINCT FROM
           NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR challenge.expires_at<=stamp OR challenge.completed_session_id IS NOT NULL
    THEN RAISE EXCEPTION 'Administrator challenge refused.'; END IF;
    RETURN jsonb_build_object('authorization_attempt_id',p_attempt,
        'created_at',challenge.created_at,'expires_at',challenge.expires_at);
END $admin$;
"""

COMPLETE = """
CREATE FUNCTION gmi.complete_administration_challenge(p_actor uuid,p_attempt uuid,
    p_request uuid,p_auth_time bigint) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin$
DECLARE item gmi.administration_grants%ROWTYPE;
    challenge gmi.administration_challenges%ROWTYPE; stamp timestamptz;
    current_session uuid; expiry timestamptz;
BEGIN
    item:=gmi.administration_identity(p_actor);
    current_session:=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    SELECT * INTO challenge FROM gmi.administration_challenges
        WHERE owner_user_id=p_actor FOR UPDATE;
    stamp:=clock_timestamp();
    IF challenge.authorization_attempt_id IS DISTINCT FROM p_attempt
        OR challenge.grant_revision IS DISTINCT FROM item.revision
        OR challenge.created_at>stamp OR challenge.expires_at<=stamp
        OR challenge.prior_session_id=current_session
        OR p_auth_time IS NULL
        OR p_auth_time<floor(extract(epoch FROM challenge.created_at))
        OR p_auth_time>extract(epoch FROM stamp)
        OR to_timestamp(p_auth_time)+interval '5 minutes'<=stamp
    THEN RAISE EXCEPTION 'Administrator reauthentication refused.'; END IF;
    -- Completed ordinary sign-in must link the exact owner, identity and new session.
    PERFORM authorization_attempt_id FROM gmi.oidc_authorization_attempts
        WHERE authorization_attempt_id=p_attempt AND intent='sign_in'
        AND return_destination='administration' AND completed_at IS NOT NULL
        AND failed_at IS NULL AND sign_in_user_id=p_actor
        AND sign_in_external_identity_id=item.external_identity_id
        AND sign_in_session_id=current_session;
    IF NOT FOUND THEN RAISE EXCEPTION 'Administrator reauthentication refused.'; END IF;
    PERFORM session_id FROM gmi.password_session_evidence
        WHERE session_id=current_session AND owner_user_id=p_actor
        AND authorization_attempt_id=p_attempt AND auth_time=p_auth_time;
    IF NOT FOUND THEN RAISE EXCEPTION 'Administrator reauthentication refused.'; END IF;
    -- Revocation/password change while reauthenticating invalidates the challenge.
    PERFORM s.session_id FROM gmi.application_sessions s
        JOIN gmi.password_session_evidence e ON e.session_id=s.session_id
        LEFT JOIN gmi.owner_password_security p ON p.owner_user_id=s.user_id
        WHERE s.session_id=challenge.prior_session_id AND s.user_id=p_actor
        AND s.revoked_at IS NULL AND s.idle_expires_at>stamp
        AND s.absolute_expires_at>stamp AND e.deadline>stamp
        AND (p.cutoff_second IS NULL OR e.auth_time>p.cutoff_second);
    IF NOT FOUND THEN RAISE EXCEPTION 'Administrator reauthentication refused.'; END IF;
    SELECT absolute_expires_at INTO expiry FROM gmi.application_sessions
        WHERE session_id=current_session AND user_id=p_actor;
    IF challenge.completed_session_id IS NOT NULL THEN
        IF challenge.completed_session_id<>current_session
            OR challenge.completion_request_id IS DISTINCT FROM p_request THEN
            RAISE EXCEPTION 'Administrator reauthentication refused.';
        END IF;
        RETURN EXISTS(SELECT 1 FROM gmi.administration_assurances
            WHERE session_id=current_session AND owner_user_id=p_actor
            AND authorization_attempt_id=p_attempt AND grant_revision=item.revision
            AND authenticated_at=to_timestamp(p_auth_time) AND expires_at=expiry);
    END IF;
    PERFORM gmi.administration_record(p_request,p_actor,'reauthentication_completed',
        jsonb_build_object('attempt_id',p_attempt,'grant_revision',item.revision,
            'session_id',current_session));
    INSERT INTO gmi.administration_assurances(session_id,owner_user_id,
        authorization_attempt_id,grant_revision,authenticated_at,verified_at,expires_at)
        VALUES(current_session,p_actor,p_attempt,item.revision,
            to_timestamp(p_auth_time),stamp,expiry);
    UPDATE gmi.administration_challenges SET completed_session_id=current_session,
        completion_request_id=p_request WHERE owner_user_id=p_actor;
    RETURN true;
END $admin$;
"""

FUNCTIONS = (
    ("administration_identity(uuid)", IDENTITY, False),
    ("administration_record(uuid,uuid,text,jsonb)", AUDIT, False),
    ("administration_guard(uuid,text)", GUARD, False),
    ("read_administration_access(uuid,uuid)", READ_ACCESS, True),
    ("begin_administration_challenge(uuid,uuid,uuid)", BEGIN_CHALLENGE, True),
    ("complete_administration_challenge(uuid,uuid,uuid,bigint)", COMPLETE, True),
)

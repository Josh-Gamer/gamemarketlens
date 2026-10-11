"""SC28 operator-only ordinary-account restoration, without entitlement revival."""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD

TABLE = "account_restoration_operations"
SIGNATURE = (
    "restore_disabled_ordinary_account(uuid,uuid,uuid,timestamptz,text,text,"
    "timestamptz,timestamptz)"
)
DDL = """
CREATE TABLE gmi.account_restoration_operations (
    request_id uuid PRIMARY KEY
        CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    owner_user_id uuid NOT NULL,
    disablement_id uuid NOT NULL UNIQUE
        REFERENCES gmi.account_disablement_operations(operation_id) ON DELETE RESTRICT,
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$'),
    evidence jsonb NOT NULL CHECK(jsonb_typeof(evidence)='object'
        AND octet_length(evidence::text)<=2048),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object'
        AND octet_length(receipt::text)<=2048),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at))
);
"""

RESTORE = """
CREATE FUNCTION gmi.restore_disabled_ordinary_account(p_request uuid,p_owner uuid,
    p_disablement uuid,p_updated timestamptz,p_issuer_sha256 text,p_subject_sha256 text,
    p_provider_checked_at timestamptz,p_expires_at timestamptz)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $restore$
DECLARE prior gmi.account_restoration_operations%ROWTYPE; account record;
    disabled gmi.account_disablement_operations%ROWTYPE;
    evidence_value jsonb; result jsonb; actor_hash text; stamp timestamptz;
BEGIN
__GUARD__
    IF p_owner IS NULL OR p_owner='00000000-0000-0000-0000-000000000000'::uuid
       OR p_disablement IS NULL
       OR p_updated IS NULL OR NOT isfinite(p_updated)
       OR p_issuer_sha256 IS NULL OR p_issuer_sha256 !~ '^[0-9a-f]{64}$'
       OR p_subject_sha256 IS NULL OR p_subject_sha256 !~ '^[0-9a-f]{64}$'
       OR p_provider_checked_at IS NULL OR NOT isfinite(p_provider_checked_at)
       OR p_expires_at IS NULL OR NOT isfinite(p_expires_at)
       OR p_expires_at<=p_provider_checked_at
       OR p_expires_at>p_provider_checked_at+interval '30 minutes'
    THEN RAISE EXCEPTION 'Account restoration input unavailable.'; END IF;
    -- Password/security coordination precedes configuration and global cost.
    -- The global row serializes operator changes and request-id replay. Never
    -- acquire fee or configuration locks after taking the user row.
    IF gmi.password_policy_lock() IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Account restoration security policy unavailable.'; END IF;
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Account restoration control unavailable.'; END IF;
    actor_hash:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    evidence_value:=jsonb_build_object('owner_user_id',p_owner,
        'disablement_id',p_disablement,'expected_updated_at',p_updated,
        'issuer_sha256',p_issuer_sha256,'subject_sha256',p_subject_sha256,
        'provider_checked_at',p_provider_checked_at,'expires_at',p_expires_at,
        'provider_safe',true,'reason','author_verified_request');
    SELECT * INTO prior FROM gmi.account_restoration_operations
        WHERE request_id=p_request;
    IF FOUND THEN
        IF prior.evidence IS DISTINCT FROM evidence_value
           OR prior.actor_sha256 IS DISTINCT FROM actor_hash
        THEN RAISE EXCEPTION 'Account restoration request conflict.'; END IF;
        -- Historical receipt only; even a subsequent disablement stays disabled.
        RETURN prior.receipt;
    END IF;
    stamp:=clock_timestamp();
    IF p_provider_checked_at>stamp OR p_provider_checked_at<stamp-interval '10 minutes'
       OR p_expires_at<=stamp
       OR EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
    THEN RAISE EXCEPTION 'Close idle admission within restoration window.'; END IF;
    SELECT user_id,role,status,deleted_at,updated_at INTO account FROM gmi.users
        WHERE user_id=p_owner FOR UPDATE;
    stamp:=clock_timestamp();
    IF NOT FOUND OR account.role<>'user' OR account.status<>'disabled'
       OR account.deleted_at IS NOT NULL OR account.updated_at IS DISTINCT FROM p_updated
    THEN RAISE EXCEPTION 'Account restoration state changed.'; END IF;
    IF p_expires_at<=stamp OR p_provider_checked_at<stamp-interval '10 minutes'
       OR p_updated>stamp
    THEN RAISE EXCEPTION 'Account restoration window expired after lock.'; END IF;
    SELECT * INTO disabled FROM gmi.account_disablement_operations
        WHERE operation_id=p_disablement AND owner_user_id=p_owner
            AND action='disable_preserve_data' AND reason='author_verified_request'
            AND outcome IN ('disabled','repaired');
    IF NOT FOUND OR EXISTS(SELECT 1 FROM gmi.account_disablement_operations
            WHERE owner_user_id=p_owner AND occurred_at>disabled.occurred_at)
       OR EXISTS(SELECT 1 FROM gmi.account_restoration_operations
            WHERE disablement_id=p_disablement)
    THEN RAISE EXCEPTION 'Account restoration disablement mismatch.'; END IF;
    IF (SELECT count(*) FROM gmi.external_identities WHERE user_id=p_owner)<>1
       OR NOT EXISTS(SELECT 1 FROM gmi.external_identities WHERE user_id=p_owner
            AND email_verified
            AND encode(sha256(convert_to(issuer,'UTF8')),'hex')=p_issuer_sha256
            AND encode(sha256(convert_to(subject,'UTF8')),'hex')=p_subject_sha256)
    THEN RAISE EXCEPTION 'Account restoration identity mismatch.'; END IF;
    -- This deliberately narrow boundary restores no paid eligibility, private
    -- membership, exemption or administrator grant. Other account cases refuse.
    IF EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner)
       OR EXISTS(SELECT 1 FROM gmi.private_research_members
            WHERE owner_user_id=p_owner AND enabled)
       OR EXISTS(SELECT 1 FROM gmi.designated_test_accounts
            WHERE owner_user_id=p_owner AND enabled)
       OR EXISTS(SELECT 1 FROM gmi.administration_grants WHERE user_id=p_owner)
       OR EXISTS(SELECT 1 FROM gmi.application_sessions
            WHERE user_id=p_owner AND revoked_at IS NULL)
    THEN RAISE EXCEPTION 'Account restoration requires separate entitlement review.';
    END IF;
    UPDATE gmi.users SET status='active',updated_at=stamp
        WHERE user_id=p_owner AND status='disabled' AND updated_at=p_updated;
    IF NOT FOUND THEN RAISE EXCEPTION 'Account restoration state changed.'; END IF;
    result:=jsonb_build_object('kind','ordinary-account-restoration-v1',
        'request_id',p_request,'owner_user_id',p_owner,'disablement_id',p_disablement,
        'outcome','restored','restored_at',stamp,'actor_sha256',actor_hash,
        'new_login_required',true,'entitlements_changed',false);
    INSERT INTO gmi.account_restoration_operations(request_id,owner_user_id,
        disablement_id,actor_sha256,evidence,receipt,occurred_at)
    VALUES(p_request,p_owner,p_disablement,actor_hash,evidence_value,result,stamp);
    RETURN result;
END $restore$;
"""  # noqa: E501 -- reviewed SQL bodies retain their exact fingerprint
RESTORE = RESTORE.replace(
    "__GUARD__", OPERATOR_GUARD.replace("Model cost calibration", "Account restoration")
)

"""Controlled identity grant changes; never callable by a browser principal.

The existing migration principal is the adoption boundary for initial grants and
revocations. Normal administration requests cannot promote themselves. Each call
keeps stable identity, expected revision, before/after state and principal audit.
"""

# Reviewed PostgreSQL literals remain byte-exact in the successor catalog.
# ruff: noqa: E501
TABLE = "administration_grant_changes"
SIGNATURE = (
    "configure_administration_grant(uuid,uuid,uuid,text,text,integer,text[],text)"
)

DDL = """
CREATE TABLE gmi.administration_grant_changes (
    request_id uuid PRIMARY KEY
        CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    target_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$'),
    request jsonb NOT NULL CHECK(jsonb_typeof(request)='object'
        AND octet_length(request::text)<=4096),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object'
        AND octet_length(receipt::text)<=4096),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at))
);
CREATE INDEX administration_grant_changes_target
    ON gmi.administration_grant_changes(target_user_id,occurred_at,request_id);
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_administration_grant(
    p_request uuid,p_target uuid,p_identity uuid,p_issuer_sha256 text,
    p_subject_sha256 text,p_expected integer,p_capabilities text[],p_reason text
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $grant$
DECLARE
    prior gmi.administration_grants%ROWTYPE;
    replay gmi.administration_grant_changes%ROWTYPE;
    principal_hash text; submitted jsonb; result jsonb; stamp timestamptz;
    target_role text; target_status text; target_deleted timestamptz;
BEGIN
    -- No web runtime membership can enter this adoption-only interface, even if
    -- a future grant accidentally exposes EXECUTE. No caller-supplied actor.
    IF NOT pg_has_role(session_user,'gmi_schema_owner','SET')
       OR NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user
           AND rolcanlogin AND NOT(rolsuper OR rolcreatedb OR rolcreaterole
               OR rolreplication OR rolbypassrls))
    THEN RAISE EXCEPTION 'Administration adoption denied.' USING ERRCODE='42501'; END IF;
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'
       OR p_target IS NULL OR p_target='00000000-0000-0000-0000-000000000000'
       OR p_identity IS NULL OR p_identity='00000000-0000-0000-0000-000000000000'
       OR p_issuer_sha256 IS NULL OR p_issuer_sha256 !~ '^[0-9a-f]{64}$'
       OR p_subject_sha256 IS NULL OR p_subject_sha256 !~ '^[0-9a-f]{64}$'
       OR p_expected IS NULL OR p_expected NOT BETWEEN 0 AND 2147483646
       OR p_reason IS NULL OR p_reason NOT IN('initial','capability_change','revoke')
       OR p_capabilities IS NULL OR p_capabilities NOT IN (
           ARRAY[]::text[],ARRAY['observe'],ARRAY['adjust_allowance','observe'],
           ARRAY['manual_recovery','observe'],
           ARRAY['adjust_allowance','manual_recovery','observe'])
       OR (p_reason='revoke') IS DISTINCT FROM (cardinality(p_capabilities)=0)
       OR (p_reason='initial') IS DISTINCT FROM (p_expected=0)
    THEN RAISE EXCEPTION 'Administration adoption input invalid.'; END IF;
    principal_hash:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    submitted:=jsonb_build_object('target_user_id',p_target,
        'external_identity_id',p_identity,'issuer_sha256',p_issuer_sha256,
        'subject_sha256',p_subject_sha256,'expected_revision',p_expected,
        'capabilities',p_capabilities,'reason',p_reason);
    -- Same lock order as ordinary password/admin paths; no execution/cost lock.
    IF gmi.password_policy_lock() IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Administration password policy unavailable.'; END IF;
    SELECT role,status,deleted_at INTO target_role,target_status,target_deleted
        FROM gmi.users WHERE user_id=p_target FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Administration target unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.administration_grants WHERE user_id=p_target FOR UPDATE;
    SELECT * INTO replay FROM gmi.administration_grant_changes WHERE request_id=p_request;
    IF FOUND THEN
        IF replay.target_user_id IS DISTINCT FROM p_target
           OR replay.actor_sha256 IS DISTINCT FROM principal_hash
           OR replay.request IS DISTINCT FROM submitted
        THEN RAISE EXCEPTION 'Administration adoption request conflict.'; END IF;
        -- Return the historical receipt, never restore its old permissions.
        RETURN replay.receipt;
    END IF;
    IF coalesce(prior.revision,0)<>p_expected
       OR (prior.user_id IS NOT NULL AND (
           prior.external_identity_id IS DISTINCT FROM p_identity
           OR prior.issuer_sha256 IS DISTINCT FROM p_issuer_sha256
           OR prior.subject_sha256 IS DISTINCT FROM p_subject_sha256))
       OR prior.capabilities IS NOT DISTINCT FROM p_capabilities
       OR (cardinality(p_capabilities)>0 AND (
           target_status<>'active' OR target_deleted IS NOT NULL))
    THEN RAISE EXCEPTION 'Administration adoption state conflict.'; END IF;
    PERFORM external_identity_id FROM gmi.external_identities
        WHERE external_identity_id=p_identity AND user_id=p_target
        AND encode(sha256(convert_to(issuer,'UTF8')),'hex')=p_issuer_sha256
        AND encode(sha256(convert_to(subject,'UTF8')),'hex')=p_subject_sha256;
    IF NOT FOUND THEN RAISE EXCEPTION 'Administration identity mismatch.'; END IF;
    stamp:=clock_timestamp();
    INSERT INTO gmi.administration_grants(user_id,external_identity_id,
        issuer_sha256,subject_sha256,revision,capabilities,changed_at)
    VALUES(p_target,p_identity,p_issuer_sha256,p_subject_sha256,p_expected+1,
        p_capabilities,stamp)
    ON CONFLICT(user_id) DO UPDATE SET revision=EXCLUDED.revision,
        capabilities=EXCLUDED.capabilities,changed_at=EXCLUDED.changed_at;
    UPDATE gmi.users SET role=CASE WHEN cardinality(p_capabilities)>0
        THEN 'operator_admin' ELSE 'user' END,
        updated_at=greatest(updated_at,stamp) WHERE user_id=p_target;
    result:=jsonb_build_object('request_id',p_request,'target_user_id',p_target,
        'previous_revision',p_expected,'next_revision',p_expected+1,
        'previous_capabilities',coalesce(prior.capabilities,ARRAY[]::text[]),
        'capabilities',p_capabilities,'previous_role',target_role,
        'role',CASE WHEN cardinality(p_capabilities)>0
            THEN 'operator_admin' ELSE 'user' END,
        'reason',p_reason,'occurred_at',stamp);
    INSERT INTO gmi.administration_grant_changes(
        request_id,target_user_id,actor_sha256,request,receipt,occurred_at)
    VALUES(p_request,p_target,principal_hash,submitted,result,stamp);
    RETURN result;
END $grant$;
"""

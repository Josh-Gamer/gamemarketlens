"""Audited ordinary membership changes without settling unrelated historical risk.

This is a migration-principal operation, never a product or administration API.
It preserves admission closure, every fee ledger and all ordinary daily policy.
"""

# Reviewed PostgreSQL literals remain byte-exact in the successor catalog.
# ruff: noqa: E501
TABLE = "ordinary_research_changes"
SIGNATURE = (
    "configure_ordinary_research(uuid,uuid,uuid,text,text,uuid,boolean,boolean,text)"
)
DDL = """
CREATE TABLE gmi.ordinary_research_changes (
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
CREATE INDEX ordinary_research_changes_target
    ON gmi.ordinary_research_changes(target_user_id,occurred_at,request_id);
ALTER TABLE gmi.ordinary_research_changes ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.ordinary_research_changes FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.ordinary_research_changes FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.ordinary_research_changes TO gmi_auth_function_owner;
CREATE POLICY ordinary_research_changes_owner ON gmi.ordinary_research_changes
    TO gmi_auth_function_owner USING(true) WITH CHECK(true);
"""
CONFIGURE = """
CREATE FUNCTION gmi.configure_ordinary_research(
    p_request uuid,p_target uuid,p_identity uuid,p_issuer_sha256 text,
    p_subject_sha256 text,p_trial uuid,p_expected boolean,p_enabled boolean,
    p_authorization text
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $ordinary$
DECLARE
    prior gmi.private_research_members%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    control gmi.research_cost_control%ROWTYPE;
    replay gmi.ordinary_research_changes%ROWTYPE;
    submitted jsonb; result jsonb; principal_hash text; stamp timestamptz;
    target_role text; target_status text; target_deleted timestamptz;
BEGIN
    IF NOT pg_has_role(session_user,'gmi_schema_owner','SET')
       OR NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user
           AND rolcanlogin AND NOT(rolsuper OR rolcreatedb OR rolcreaterole
               OR rolreplication OR rolbypassrls))
    THEN RAISE EXCEPTION 'Ordinary research adoption denied.' USING ERRCODE='42501'; END IF;
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'
       OR p_target IS NULL OR p_target='00000000-0000-0000-0000-000000000000'
       OR p_identity IS NULL OR p_identity='00000000-0000-0000-0000-000000000000'
       OR p_trial IS NULL OR p_trial='00000000-0000-0000-0000-000000000000'
       OR p_issuer_sha256 IS NULL OR p_issuer_sha256 !~ '^[0-9a-f]{64}$'
       OR p_subject_sha256 IS NULL OR p_subject_sha256 !~ '^[0-9a-f]{64}$'
       OR p_expected IS NULL OR p_enabled IS NULL OR p_expected=p_enabled
       OR p_authorization IS NULL OR p_authorization !~ '^[a-z0-9][a-z0-9_.:-]{0,159}$'
    THEN RAISE EXCEPTION 'Ordinary research adoption input invalid.'; END IF;
    principal_hash:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    submitted:=jsonb_build_object('target_user_id',p_target,
        'external_identity_id',p_identity,'issuer_sha256',p_issuer_sha256,
        'subject_sha256',p_subject_sha256,'trial_id',p_trial,
        'expected_enabled',p_expected,'enabled',p_enabled,'authorization',p_authorization);
    IF gmi.password_policy_lock() IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Ordinary research password policy unavailable.'; END IF;
    -- Same policy -> fee -> owner -> trial order as the retained product path.
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Ordinary research control unavailable.'; END IF;
    SELECT role,status,deleted_at INTO target_role,target_status,target_deleted
        FROM gmi.users WHERE user_id=p_target FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Ordinary research target unavailable.'; END IF;
    SELECT * INTO replay FROM gmi.ordinary_research_changes WHERE request_id=p_request;
    IF FOUND THEN
        IF replay.target_user_id IS DISTINCT FROM p_target
           OR replay.actor_sha256 IS DISTINCT FROM principal_hash
           OR replay.request IS DISTINCT FROM submitted
        THEN RAISE EXCEPTION 'Ordinary research request conflict.'; END IF;
        -- Historical receipt only: replay never restores revoked membership.
        RETURN replay.receipt;
    END IF;
    IF control.enabled OR control.active_count<>0
       OR EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE state IN ('waiting','running'))
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_jobs WHERE state='leased')
    THEN RAISE EXCEPTION 'Close and drain before ordinary research adoption.'; END IF;
    IF p_enabled AND NOT EXISTS(SELECT 1 FROM gmi.daily_product_control
        WHERE singleton=1 AND active_version IS NOT NULL)
    THEN RAISE EXCEPTION 'Ordinary daily protection is not active.'; END IF;
    IF target_role<>'user' OR (p_enabled AND (
           target_status<>'active' OR target_deleted IS NOT NULL))
       OR EXISTS(SELECT 1 FROM gmi.designated_test_accounts
           WHERE owner_user_id=p_target AND enabled)
       OR EXISTS(SELECT 1 FROM gmi.administration_grants
           WHERE user_id=p_target AND cardinality(capabilities)>0)
    THEN RAISE EXCEPTION 'Ordinary research target is not ordinary.'; END IF;
    PERFORM external_identity_id FROM gmi.external_identities
        WHERE external_identity_id=p_identity AND user_id=p_target AND email_verified
        AND encode(sha256(convert_to(issuer,'UTF8')),'hex')=p_issuer_sha256
        AND encode(sha256(convert_to(subject,'UTF8')),'hex')=p_subject_sha256;
    IF NOT FOUND THEN RAISE EXCEPTION 'Ordinary research identity mismatch.'; END IF;
    PERFORM trial_id FROM gmi.research_trials WHERE trial_id=p_trial
        AND private_enabled AND NOT closed AND private_use_versions IS NOT NULL FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Ordinary research authority unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.private_research_members
        WHERE trial_id=p_trial AND owner_user_id=p_target FOR UPDATE;
    IF coalesce(prior.enabled,false)<>p_expected
       OR EXISTS(SELECT 1 FROM gmi.private_research_members
           WHERE owner_user_id=p_target AND trial_id<>p_trial AND enabled)
    THEN RAISE EXCEPTION 'Ordinary research membership conflict.'; END IF;
    SELECT * INTO account FROM gmi.research_cost_owners
        WHERE owner_user_id=p_target FOR UPDATE;
    IF (p_enabled AND account.eligible) OR (NOT p_enabled AND account.owner_user_id IS NULL)
    THEN RAISE EXCEPTION 'Ordinary research fee eligibility conflict.'; END IF;
    stamp:=clock_timestamp();
    result:=jsonb_build_object('request_id',p_request,'target_user_id',p_target,
        'trial_id',p_trial,'previous_enabled',p_expected,'enabled',p_enabled,
        'cost_owner_created',account.owner_user_id IS NULL,'occurred_at',stamp,
        'authorization',p_authorization,'shared_held_units',control.held_units,
        'shared_spent_units',control.spent_units,
        'owner_held_units',coalesce(account.held_units,0),
        'owner_spent_units',coalesce(account.spent_units,0));
    INSERT INTO gmi.research_cost_owners(owner_user_id,eligible,limit_units,max_active)
        VALUES(p_target,p_enabled,NULL,1)
        ON CONFLICT(owner_user_id) DO UPDATE SET eligible=EXCLUDED.eligible;
    INSERT INTO gmi.private_research_members(trial_id,owner_user_id,enabled,prior_limit)
        VALUES(p_trial,p_target,p_enabled,account.limit_units)
        ON CONFLICT(trial_id,owner_user_id) DO UPDATE
            SET enabled=EXCLUDED.enabled,updated_at=stamp;
    IF NOT p_enabled THEN
        UPDATE gmi.joint_source_grants SET revoked=true
            WHERE owner_user_id=p_target AND window_reference IN (
                SELECT manifest_id FROM gmi.research_trial_manifests WHERE trial_id=p_trial);
    END IF;
    INSERT INTO gmi.ordinary_research_changes(
        request_id,target_user_id,actor_sha256,request,receipt,occurred_at)
        VALUES(p_request,p_target,principal_hash,submitted,result,stamp);
    -- No control reopening, fee settlement, exemption, expiry renewal or report write.
    RETURN result;
END $ordinary$;
"""

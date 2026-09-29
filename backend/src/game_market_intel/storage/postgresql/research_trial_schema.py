"""Forward trial extension SQL; installation never arms or starts a trial."""

TRIAL_TABLES = frozenset(
    {
        "research_trials",
        "research_trial_sources",
        "research_trial_manifests",
        "research_trial_discovery",
        "research_trial_discovery_runs",
    }
)

DDL = """
ALTER TABLE gmi.research_cost_control ALTER COLUMN limit_units DROP NOT NULL;
ALTER TABLE gmi.research_cost_owners ALTER COLUMN limit_units DROP NOT NULL;
CREATE TABLE gmi.research_trials (
    trial_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    armed_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(armed_at)),
    starts_at timestamptz CHECK(isfinite(starts_at)),
    ends_at timestamptz CHECK(isfinite(ends_at)),
    retention_until timestamptz CHECK(isfinite(retention_until)),
    closed boolean NOT NULL DEFAULT false,
    next_revision bigint NOT NULL DEFAULT 1 CHECK(next_revision BETWEEN 1 AND 2147483647),
    prior_global_limit bigint NOT NULL CHECK(prior_global_limit>=0),
    prior_owner_limit bigint NOT NULL CHECK(prior_owner_limit>=0),
    use_versions jsonb NOT NULL CHECK(jsonb_typeof(use_versions)='array'
        AND jsonb_array_length(use_versions) BETWEEN 1 AND 6
        AND octet_length(use_versions::text)<=8192),
    CHECK((starts_at IS NULL AND ends_at IS NULL AND retention_until IS NULL)
        OR (starts_at IS NOT NULL AND ends_at IS NOT NULL AND retention_until IS NOT NULL
        AND ends_at=starts_at+interval '24 hours'
        AND retention_until=ends_at+interval '7 days'))
);
CREATE UNIQUE INDEX ix_one_open_research_trial ON gmi.research_trials((true))
    WHERE NOT closed;
CREATE TABLE gmi.research_trial_sources (
    trial_id uuid NOT NULL REFERENCES gmi.research_trials(trial_id) ON DELETE RESTRICT,
    provider text COLLATE "C" NOT NULL
        CHECK(provider IN ('igdb','wikidata','steam','opencritic','itad')),
    account_reference text COLLATE "C" NOT NULL CHECK(length(account_reference) BETWEEN 1 AND 160),
    permission_snapshot jsonb NOT NULL CHECK(jsonb_typeof(permission_snapshot)='object'
        AND octet_length(permission_snapshot::text)<=8192),
    request_limit bigint NOT NULL CHECK(request_limit BETWEEN 1 AND 100000),
    byte_limit bigint NOT NULL CHECK(byte_limit BETWEEN 1 AND 10737418240),
    requests_occupied bigint NOT NULL DEFAULT 0 CHECK(requests_occupied>=0),
    bytes_occupied bigint NOT NULL DEFAULT 0 CHECK(bytes_occupied>=0),
    PRIMARY KEY(trial_id,provider),
    CHECK(requests_occupied<=request_limit AND bytes_occupied<=byte_limit)
);
CREATE TABLE gmi.research_trial_manifests (
    manifest_id uuid PRIMARY KEY REFERENCES gmi.joint_identity_manifests(manifest_id)
        ON DELETE RESTRICT,
    trial_id uuid NOT NULL REFERENCES gmi.research_trials(trial_id) ON DELETE RESTRICT,
    revision bigint NOT NULL CHECK(revision BETWEEN 1 AND 2147483647),
    UNIQUE(trial_id,revision)
);
CREATE TABLE gmi.research_trial_discovery_runs (
    operation_id uuid PRIMARY KEY,
    trial_id uuid NOT NULL REFERENCES gmi.research_trials(trial_id) ON DELETE RESTRICT,
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    admitted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    closed boolean NOT NULL DEFAULT false,
    failed boolean NOT NULL DEFAULT false
);
CREATE TABLE gmi.research_trial_discovery (
    permit_id uuid PRIMARY KEY,
    operation_id uuid NOT NULL REFERENCES gmi.research_trial_discovery_runs(operation_id)
        ON DELETE RESTRICT,
    trial_id uuid NOT NULL,
    provider text COLLATE "C" NOT NULL,
    request_key text COLLATE "C" NOT NULL CHECK(length(request_key) BETWEEN 1 AND 80),
    dispatched_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    maximum_bytes integer NOT NULL CHECK(maximum_bytes BETWEEN 1 AND 524288),
    completed boolean NOT NULL DEFAULT false,
    response_observed boolean NOT NULL DEFAULT false,
    received_bytes integer CHECK(received_bytes BETWEEN 0 AND maximum_bytes),
    FOREIGN KEY(trial_id,provider)
        REFERENCES gmi.research_trial_sources(trial_id,provider) ON DELETE RESTRICT,
    CHECK(NOT response_observed OR completed),
    CHECK(response_observed OR received_bytes IS NULL)
);
"""  # noqa: E501 - frozen SQL is reviewed independently.

COST_SIGNATURE = "gmi.research_cost_command(uuid,uuid,text,text,jsonb,bigint)"
LEGACY_COST_SIGNATURE = (
    "gmi.research_cost_command_before_trial(uuid,uuid,text,text,jsonb,bigint)"
)

COST_COMMAND = """
CREATE FUNCTION gmi.research_cost_command(
    p_owner uuid,p_operation uuid,p_action text,p_stage text,p_policy jsonb,p_amount bigint
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $trial_cost$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
BEGIN
    -- Keep the canonical lock order and the original operation/usage ledger.
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO account FROM gmi.research_cost_owners
        WHERE owner_user_id=p_owner FOR UPDATE;
    IF p_action IN ('reserve','dispatch') AND
        (control.limit_units IS NULL OR account.limit_units IS NULL) THEN
        IF control.limit_units IS NOT NULL OR account.limit_units IS NOT NULL
           OR NOT EXISTS (SELECT 1 FROM gmi.research_trials t
                WHERE t.owner_user_id=p_owner AND NOT t.closed
                AND t.starts_at<=clock_timestamp() AND clock_timestamp()<t.ends_at)
        THEN RAISE EXCEPTION 'Research trial is unavailable.'; END IF;
    END IF;
    -- NULL means an explicit unlimited total; per-stage reservations, known
    -- settlement, concurrency, session and uncertainty checks remain unchanged.
    RETURN gmi.research_cost_command_before_trial(
        p_owner,p_operation,p_action,p_stage,p_policy,p_amount);
END;
$trial_cost$;
"""  # noqa: E501

CONFIGURE = """
CREATE FUNCTION gmi.configure_research_trial(p_action text,p_document jsonb)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $trial_configure$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    trial gmi.research_trials%ROWTYPE;
    source jsonb;
    permission jsonb;
    version jsonb;
    identity uuid;
    owner_id uuid;
BEGIN
    IF p_action IS NULL OR p_action NOT IN ('arm','close')
       OR jsonb_typeof(p_document) IS DISTINCT FROM 'object'
       OR octet_length(p_document::text)>65536 THEN
        RAISE EXCEPTION 'Research trial configuration unavailable.'; END IF;
    identity:=(p_document->>'trial_id')::uuid;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Research trial policy unavailable.'; END IF;
    IF p_action='close' THEN
        IF p_document - 'trial_id'<>'{}'::jsonb THEN
            RAISE EXCEPTION 'Research trial closure unavailable.'; END IF;
        SELECT * INTO trial FROM gmi.research_trials WHERE trial_id=identity;
        IF NOT FOUND THEN RAISE EXCEPTION 'Research trial unavailable.'; END IF;
        IF trial.closed THEN RETURN jsonb_build_object('outcome','closed'); END IF;
        SELECT * INTO account FROM gmi.research_cost_owners
            WHERE owner_user_id=trial.owner_user_id FOR UPDATE;
        UPDATE gmi.research_trials SET closed=true WHERE trial_id=identity;
        UPDATE gmi.research_cost_control SET enabled=false,
            limit_units=greatest(trial.prior_global_limit,spent_units+held_units)
            WHERE singleton=1;
        UPDATE gmi.research_cost_owners SET eligible=false,
            limit_units=greatest(trial.prior_owner_limit,spent_units+held_units)
            WHERE owner_user_id=trial.owner_user_id;
        UPDATE gmi.joint_source_grants SET revoked=true
            WHERE owner_user_id=trial.owner_user_id AND window_reference IN (
                SELECT manifest_id FROM gmi.research_trial_manifests WHERE trial_id=identity);
        RETURN jsonb_build_object('outcome','closed');
    END IF;
    IF p_document - ARRAY['trial_id','owner_user_id','spend_policy','use_versions','sources']
            <>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(p_document))<>5
       OR p_document->>'spend_policy' IS DISTINCT FROM 'unlimited_total'
       OR jsonb_typeof(p_document->'sources') IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_document->'sources') NOT BETWEEN 1 AND 5
       OR jsonb_typeof(p_document->'use_versions') IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_document->'use_versions') NOT BETWEEN 1 AND 6
       OR identity IS NULL OR identity='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Research trial configuration unavailable.'; END IF;
    owner_id:=(p_document->>'owner_user_id')::uuid;
    SELECT * INTO account FROM gmi.research_cost_owners
        WHERE owner_user_id=owner_id FOR UPDATE;
    IF NOT FOUND OR account.eligible OR control.enabled OR control.active_count<>0
       OR control.held_units<>0 OR account.active_count<>0 OR account.held_units<>0
       OR control.limit_units IS NULL OR account.limit_units IS NULL
       OR EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE eligible)
       OR NOT EXISTS(SELECT 1 FROM gmi.users WHERE user_id=owner_id
            AND status='active' AND deleted_at IS NULL)
    THEN RAISE EXCEPTION 'Research trial preflight unavailable.'; END IF;
    IF (SELECT count(DISTINCT v->>'stream') FROM
            jsonb_array_elements(p_document->'use_versions') v)
            <>jsonb_array_length(p_document->'use_versions') THEN
        RAISE EXCEPTION 'Research trial source use unavailable.'; END IF;
    FOR version IN SELECT value FROM jsonb_array_elements(p_document->'use_versions') LOOP
        IF version - ARRAY['stream','version','storage','model_text','model_metrics',
                'display','export']<>'{}'::jsonb
           OR (SELECT count(*) FROM jsonb_object_keys(version))<>7
           OR version->>'stream' IS NULL OR version->>'stream' NOT IN (
                'igdb','wikidata','steam_store','steam_reviews','opencritic','itad')
           OR NULLIF(version->>'version','') IS NULL
           OR length(version->>'version')>160
           OR jsonb_typeof(version->'storage') IS DISTINCT FROM 'boolean'
           OR jsonb_typeof(version->'model_text') IS DISTINCT FROM 'boolean'
           OR jsonb_typeof(version->'model_metrics') IS DISTINCT FROM 'boolean'
           OR jsonb_typeof(version->'display') IS DISTINCT FROM 'boolean'
           OR jsonb_typeof(version->'export') IS DISTINCT FROM 'boolean'
        THEN RAISE EXCEPTION 'Research trial source use unavailable.'; END IF;
    END LOOP;
    INSERT INTO gmi.research_trials(trial_id,owner_user_id,prior_global_limit,
        prior_owner_limit,use_versions) VALUES(identity,owner_id,control.limit_units,
        account.limit_units,p_document->'use_versions');
    FOR source IN SELECT value FROM jsonb_array_elements(p_document->'sources') LOOP
        permission:=source->'permission_snapshot';
        IF source - ARRAY['provider','account_reference','permission_snapshot',
                'request_limit','byte_limit']<>'{}'::jsonb
           OR (SELECT count(*) FROM jsonb_object_keys(source))<>5
           OR permission->>'incremental_spend_ceiling' IS DISTINCT FROM '0'
           OR permission->>'overage_exposure' IS DISTINCT FROM 'false'
           OR permission->>'entitlement' IS NULL
           OR permission->>'entitlement'
                NOT IN ('public_no_account','free_allowance','prepaid_allowance')
           OR NULLIF(permission->>'approval_reference','') IS NULL
           OR NULLIF(permission->>'plan','') IS NULL
           OR jsonb_typeof(permission->'use_versions') IS DISTINCT FROM 'object'
           OR permission->'use_versions'='{}'::jsonb
           OR EXISTS (SELECT 1 FROM gmi.joint_source_grants prior
                WHERE prior.provider=source->>'provider'
                AND prior.account_reference=source->>'account_reference'
                AND NOT prior.revoked AND prior.ends_at>clock_timestamp())
        THEN RAISE EXCEPTION 'Research trial source permission unavailable.'; END IF;
        IF source->>'provider' IN ('steam','wikidata') AND (
            permission->>'entitlement' IS DISTINCT FROM 'public_no_account'
            OR permission->>'plan' IS DISTINCT FROM 'not_applicable'
            OR source->>'account_reference' IS DISTINCT FROM 'not_applicable')
        THEN RAISE EXCEPTION 'Research trial public source unavailable.'; END IF;
        INSERT INTO gmi.research_trial_sources(
            trial_id,provider,account_reference,permission_snapshot,request_limit,byte_limit)
        VALUES(identity,source->>'provider',source->>'account_reference',permission,
            (source->>'request_limit')::bigint,(source->>'byte_limit')::bigint);
    END LOOP;
    IF NOT EXISTS(SELECT 1 FROM gmi.research_trial_sources
        WHERE trial_id=identity AND provider='igdb') THEN
        RAISE EXCEPTION 'Research trial identity source unavailable.'; END IF;
    RETURN jsonb_build_object('outcome','armed');
END;
$trial_configure$;
"""  # noqa: E501

WINDOW_COMMAND = """
CREATE FUNCTION gmi.research_trial_window(p_owner uuid,p_trial uuid,p_action text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $trial_window$
DECLARE
    trial gmi.research_trials%ROWTYPE;
    activated timestamptz;
BEGIN
    IF p_owner IS NULL OR p_trial IS NULL
       OR p_owner IS DISTINCT FROM
            NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL OR p_action NOT IN ('read','start','revision') THEN
        RAISE EXCEPTION 'Research trial unavailable.'; END IF;
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM owner_user_id FROM gmi.research_cost_owners
        WHERE owner_user_id=p_owner FOR UPDATE;
    SELECT * INTO trial FROM gmi.research_trials
        WHERE trial_id=p_trial AND owner_user_id=p_owner FOR UPDATE;
    IF NOT FOUND OR trial.closed THEN
        RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true THEN
        RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    IF trial.starts_at IS NULL AND p_action='start' THEN
        IF EXISTS(SELECT 1 FROM gmi.research_cost_control
                WHERE singleton=1 AND (enabled OR active_count<>0 OR held_units<>0))
           OR EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE eligible)
           OR EXISTS(SELECT 1 FROM gmi.joint_source_grants g
                JOIN gmi.research_trial_sources s ON s.trial_id=p_trial
                    AND s.provider=g.provider AND s.account_reference=g.account_reference
                WHERE NOT g.revoked AND g.ends_at>clock_timestamp())
        THEN RAISE EXCEPTION 'Research trial activation unavailable.'; END IF;
        activated:=clock_timestamp();
        UPDATE gmi.research_trials SET starts_at=activated,
            ends_at=activated+interval '24 hours',
            retention_until=activated+interval '8 days' WHERE trial_id=p_trial
            RETURNING * INTO trial;
        UPDATE gmi.research_cost_control SET enabled=true,limit_units=NULL,max_active=1
            WHERE singleton=1;
        UPDATE gmi.research_cost_owners SET eligible=true,limit_units=NULL,max_active=1
            WHERE owner_user_id=p_owner;
    END IF;
    IF trial.starts_at IS NULL THEN
        RETURN jsonb_build_object('outcome','armed'); END IF;
    IF p_action='revision' THEN
        IF clock_timestamp()>=trial.ends_at THEN
            RETURN jsonb_build_object('outcome','unavailable'); END IF;
        UPDATE gmi.research_trials SET next_revision=next_revision+1 WHERE trial_id=p_trial;
        RETURN jsonb_build_object('outcome','allocated','revision',trial.next_revision);
    END IF;
    RETURN jsonb_build_object('outcome','available','window',jsonb_build_object(
        'version','a-only-research-trial-v1','trial_id',trial.trial_id,
        'owner_user_id',trial.owner_user_id,'spend_policy','unlimited_total',
        'starts_at',trial.starts_at,'ends_at',trial.ends_at,
        'retention_until',trial.retention_until,'closed',trial.closed));
END;
$trial_window$;
"""  # noqa: E501

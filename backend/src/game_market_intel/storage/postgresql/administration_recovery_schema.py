"""Audited manual-review requests; provider IO belongs to a later committed lease.

Candidate policy is disabled by default. Neither preview nor enqueue calls a
provider, modifies a cost ledger, releases a slot, or resets automatic recovery.
"""

# Exact function definitions are frozen by the enclosing successor catalog.
# ruff: noqa: E501

TABLES = (
    "administration_recovery_control",
    "administration_recovery_requests",
    "administration_recovery_checks",
)

DDL = """
CREATE TABLE gmi.administration_recovery_control (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    enabled boolean NOT NULL,
    version text NOT NULL CHECK(version='manual-response-review-v1')
);
INSERT INTO gmi.administration_recovery_control VALUES(1,false,'manual-response-review-v1');
CREATE TABLE gmi.administration_recovery_requests (
    request_id uuid PRIMARY KEY CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    incident_id uuid NOT NULL REFERENCES gmi.administration_incidents(incident_id),
    kind text NOT NULL,
    operation_id uuid NOT NULL,
    stage text NOT NULL,
    attempt integer NOT NULL CHECK(attempt BETWEEN 1 AND 4),
    session_id uuid NOT NULL REFERENCES gmi.application_sessions(session_id),
    grant_revision integer NOT NULL CHECK(grant_revision>0),
    binding_sha256 text NOT NULL CHECK(binding_sha256 ~ '^[0-9a-f]{64}$'),
    request jsonb NOT NULL CHECK(jsonb_typeof(request)='object' AND octet_length(request::text)<=2048),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object' AND octet_length(receipt::text)<=4096),
    requested_at timestamptz NOT NULL CHECK(isfinite(requested_at)),
    expires_at timestamptz NOT NULL CHECK(isfinite(expires_at) AND expires_at>requested_at
        AND expires_at<=requested_at+interval '5 minutes'),
    FOREIGN KEY(kind,operation_id,stage) REFERENCES gmi.model_recovery_jobs(kind,operation_id,stage),
    UNIQUE(kind,operation_id,stage,attempt)
);
CREATE TABLE gmi.administration_recovery_checks (
    request_id uuid PRIMARY KEY REFERENCES gmi.administration_recovery_requests(request_id),
    lease_id uuid UNIQUE,
    issued_at timestamptz CHECK(isfinite(issued_at)),
    expires_at timestamptz CHECK(isfinite(expires_at)),
    result jsonb CHECK(jsonb_typeof(result)='object' AND octet_length(result::text)<=16384),
    finished_at timestamptz CHECK(isfinite(finished_at)),
    CHECK((lease_id IS NULL)=(issued_at IS NULL)),
    CHECK((lease_id IS NULL)=(expires_at IS NULL)),
    CHECK(expires_at>issued_at AND expires_at<=issued_at+interval '60 seconds'),
    CHECK((result IS NULL)=(finished_at IS NULL)),
    CHECK(finished_at IS NULL OR (issued_at IS NOT NULL AND finished_at>=issued_at))
);
CREATE INDEX administration_recovery_owner
    ON gmi.administration_recovery_requests(owner_user_id,requested_at,request_id);
"""

STATE_SIGNATURE = "read_administration_recovery(uuid,uuid,text,uuid,text)"
STATE = """
CREATE FUNCTION gmi.read_administration_recovery(p_actor uuid,p_incident uuid,
    p_kind text,p_operation uuid,p_stage text) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $manual_state$
DECLARE view jsonb; operation jsonb; ledger jsonb; state jsonb; binding jsonb;
    job jsonb; available boolean; used integer; pending boolean;
    next_allowed timestamptz; stamp timestamptz;
BEGIN
    view:=gmi.read_administration_incident_state(p_actor,p_incident);
    IF p_kind IS NULL OR p_stage IS NULL
       OR p_kind NOT IN ('research','translation','strategy')
       OR p_stage NOT IN ('extraction','synthesis','translation')
       OR (p_kind='translation') IS DISTINCT FROM (p_stage='translation')
    THEN RAISE EXCEPTION 'Manual review target unavailable.'; END IF;
    SELECT value INTO operation FROM jsonb_array_elements(view->'operations')
        WHERE value->>'operation_kind'=p_kind AND value->>'operation_id'=p_operation::text;
    IF operation IS NULL THEN RAISE EXCEPTION 'Manual review target unavailable.'; END IF;
    SELECT value INTO ledger FROM jsonb_array_elements(operation->'ledger'->'stages')
        WHERE value->>'stage'=p_stage;
    IF ledger IS NULL THEN RAISE EXCEPTION 'Manual review ledger unavailable.'; END IF;
    stamp:=clock_timestamp();
    SELECT jsonb_build_object('state',j.state,'attempts',j.attempts,'deadline',j.deadline,
        'lease_id',j.lease_id,'lease_expires',j.lease_expires,'held_units',j.held_units)
    INTO job FROM gmi.model_recovery_jobs j
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage
            AND owner_user_id=(view->>'owner_user_id')::uuid;
    SELECT jsonb_build_object('binding',e.binding,'response_id',e.response_id,
        'remote_status',e.remote_status,'updated_at',e.updated_at),
        coalesce(e.response_id ~ '^resp_[A-Za-z0-9_-]{1,160}$',false)
    INTO binding,available FROM gmi.model_executions e
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage
            AND owner_user_id=(view->>'owner_user_id')::uuid;
    SELECT count(*),max(r.requested_at)+interval '1 hour',
        coalesce(bool_or(r.expires_at>stamp AND c.result IS NULL),false)
    INTO used,next_allowed,pending FROM gmi.administration_recovery_requests r
        JOIN gmi.administration_recovery_checks c USING(request_id)
        WHERE r.kind=p_kind AND r.operation_id=p_operation AND r.stage=p_stage;
    SELECT jsonb_build_object(
        'target',jsonb_build_object('incident_id',p_incident,'operation_kind',p_kind,
            'operation_id',p_operation,'stage',p_stage),
        'owner_user_id',view->'owner_user_id','policy_version',c.version,'enabled',c.enabled,
        'held_units',ledger->'held_units','slot_released',operation->'ledger'->'slot_released',
        'response_available',coalesce(available,false),
        'automatic_active',job IS NULL OR job->>'state'='leased' OR (
            job->>'state'='waiting' AND (job->>'attempts')::integer<4
            AND (job->>'deadline')::timestamptz>stamp),
        'manual_requests',used,'pending_request',pending,'next_allowed_at',next_allowed)
    INTO state FROM gmi.administration_recovery_control c WHERE singleton=1;
    IF state IS NULL THEN RAISE EXCEPTION 'Manual review policy unavailable.'; END IF;
    -- Include hidden binding/state in the CAS digest, never in the browser projection.
    RETURN state||jsonb_build_object('observed_at',stamp,'snapshot_sha256',
        encode(sha256(convert_to(jsonb_build_object('state',state,'job',job,
            'binding',binding,'ledger',ledger)::text,'UTF8')),'hex'));
END $manual_state$;
"""

REQUEST_SIGNATURE = (
    "request_administration_recovery(uuid,uuid,uuid,text,uuid,text,text,text)"
)
REQUEST = """
CREATE FUNCTION gmi.request_administration_recovery(p_actor uuid,p_request uuid,
    p_incident uuid,p_kind text,p_operation uuid,p_stage text,p_snapshot text,p_reason text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $manual_request$
DECLARE target uuid; grant_record gmi.administration_grants%ROWTYPE;
    prior gmi.administration_recovery_requests%ROWTYPE; request_value jsonb;
    state jsonb; receipt jsonb; stamp timestamptz; expiry timestamptz; current_session uuid;
BEGIN
    -- Never take actor/target locks before the existing execution/global order.
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Manual review accounting unavailable.'; END IF;
    SELECT owner_user_id INTO target FROM gmi.administration_incidents WHERE incident_id=p_incident;
    -- A missing target still reaches the same identity guard before any diagnostic.
    PERFORM user_id FROM gmi.users WHERE user_id IN(p_actor,target) ORDER BY user_id FOR UPDATE;
    grant_record:=gmi.administration_guard(p_actor,'manual_recovery');
    IF target IS NULL OR p_request IS NULL
       OR p_request='00000000-0000-0000-0000-000000000000'
       OR p_snapshot IS NULL OR p_snapshot !~ '^[0-9a-f]{64}$'
       OR p_reason IS NULL OR p_reason NOT IN ('provider_recovered','support_review')
    THEN RAISE EXCEPTION 'Manual review request invalid.'; END IF;
    request_value:=jsonb_build_object('incident_id',p_incident,'kind',p_kind,
        'operation_id',p_operation,'stage',p_stage,'snapshot_sha256',p_snapshot,'reason',p_reason);
    SELECT * INTO prior FROM gmi.administration_recovery_requests WHERE request_id=p_request;
    IF FOUND THEN
        IF prior.actor_user_id IS DISTINCT FROM p_actor OR prior.request IS DISTINCT FROM request_value
        THEN RAISE EXCEPTION 'Manual review request conflict.'; END IF;
        RETURN prior.receipt;
    END IF;
    state:=gmi.read_administration_recovery(p_actor,p_incident,p_kind,p_operation,p_stage);
    stamp:=clock_timestamp();
    IF state->>'snapshot_sha256' IS DISTINCT FROM p_snapshot
       OR state->>'enabled' IS DISTINCT FROM 'true'
       OR state->>'slot_released' IS DISTINCT FROM 'true'
       OR (state->>'held_units')::bigint<=0
       OR state->>'response_available' IS DISTINCT FROM 'true'
       OR state->>'automatic_active' IS DISTINCT FROM 'false'
       OR state->>'pending_request' IS DISTINCT FROM 'false'
       OR (state->>'manual_requests')::integer>=4
       OR (state->>'next_allowed_at')::timestamptz>stamp
    THEN RAISE EXCEPTION 'Manual review state changed or unavailable.'; END IF;
    current_session:=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    SELECT least(a.authenticated_at+interval '5 minutes',a.expires_at,
        s.idle_expires_at,s.absolute_expires_at,
        NULLIF(current_setting('app.password_deadline',true),'')::timestamptz)
    INTO expiry FROM gmi.administration_assurances a
        JOIN gmi.application_sessions s USING(session_id)
        WHERE a.session_id=current_session AND a.owner_user_id=p_actor;
    IF expiry IS NULL OR expiry<=stamp THEN
        RAISE EXCEPTION 'Administrator reauthentication required.' USING ERRCODE='42501';
    END IF;
    receipt:=jsonb_build_object('request_id',p_request,'target',state->'target',
        'owner_user_id',target,'policy_version',state->'policy_version','reason',p_reason,
        'attempt',(state->>'manual_requests')::integer+1,'held_units',state->'held_units',
        'requested_at',stamp,'expires_at',expiry);
    INSERT INTO gmi.administration_recovery_requests VALUES(p_request,p_actor,target,
        p_incident,p_kind,p_operation,p_stage,(state->>'manual_requests')::integer+1,
        current_session,grant_record.revision,
        (SELECT encode(sha256(convert_to(jsonb_build_object('binding',e.binding,
            'response_id',e.response_id)::text,'UTF8')),'hex')
         FROM gmi.model_executions e WHERE kind=p_kind AND operation_id=p_operation
            AND stage=p_stage AND owner_user_id=target),
        request_value,receipt,stamp,expiry);
    INSERT INTO gmi.administration_recovery_checks(request_id) VALUES(p_request);
    -- The immutable receipt is the audit. No operation or fee state is changed.
    RETURN receipt;
END $manual_request$;
"""

FUNCTIONS = (
    (STATE_SIGNATURE, STATE, True),
    (REQUEST_SIGNATURE, REQUEST, True),
)

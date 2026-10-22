"""Audited closure of individually reviewed, unbound historical extraction risk.

Components are not installed until the frozen compatible migration is adopted.
Closure changes a hold, never the original reservation or unknown actual usage.
"""

# Reviewed PostgreSQL definitions remain byte-exact in the successor catalog.
# ruff: noqa: E501

TABLE = "historical_model_risk_dispositions"
HOLD_SIGNATURE = "historical_model_hold(text,uuid,text,bigint)"
INSPECT_SIGNATURE = "inspect_historical_model_risk(uuid)"
APPLY_SIGNATURE = "apply_historical_model_risk(uuid,uuid,uuid,text,bigint,text,jsonb)"

DDL = """
CREATE TABLE gmi.historical_model_risk_dispositions (
    request_id uuid PRIMARY KEY CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    kind text NOT NULL CHECK(kind='research'),
    operation_id uuid NOT NULL REFERENCES gmi.research_cost_operations(operation_id) ON DELETE RESTRICT,
    stage text NOT NULL CHECK(stage='extraction'),
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id) ON DELETE RESTRICT,
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 1000),
    action text NOT NULL CHECK(action IN ('close','reinstate')),
    original_units bigint NOT NULL CHECK(original_units BETWEEN 1 AND 4500000000000000),
    prior_sha256 text NOT NULL CHECK(prior_sha256 ~ '^[0-9a-f]{64}$'),
    prior_state jsonb NOT NULL CHECK(jsonb_typeof(prior_state)='object' AND octet_length(prior_state::text)<=65536),
    authority jsonb NOT NULL CHECK(jsonb_typeof(authority)='object' AND octet_length(authority::text)<=2048),
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(changed_at)),
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$'),
    UNIQUE(kind,operation_id,stage,revision)
);
ALTER TABLE gmi.model_cost_recoveries
    DROP CONSTRAINT model_cost_recoveries_released_units_check,
    ADD CONSTRAINT model_cost_recoveries_released_units_check
        CHECK(released_units BETWEEN 0 AND 4500000000000000),
    ADD COLUMN historical_risk_revision integer,
    ADD CONSTRAINT model_cost_recoveries_historical_risk_fk
        FOREIGN KEY(kind,operation_id,stage,historical_risk_revision)
        REFERENCES gmi.historical_model_risk_dispositions(kind,operation_id,stage,revision)
        ON DELETE RESTRICT,
    ADD CONSTRAINT model_cost_recoveries_zero_release_evidence
        CHECK(released_units>0 OR historical_risk_revision IS NOT NULL);
"""

HOLD = """
CREATE FUNCTION gmi.historical_model_hold(p_kind text,p_operation uuid,p_stage text,p_reserved bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $historical_hold$
DECLARE receipt gmi.historical_model_risk_dispositions%ROWTYPE;
BEGIN
    SELECT * INTO receipt FROM gmi.historical_model_risk_dispositions
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage
        ORDER BY revision DESC LIMIT 1;
    IF receipt.request_id IS NOT NULL AND receipt.original_units IS DISTINCT FROM p_reserved
    THEN RAISE EXCEPTION 'Historical reservation binding changed.'; END IF;
    RETURN jsonb_build_object('held_units',CASE WHEN receipt.action='close' THEN 0 ELSE p_reserved END,
        'disposition',CASE WHEN receipt.request_id IS NULL THEN NULL ELSE jsonb_build_object(
            'request_id',receipt.request_id,'revision',receipt.revision,'action',receipt.action,
            'original_units',receipt.original_units,'changed_at',receipt.changed_at) END);
END $historical_hold$;
"""

INSPECT = """
CREATE FUNCTION gmi.inspect_historical_model_risk(p_operation uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $historical_inspect$
DECLARE item jsonb; result jsonb;
BEGIN
    item:=gmi.inspect_model_cost_recovery('research',p_operation);
    -- No session, credential, prompt or response body is included. The digest
    -- covers execution/recovery/binding changes as well as the immutable source.
    SELECT jsonb_build_object('operation',item,
        'isolation',(SELECT to_jsonb(i) FROM gmi.model_risk_isolations i
            WHERE kind='research' AND operation_id=p_operation),
        'execution',(SELECT to_jsonb(e) FROM gmi.model_executions e
            WHERE kind='research' AND operation_id=p_operation AND stage='extraction'),
        'recovery',(SELECT to_jsonb(j) FROM gmi.model_recovery_jobs j
            WHERE kind='research' AND operation_id=p_operation AND stage='extraction'),
        'automatic_checks',coalesce((SELECT jsonb_agg(jsonb_build_object(
            'lease_id',lease_id,'expires_at',expires_at,'finished_at',finished_at,
            'result_sha256',encode(sha256(convert_to(checks.result::text,'UTF8')),'hex')) ORDER BY attempt)
            FROM gmi.model_recovery_checks checks WHERE kind='research' AND operation_id=p_operation
                AND stage='extraction'),'[]'::jsonb),
        'manual_checks',coalesce((SELECT jsonb_agg(jsonb_build_object(
            'request_id',r.request_id,'request_expires',r.expires_at,'lease_expires',c.expires_at,
            'finished_at',c.finished_at) ORDER BY r.attempt)
            FROM gmi.administration_recovery_requests r
            LEFT JOIN gmi.administration_recovery_checks c USING(request_id)
            WHERE r.kind='research' AND r.operation_id=p_operation AND r.stage='extraction'),'[]'::jsonb),
        'product_binding',EXISTS(SELECT 1 FROM gmi.daily_product_operations
            WHERE kind='research' AND operation_id=p_operation),
        'hold',gmi.historical_model_hold('research',p_operation,'extraction',
            (item->'state'->>'extraction_reserved')::bigint)) INTO result;
    IF octet_length(result::text)>65536 THEN RAISE EXCEPTION 'Historical review oversized.'; END IF;
    RETURN jsonb_build_object('state',result,
        'sha256',encode(sha256(convert_to(result::text,'UTF8')),'hex'));
END $historical_inspect$;
"""

APPLY = """
CREATE FUNCTION gmi.apply_historical_model_risk(p_request uuid,p_owner uuid,p_operation uuid,
    p_action text,p_original bigint,p_expected_sha256 text,p_authority jsonb)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $historical_apply$
DECLARE control gmi.research_cost_control%ROWTYPE; account gmi.research_cost_owners%ROWTYPE;
    receipt gmi.historical_model_risk_dispositions%ROWTYPE; review jsonb; item jsonb;
    operation jsonb; job jsonb; prior jsonb; stamp timestamptz; next_revision integer; actor text;
BEGIN
__OPERATOR_GUARD__
    PERFORM gmi.password_policy_lock();
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    actor:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    SELECT * INTO receipt FROM gmi.historical_model_risk_dispositions WHERE request_id=p_request;
    IF FOUND THEN
        IF (receipt.owner_user_id,receipt.operation_id,receipt.action,receipt.original_units,
                receipt.prior_sha256,receipt.authority,receipt.actor_sha256)
           IS DISTINCT FROM (p_owner,p_operation,p_action,p_original,p_expected_sha256,p_authority,actor)
        THEN RAISE EXCEPTION 'Historical disposition replay conflict.'; END IF;
        RETURN to_jsonb(receipt);
    END IF;
    IF control.singleton IS NULL OR control.enabled OR control.active_count<>0
       OR EXISTS(SELECT 1 FROM gmi.product_queue_control WHERE accepting OR claiming)
       OR EXISTS(SELECT 1 FROM gmi.product_jobs WHERE closed_at IS NULL)
       OR EXISTS(SELECT 1 FROM gmi.model_queue WHERE state IN ('waiting','ready','running','recovering'))
       OR p_owner IS NULL OR p_operation IS NULL OR p_action IS NULL OR p_action NOT IN ('close','reinstate')
       OR p_original IS NULL OR p_original NOT BETWEEN 1 AND 4500000000000000
       OR p_expected_sha256 IS NULL OR p_expected_sha256 !~ '^[0-9a-f]{64}$'
       OR jsonb_typeof(p_authority) IS DISTINCT FROM 'object'
       OR (SELECT count(*) FROM jsonb_object_keys(p_authority))<>4
       OR p_authority-ARRAY['version','approval_reference','failure_reason','evidence_sha256']<>'{}'::jsonb
       OR p_authority->>'version' IS DISTINCT FROM 'historical-risk-disposition-v1'
       OR p_authority->>'approval_reference' IS NULL
       OR p_authority->>'approval_reference' !~ '^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$'
       OR p_authority->>'failure_reason' IS DISTINCT FROM 'usage_unverifiable_after_recovery'
       OR p_authority->>'evidence_sha256' IS NULL OR p_authority->>'evidence_sha256' !~ '^[0-9a-f]{64}$'
    THEN RAISE EXCEPTION 'Historical disposition requires an exact quiescent review.'; END IF;
    SELECT * INTO account FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    review:=gmi.inspect_historical_model_risk(p_operation); item:=review->'state';
    operation:=item->'operation'->'state'; job:=item->'recovery'; prior:=item->'hold'->'disposition';
    stamp:=clock_timestamp();
    IF review->>'sha256' IS DISTINCT FROM p_expected_sha256
       OR account.owner_user_id IS NULL OR account.active_count<>0
       OR operation->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR operation->>'closed' IS DISTINCT FROM 'true' OR operation->>'slot_released' IS DISTINCT FROM 'true'
       OR operation->>'extraction_state' IS DISTINCT FROM 'dispatched'
       OR operation->>'extraction_spent' IS NOT NULL
       OR (operation->>'extraction_reserved')::bigint IS DISTINCT FROM p_original
       OR item->'product_binding' IS DISTINCT FROM 'false'::jsonb
       OR item->'isolation'->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR item->'execution'->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR job->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR job->>'state' IS DISTINCT FROM 'provisioned' OR job->>'lease_id' IS NOT NULL
       OR job->>'provisioned_at' IS NULL OR (job->>'deadline')::timestamptz>=stamp
       OR (job->>'held_units')::bigint IS DISTINCT FROM p_original
       OR (job->>'provisioned_units')::bigint IS DISTINCT FROM p_original
       OR EXISTS(SELECT 1 FROM gmi.model_cost_recoveries
            WHERE kind='research' AND operation_id=p_operation AND stage='extraction')
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_checks
            WHERE kind='research' AND operation_id=p_operation AND stage='extraction'
                AND result IS NULL AND expires_at>stamp)
       OR EXISTS(SELECT 1 FROM gmi.administration_recovery_requests r
            LEFT JOIN gmi.administration_recovery_checks c USING(request_id)
            WHERE r.kind='research' AND r.operation_id=p_operation AND r.stage='extraction'
                AND c.result IS NULL AND (r.expires_at>stamp OR c.expires_at>stamp))
    THEN RAISE EXCEPTION 'Historical disposition target changed or remains active.'; END IF;
    next_revision:=coalesce((prior->>'revision')::integer,0)+1;
    IF next_revision>1000 OR (p_action='close' AND prior->>'action'='close')
       OR (p_action='reinstate' AND prior->>'action' IS DISTINCT FROM 'close')
    THEN RAISE EXCEPTION 'Historical disposition transition unavailable.'; END IF;
    IF p_action='close' THEN
        IF (item->'hold'->>'held_units')::bigint IS DISTINCT FROM p_original
           OR control.held_units<p_original OR account.held_units<p_original
        THEN RAISE EXCEPTION 'Historical hold accounting unavailable.'; END IF;
        UPDATE gmi.research_cost_control SET held_units=held_units-p_original WHERE singleton=1;
        UPDATE gmi.research_cost_owners SET held_units=held_units-p_original WHERE owner_user_id=p_owner;
    ELSE
        IF (item->'hold'->>'held_units')::bigint IS DISTINCT FROM 0
           OR control.held_units+p_original>9000000000000000
           OR account.held_units+p_original>9000000000000000
           OR (control.limit_units IS NOT NULL AND control.spent_units+control.held_units+p_original>control.limit_units)
           OR (account.limit_units IS NOT NULL AND account.spent_units+account.held_units+p_original>account.limit_units)
           OR NOT EXISTS(SELECT 1 FROM gmi.model_risk_control WHERE singleton=1
                AND control.held_units+p_original<=max_held_units)
        THEN RAISE EXCEPTION 'Historical hold restoration exceeds unchanged limits.'; END IF;
        UPDATE gmi.research_cost_control SET held_units=held_units+p_original WHERE singleton=1;
        UPDATE gmi.research_cost_owners SET held_units=held_units+p_original WHERE owner_user_id=p_owner;
    END IF;
    INSERT INTO gmi.historical_model_risk_dispositions(request_id,kind,operation_id,stage,
        owner_user_id,revision,action,original_units,prior_sha256,prior_state,authority,actor_sha256)
    VALUES(p_request,'research',p_operation,'extraction',p_owner,next_revision,p_action,p_original,
        p_expected_sha256,item,p_authority,actor) RETURNING * INTO receipt;
    RETURN to_jsonb(receipt);
END $historical_apply$;
"""

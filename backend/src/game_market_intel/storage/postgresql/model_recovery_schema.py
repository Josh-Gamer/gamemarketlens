"""SC14 known-usage recovery. No expiry-based release or automatic redispatch."""

TABLES = ("model_cost_recoveries",)
FUNCTIONS = (
    "inspect_model_cost_recovery",
    "reconcile_model_cost",
    "research_cost_availability",
)

DDL = """
CREATE TABLE gmi.model_cost_recoveries (
    kind text NOT NULL CHECK(kind IN ('research','translation','strategy')),
    operation_id uuid NOT NULL,
    stage text NOT NULL CHECK(stage IN ('extraction','synthesis','translation')),
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    prior_sha256 text NOT NULL CHECK(prior_sha256 ~ '^[0-9a-f]{64}$'),
    prior_state jsonb NOT NULL CHECK(jsonb_typeof(prior_state)='object'
        AND octet_length(prior_state::text)<=32768),
    evidence jsonb NOT NULL CHECK(jsonb_typeof(evidence)='object'
        AND octet_length(evidence::text)<=16384),
    response_id text NOT NULL UNIQUE CHECK(response_id ~ '^resp_[A-Za-z0-9_-]{1,160}$'),
    settled_usd_nano bigint NOT NULL
        CHECK(settled_usd_nano BETWEEN 0 AND 4500000000000000),
    released_units bigint NOT NULL CHECK(released_units BETWEEN 1 AND 4500000000000000),
    recovered_at timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(isfinite(recovered_at)),
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY(kind,operation_id,stage)
);
"""

INSPECT = """
CREATE FUNCTION gmi.inspect_model_cost_recovery(p_kind text,p_operation uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $model_recovery_inspect$
DECLARE item jsonb;
BEGIN
    IF p_kind='translation' THEN
        SELECT to_jsonb(t)-ARRAY['session_id','credential_digest','session_policy']
        INTO item FROM gmi.report_translation_attempts t WHERE attempt_id=p_operation;
    ELSIF p_kind='research' THEN
        SELECT to_jsonb(t)-ARRAY['session_id','credential_digest','session_policy']
        INTO item FROM gmi.research_cost_operations t WHERE operation_id=p_operation;
    ELSIF p_kind='strategy' THEN
        SELECT to_jsonb(t)-ARRAY['session_id','credential_digest','session_policy']
        INTO item FROM gmi.strategy_attempts t WHERE run_id=p_operation;
    ELSE RAISE EXCEPTION 'Model recovery kind unavailable.';
    END IF;
    IF item IS NULL THEN RAISE EXCEPTION 'Model recovery task unavailable.'; END IF;
    RETURN jsonb_build_object('state',item,
        'sha256',encode(sha256(convert_to(item::text,'UTF8')),'hex'),
        'receipts',coalesce((SELECT jsonb_agg(to_jsonb(r) ORDER BY stage)
            FROM gmi.model_cost_recoveries r
            WHERE kind=p_kind AND operation_id=p_operation),'[]'::jsonb));
END;
$model_recovery_inspect$;
"""

RECONCILE = """
CREATE FUNCTION gmi.reconcile_model_cost(
    p_kind text,p_operation uuid,p_stage text,p_expected_sha256 text,p_evidence jsonb
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $model_reconcile$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    receipt gmi.model_cost_recoveries%ROWTYPE;
    review jsonb;
    item jsonb;
    policy jsonb;
    usage jsonb;
    details jsonb;
    amount bigint;
    incoming bigint;
    outgoing bigint;
    cached bigint;
    written bigint;
    reasoning bigint;
    released bigint;
    owner_id uuid;
    slot_done boolean;
    key text;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_kind IS NULL OR p_kind NOT IN ('research','translation','strategy')
       OR p_operation IS NULL OR p_stage IS NULL
       OR p_stage NOT IN ('extraction','synthesis','translation')
       OR p_expected_sha256 IS NULL OR p_expected_sha256 !~ '^[0-9a-f]{64}$'
       OR jsonb_typeof(p_evidence) IS DISTINCT FROM 'object'
       OR octet_length(p_evidence::text)>16384
    THEN RAISE EXCEPTION 'Model recovery review unavailable.'; END IF;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF control.singleton IS NULL OR control.enabled
    THEN RAISE EXCEPTION 'Close model admission before recovery.'; END IF;
    SELECT * INTO receipt FROM gmi.model_cost_recoveries
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage;
    IF FOUND THEN
        IF receipt.prior_sha256 IS DISTINCT FROM p_expected_sha256
           OR receipt.evidence IS DISTINCT FROM p_evidence
        THEN RAISE EXCEPTION 'Model recovery review changed.'; END IF;
        RETURN to_jsonb(receipt);
    END IF;
    review:=gmi.inspect_model_cost_recovery(p_kind,p_operation);
    item:=review->'state';
    IF review->>'sha256' IS DISTINCT FROM p_expected_sha256
       OR item->>'slot_released' IS DISTINCT FROM 'false'
    THEN RAISE EXCEPTION 'Model recovery review changed.'; END IF;
    owner_id:=(item->>'owner_user_id')::uuid;
    SELECT * INTO account FROM gmi.research_cost_owners
        WHERE owner_user_id=owner_id FOR UPDATE;
    IF account.owner_user_id IS NULL OR account.active_count<1 OR control.active_count<1
    THEN RAISE EXCEPTION 'Model recovery accounting unavailable.'; END IF;
    IF p_kind='translation' THEN
        IF p_stage<>'translation' OR item->>'progress'<>'uncertain'
           OR item->>'dispatched_at' IS NULL OR item->>'settled_usd_nano' IS NOT NULL
           OR item->>'artifact_sha256' IS NOT NULL
           OR EXISTS(SELECT 1 FROM gmi.report_translation_control WHERE enabled)
        THEN RAISE EXCEPTION 'Model recovery task is not uncertain.'; END IF;
        policy:=item->'policy';
        released:=(item->>'reserved_units')::bigint;
        slot_done:=true;
    ELSIF p_kind='research' THEN
        IF p_stage NOT IN ('extraction','synthesis') OR item->>'closed'<>'true'
           OR item->>(p_stage || '_state') IS DISTINCT FROM 'dispatched'
        THEN RAISE EXCEPTION 'Model recovery task is not uncertain.'; END IF;
        policy:=item->'policy';
        released:=(item->>(p_stage || '_reserved'))::bigint;
        slot_done:=(item->>(CASE p_stage WHEN 'extraction' THEN 'synthesis_state'
            ELSE 'extraction_state' END))<>'dispatched';
    ELSE
        IF p_stage NOT IN ('extraction','synthesis') OR item->>'state'<>'uncertain'
           OR item->>(CASE p_stage WHEN 'extraction' THEN 'synthesis_state'
                ELSE 'review_state' END) IS DISTINCT FROM 'dispatched'
           OR EXISTS(SELECT 1 FROM gmi.strategy_control WHERE owner_user_id=owner_id AND enabled)
        THEN RAISE EXCEPTION 'Model recovery task is not uncertain.'; END IF;
        policy:=item->'plan'->'cost';
        released:=(item->>(CASE p_stage WHEN 'extraction' THEN 'synthesis_reserved'
            ELSE 'review_reserved' END))::bigint;
        slot_done:=(item->>(CASE p_stage WHEN 'extraction' THEN 'review_state'
            ELSE 'synthesis_state' END))<>'dispatched';
    END IF;
    IF p_evidence - ARRAY['version','response_id','response_sha256','request_sha256',
        'binding_review_sha256','policy_sha256','policy','status','model','service_tier',
        'usage','amount_usd_nano']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(p_evidence))<>12
       OR p_evidence->>'version' IS DISTINCT FROM 'model-cost-reconciliation-v1'
       OR p_evidence->'policy' IS DISTINCT FROM policy
       OR p_evidence->>'model' IS DISTINCT FROM policy->>'model'
       OR p_evidence->>'service_tier' IS DISTINCT FROM 'default'
       OR p_evidence->>'status' IS NULL
       OR p_evidence->>'status' NOT IN ('completed','failed','incomplete','cancelled')
       OR p_evidence->>'response_id' IS NULL
       OR p_evidence->>'response_id' !~ '^resp_[A-Za-z0-9_-]{1,160}$'
    THEN RAISE EXCEPTION 'Model recovery evidence unavailable.'; END IF;
    FOREACH key IN ARRAY ARRAY['response_sha256','request_sha256',
        'binding_review_sha256','policy_sha256'] LOOP
        IF p_evidence->>key IS NULL OR p_evidence->>key !~ '^[0-9a-f]{64}$'
        THEN RAISE EXCEPTION 'Model recovery digest unavailable.'; END IF;
    END LOOP;
    usage:=p_evidence->'usage';
    details:=usage->'input_tokens_details';
    IF jsonb_typeof(usage) IS DISTINCT FROM 'object'
       OR usage - ARRAY['input_tokens','output_tokens','total_tokens',
            'input_tokens_details','output_tokens_details']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(usage))<>5
       OR jsonb_typeof(details) IS DISTINCT FROM 'object'
       OR details - ARRAY['cached_tokens','cache_write_tokens']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(details))<>2
       OR jsonb_typeof(usage->'output_tokens_details') IS DISTINCT FROM 'object'
       OR (usage->'output_tokens_details') - 'reasoning_tokens'<>'{}'::jsonb
    THEN RAISE EXCEPTION 'Model recovery usage unavailable.'; END IF;
    FOREACH key IN ARRAY ARRAY['input_tokens','output_tokens','total_tokens'] LOOP
        IF jsonb_typeof(usage->key) IS DISTINCT FROM 'number'
           OR usage->>key !~ '^[0-9]{1,12}$'
        THEN RAISE EXCEPTION 'Model recovery usage unavailable.'; END IF;
    END LOOP;
    FOREACH key IN ARRAY ARRAY['cached_tokens','cache_write_tokens'] LOOP
        IF jsonb_typeof(details->key) IS DISTINCT FROM 'number'
           OR details->>key !~ '^[0-9]{1,12}$'
        THEN RAISE EXCEPTION 'Model recovery usage unavailable.'; END IF;
    END LOOP;
    IF jsonb_typeof(usage->'output_tokens_details'->'reasoning_tokens')
            IS DISTINCT FROM 'number'
       OR usage->'output_tokens_details'->>'reasoning_tokens' !~ '^[0-9]{1,12}$'
       OR jsonb_typeof(p_evidence->'amount_usd_nano') IS DISTINCT FROM 'number'
       OR p_evidence->>'amount_usd_nano' !~ '^[0-9]{1,16}$'
    THEN RAISE EXCEPTION 'Model recovery usage unavailable.'; END IF;
    incoming:=(usage->>'input_tokens')::bigint;
    outgoing:=(usage->>'output_tokens')::bigint;
    cached:=(details->>'cached_tokens')::bigint;
    written:=(details->>'cache_write_tokens')::bigint;
    reasoning:=(usage->'output_tokens_details'->>'reasoning_tokens')::bigint;
    IF incoming+outgoing<>(usage->>'total_tokens')::bigint
       OR cached+written>incoming OR reasoning>outgoing
       OR incoming>(policy->>'input_ceiling')::bigint
       OR outgoing>(policy->>(p_stage || '_output'))::bigint
       OR (policy->>'model'='gpt-6-luna'
            AND (incoming>922000 OR incoming+outgoing>1050000))
       OR (policy->>'model'='synthetic-model' AND (written<>0 OR reasoning<>0))
    THEN RAISE EXCEPTION 'Model recovery usage exceeds its frozen policy.'; END IF;
    IF policy->>'model'='gpt-6-luna'
       AND policy->>'settlement'='openai-direct-gpt6-luna-standard-2026-09-23-v1' THEN
        IF incoming<=272000 THEN
            amount:=(incoming-cached-written)*100+cached*10+written*125+outgoing*500;
        ELSE
            amount:=(incoming-cached-written)*200+cached*20+written*250+outgoing*750;
        END IF;
    ELSIF policy->>'model'='synthetic-model' AND policy->>'synthetic'='true' THEN
        amount:=(incoming-cached)*(policy->>'input_rate')::bigint
            +cached*(policy->>'cached_input_rate')::bigint
            +outgoing*(policy->>'output_rate')::bigint;
    ELSE RAISE EXCEPTION 'Model recovery frozen pricing unavailable.';
    END IF;
    IF amount IS NULL OR amount IS DISTINCT FROM (p_evidence->>'amount_usd_nano')::bigint
       OR released IS NULL OR released<1 OR amount<0 OR amount>released
       OR account.held_units<released OR control.held_units<released
    THEN RAISE EXCEPTION 'Model recovery accounting unavailable.'; END IF;
    INSERT INTO gmi.model_cost_recoveries(kind,operation_id,stage,owner_user_id,
        prior_sha256,prior_state,evidence,response_id,settled_usd_nano,released_units,
        actor_sha256)
    VALUES(p_kind,p_operation,p_stage,owner_id,p_expected_sha256,item,p_evidence,
        p_evidence->>'response_id',amount,released,
        encode(sha256(convert_to(session_user,'UTF8')),'hex'))
    RETURNING * INTO receipt;
    IF p_kind='translation' THEN
        UPDATE gmi.report_translation_attempts SET progress='failed_after_settlement',
            updated_at=greatest(clock_timestamp(),updated_at),settled_usd_nano=amount,
            slot_released=true WHERE attempt_id=p_operation;
    ELSIF p_kind='research' THEN
        IF p_stage='extraction' THEN
            UPDATE gmi.research_cost_operations SET extraction_state='settled',
                extraction_spent=amount,slot_released=slot_done WHERE operation_id=p_operation;
        ELSE
            UPDATE gmi.research_cost_operations SET synthesis_state='settled',
                synthesis_spent=amount,slot_released=slot_done WHERE operation_id=p_operation;
        END IF;
    ELSE
        IF p_stage='extraction' THEN
            UPDATE gmi.strategy_attempts SET synthesis_state='settled',synthesis_spent=amount,
                state=CASE WHEN slot_done THEN 'failed' ELSE 'uncertain' END,
                slot_released=slot_done,updated_at=greatest(clock_timestamp(),updated_at)
                WHERE run_id=p_operation;
        ELSE
            UPDATE gmi.strategy_attempts SET review_state='settled',review_spent=amount,
                state=CASE WHEN slot_done THEN 'failed' ELSE 'uncertain' END,
                slot_released=slot_done,updated_at=greatest(clock_timestamp(),updated_at)
                WHERE run_id=p_operation;
        END IF;
    END IF;
    UPDATE gmi.research_cost_control SET held_units=held_units-released,
        spent_units=spent_units+amount,active_count=active_count-CASE WHEN slot_done THEN 1 ELSE 0 END
        WHERE singleton=1;
    UPDATE gmi.research_cost_owners SET held_units=held_units-released,
        spent_units=spent_units+amount,active_count=active_count-CASE WHEN slot_done THEN 1 ELSE 0 END
        WHERE owner_user_id=owner_id;
    RETURN to_jsonb(receipt);
END;
$model_reconcile$;
"""  # noqa: E501

AVAILABILITY = """
CREATE FUNCTION gmi.research_cost_availability(p_owner uuid) RETURNS text
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $cost_availability$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN 'authentication_required'; END IF;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO account FROM gmi.research_cost_owners
        WHERE owner_user_id=p_owner FOR UPDATE;
    IF control.singleton IS NULL OR account.owner_user_id IS NULL
    THEN RETURN 'unavailable'; END IF;
    IF NOT control.enabled OR NOT account.eligible THEN RETURN 'disabled'; END IF;
    IF control.active_count>=control.max_active
       OR account.active_count>=account.max_active THEN
        IF EXISTS(SELECT 1 FROM gmi.report_translation_attempts
                WHERE (owner_user_id=p_owner OR control.active_count>=control.max_active)
                    AND NOT slot_released AND progress='uncertain')
           OR EXISTS(SELECT 1 FROM gmi.research_cost_operations
                WHERE (owner_user_id=p_owner OR control.active_count>=control.max_active)
                    AND closed AND NOT slot_released)
           OR EXISTS(SELECT 1 FROM gmi.strategy_attempts
                WHERE (owner_user_id=p_owner OR control.active_count>=control.max_active)
                    AND state='uncertain' AND NOT slot_released)
        THEN RETURN 'recovery_required'; END IF;
        -- Never expose another owner's task, identity, counters or finances.
        RETURN 'busy';
    END IF;
    RETURN 'available';
END;
$cost_availability$;
"""  # noqa: E501

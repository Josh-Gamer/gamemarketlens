"""Inactive C fee owner: exact input-bound reservation, never provider dispatch."""

# Fixed candidate schema/functions. Installation and runtime grants are separate.
# ruff: noqa: E501
TABLE = "news_model_operations"
RESERVE_SIGNATURE = "reserve_news_models(uuid,uuid,bytea)"
DDL = """
CREATE TABLE gmi.news_model_operations (
    operation_id uuid PRIMARY KEY CHECK(operation_id<>'00000000-0000-0000-0000-000000000000'),
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    run_id uuid NOT NULL,
    binding_content bytea NOT NULL CHECK(octet_length(binding_content) BETWEEN 1 AND 16384),
    binding_sha256 text NOT NULL CHECK(binding_sha256=encode(sha256(binding_content),'hex')),
    binding jsonb NOT NULL CHECK(binding=convert_from(binding_content,'UTF8')::jsonb),
    policy jsonb NOT NULL CHECK(policy=binding->'cost'),
    extraction_reserved bigint NOT NULL CHECK(extraction_reserved BETWEEN 1 AND 9000000000000000),
    synthesis_reserved bigint NOT NULL CHECK(synthesis_reserved BETWEEN 1 AND 9000000000000000),
    extraction_state text NOT NULL DEFAULT 'reserved' CHECK(extraction_state IN('reserved','dispatched','settled','released')),
    synthesis_state text NOT NULL DEFAULT 'reserved' CHECK(synthesis_state IN('reserved','dispatched','settled','released')),
    extraction_spent bigint CHECK(extraction_spent BETWEEN 0 AND extraction_reserved),
    synthesis_spent bigint CHECK(synthesis_spent BETWEEN 0 AND synthesis_reserved),
    CHECK((extraction_state='settled')=(extraction_spent IS NOT NULL)),
    CHECK((synthesis_state='settled')=(synthesis_spent IS NOT NULL)),
    closed boolean NOT NULL DEFAULT false,
    slot_released boolean NOT NULL DEFAULT false,
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(char_length(session_policy) BETWEEN 1 AND 128),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    deadline_at timestamptz NOT NULL CHECK(isfinite(deadline_at) AND deadline_at=created_at+interval '270 seconds'),
    closed_at timestamptz CHECK(isfinite(closed_at) AND closed_at>=created_at),
    UNIQUE(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,run_id) REFERENCES gmi.news_collection_runs(owner_user_id,run_id),
    FOREIGN KEY(owner_user_id,attempt_id) REFERENCES gmi.daily_product_attempts(owner_user_id,attempt_id),
    CHECK(binding->>'owner_user_id' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(binding->>'attempt_id' IS NOT DISTINCT FROM attempt_id::text),
    CHECK(binding->>'operation_id' IS NOT DISTINCT FROM operation_id::text),
    CHECK((NOT slot_released OR closed) AND closed=(closed_at IS NOT NULL)),
    CHECK(NOT closed OR (extraction_state<>'reserved' AND synthesis_state<>'reserved')),
    CHECK((extraction_state<>'released' AND synthesis_state<>'released') OR closed)
);
ALTER TABLE gmi.news_model_operations ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.news_model_operations FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.news_model_operations FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.news_model_operations TO gmi_auth_function_owner;
GRANT UPDATE(extraction_state,synthesis_state,extraction_spent,synthesis_spent,closed,slot_released,closed_at)
    ON gmi.news_model_operations TO gmi_auth_function_owner;
CREATE POLICY news_model_internal ON gmi.news_model_operations TO gmi_auth_function_owner
    USING(true) WITH CHECK(true);
"""

TRIGGERS = """
CREATE TRIGGER model_queue_permit BEFORE INSERT OR UPDATE ON gmi.news_model_operations
    FOR EACH ROW EXECUTE FUNCTION gmi.guard_model_queue();
CREATE TRIGGER model_risk_reservation BEFORE INSERT ON gmi.news_model_operations
    FOR EACH ROW EXECUTE FUNCTION gmi.guard_model_risk_reservation();
"""

RESERVE = """
CREATE FUNCTION gmi.reserve_news_models(p_owner uuid,p_operation uuid,p_binding bytea)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_model_reserve$
DECLARE linked gmi.daily_product_operations%ROWTYPE; journal gmi.news_collection_runs%ROWTYPE;
    control gmi.research_cost_control%ROWTYPE; account gmi.research_cost_owners%ROWTYPE;
    value jsonb; expected jsonb; plan jsonb; records bytea; cost jsonb;
    started timestamptz; deadline timestamptz; first_reserve bigint; second_reserve bigint; total bigint;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_binding IS NULL
       OR octet_length(p_binding) NOT BETWEEN 1 AND 16384
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News fee reservation unavailable.'; END IF;
    SELECT * INTO linked FROM gmi.daily_product_operations WHERE kind='news' AND operation_id=p_operation;
    IF linked.owner_user_id IS DISTINCT FROM p_owner
       OR gmi.require_product_job_operation(p_owner,'news',p_operation,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News fee product binding unavailable.'; END IF;
    records:=gmi.require_news_model_input(p_owner,linked.attempt_id,300);
    SELECT * INTO journal FROM gmi.news_collection_runs
        WHERE owner_user_id=p_owner AND attempt_id=linked.attempt_id;
    plan:=journal.binding->'plan'; cost:=plan->'cost';
    value:=convert_from(p_binding,'UTF8')::jsonb;
    IF jsonb_typeof(value) IS DISTINCT FROM 'object'
       OR jsonb_typeof(value->'created_at') IS DISTINCT FROM 'string'
    THEN RAISE EXCEPTION 'News fee binding fields unavailable.'; END IF;
    started:=(value->>'created_at')::timestamptz; deadline:=started+interval '270 seconds';
    IF NOT isfinite(started) OR started<journal.updated_at OR started>clock_timestamp()
       OR deadline<=clock_timestamp()
       OR deadline+interval '30 seconds'>gmi.news_plan_deadline(plan)
    THEN RAISE EXCEPTION 'News fee binding clock unavailable.'; END IF;
    expected:=jsonb_build_object('version','news-model-binding-v1','owner_user_id',p_owner,
        'attempt_id',linked.attempt_id,'request_sha256',journal.request_sha256,'operation_id',p_operation,
        'execution_sha256',encode(sha256(gmi.news_binding_canonical(plan,0)),'hex'),
        'authorization_reference',plan->'authorization_reference',
        'created_at',gmi.news_binding_time(started),'deadline_at',gmi.news_binding_time(deadline),
        'records_sha256',encode(sha256(records),'hex'),
        'research_prompt_sha256','3ca72f9f5599d533ffcf731af2e6e49469eb0cbaba11a204343dd22449e43bb3',
        'review_prompt_sha256','8ff2d1157373af45406b42ea2979ed372b50b6d8b6d35be25f7062fd4a7d0087',
        'cost',cost);
    IF value IS DISTINCT FROM expected
    THEN RAISE EXCEPTION 'News fee binding differs from saved authority.'; END IF;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO account FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    IF control.singleton IS NULL OR account.owner_user_id IS NULL OR NOT control.enabled
       OR NOT account.eligible OR control.active_count>=control.max_active OR account.active_count>=account.max_active
       OR (cost-ARRAY['version','extraction_output','synthesis_output','request_bytes'])
          IS DISTINCT FROM (control.policy-ARRAY['version','extraction_output','synthesis_output','request_bytes'])
    THEN RAISE EXCEPTION 'News fee controls unavailable.'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.news_model_operations WHERE operation_id=p_operation
            OR (owner_user_id=p_owner AND attempt_id=linked.attempt_id))
       OR EXISTS(SELECT 1 FROM gmi.model_executions WHERE operation_id=p_operation)
    THEN RAISE EXCEPTION 'News fee operation already exists.'; END IF;
    first_reserve:=(cost->>'input_ceiling')::bigint*(cost->>'input_rate')::bigint
        +(cost->>'extraction_output')::bigint*(cost->>'output_rate')::bigint;
    second_reserve:=(cost->>'input_ceiling')::bigint*(cost->>'input_rate')::bigint
        +(cost->>'synthesis_output')::bigint*(cost->>'output_rate')::bigint;
    total:=first_reserve+second_reserve;
    IF total IS NULL OR first_reserve<=0 OR second_reserve<=0 OR total>9000000000000000
       OR (control.limit_units IS NOT NULL AND control.spent_units+control.held_units+total>control.limit_units)
       OR (account.limit_units IS NOT NULL AND account.spent_units+account.held_units+total>account.limit_units)
    THEN RAISE EXCEPTION 'News fee budget unavailable.'; END IF;
    INSERT INTO gmi.news_model_operations(operation_id,owner_user_id,attempt_id,run_id,
        binding_content,binding_sha256,binding,policy,extraction_reserved,synthesis_reserved,
        session_id,credential_digest,session_policy,created_at,deadline_at)
    VALUES(p_operation,p_owner,linked.attempt_id,journal.run_id,
        gmi.news_binding_canonical(value,0),encode(sha256(gmi.news_binding_canonical(value,0)),'hex'),
        value,cost,first_reserve,second_reserve,
        NULLIF(current_setting('app.password_session_id',true),'')::uuid,
        decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'),
        NULLIF(current_setting('app.password_policy_version',true),''),started,deadline);
    UPDATE gmi.research_cost_control SET held_units=held_units+total,active_count=active_count+1 WHERE singleton=1;
    UPDATE gmi.research_cost_owners SET held_units=held_units+total,active_count=active_count+1 WHERE owner_user_id=p_owner;
    RETURN encode(sha256(gmi.news_binding_canonical(value,0)),'hex');
END;
$news_model_reserve$;
"""

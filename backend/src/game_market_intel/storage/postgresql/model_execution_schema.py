"""Durable remote execution evidence; no prompt, output, secret or usage refund."""

TABLES = ("model_executions", "model_execution_releases")
FUNCTIONS = (
    "model_execution_item",
    "record_model_execution",
    "release_model_execution",
)

DDL = """
CREATE TABLE gmi.model_executions (
    kind text NOT NULL CHECK(kind IN ('research','translation','strategy')),
    operation_id uuid NOT NULL,
    stage text NOT NULL CHECK(stage IN ('extraction','synthesis','translation')),
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    binding jsonb NOT NULL CHECK(jsonb_typeof(binding)='object'
        AND octet_length(binding::text)<=1024),
    response_id text UNIQUE CHECK(response_id ~ '^resp_[A-Za-z0-9_-]{1,160}$'),
    observation jsonb CHECK(jsonb_typeof(observation)='object'
        AND octet_length(observation::text)<=2048),
    remote_status text NOT NULL DEFAULT 'unknown' CHECK(remote_status IN
        ('unknown','queued','in_progress','completed','failed','incomplete','cancelled')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(isfinite(created_at)),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(isfinite(updated_at) AND updated_at>=created_at),
    PRIMARY KEY(kind,operation_id,stage),
    CHECK((observation IS NULL)=(response_id IS NULL)),
    CHECK((remote_status='unknown')=(observation IS NULL))
);
CREATE TABLE gmi.model_execution_releases (
    kind text NOT NULL CHECK(kind IN ('research','translation','strategy')),
    operation_id uuid NOT NULL,
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    prior_state_sha256 text NOT NULL CHECK(prior_state_sha256 ~ '^[0-9a-f]{64}$'),
    terminal_evidence jsonb NOT NULL CHECK(jsonb_typeof(terminal_evidence)='array'
        AND jsonb_array_length(terminal_evidence) BETWEEN 1 AND 2
        AND octet_length(terminal_evidence::text)<=8192),
    released_at timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(isfinite(released_at)),
    PRIMARY KEY(kind,operation_id)
);
"""

ITEM = """
CREATE FUNCTION gmi.model_execution_item(p_owner uuid,p_kind text,p_operation uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $execution_item$
DECLARE item jsonb;
BEGIN
    -- Internal only. Callers already hold global then owner locks.
    IF p_kind='research' THEN
        SELECT to_jsonb(t) || jsonb_build_object(
            'session_id',b.session_id,'credential_digest',b.credential_digest,
            'session_policy',b.policy_version)
        INTO item FROM gmi.research_cost_operations t
        JOIN gmi.password_cost_bindings b USING(operation_id,owner_user_id)
        WHERE t.operation_id=p_operation AND t.owner_user_id=p_owner FOR UPDATE OF t;
    ELSIF p_kind='translation' THEN
        SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t
            WHERE attempt_id=p_operation AND owner_user_id=p_owner FOR UPDATE;
    ELSIF p_kind='strategy' THEN
        SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
            WHERE run_id=p_operation AND owner_user_id=p_owner FOR UPDATE;
    END IF;
    IF item IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR item->>'session_id' IS DISTINCT FROM
        NULLIF(current_setting('app.password_session_id',true),'')
       OR item->>'credential_digest' IS DISTINCT FROM
        ('\\x' || NULLIF(current_setting('app.password_credential_digest',true),''))
       OR item->>'session_policy' IS DISTINCT FROM
        NULLIF(current_setting('app.password_policy_version',true),'')
    THEN RAISE EXCEPTION 'Model execution binding unavailable.'; END IF;
    RETURN item;
END;
$execution_item$;
"""

RECORD = """
CREATE FUNCTION gmi.record_model_execution(
    p_owner uuid,p_kind text,p_operation uuid,p_stage text,
    p_binding jsonb,p_observation jsonb
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $execution_record$
DECLARE
    item jsonb;
    policy jsonb;
    state text;
    prior gmi.model_executions%ROWTYPE;
    status text;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    item:=gmi.model_execution_item(p_owner,p_kind,p_operation);
    policy:=CASE WHEN p_kind='strategy' THEN item->'plan'->'cost' ELSE item->'policy' END;
    state:=CASE
        WHEN p_kind='translation' AND p_stage='translation' THEN item->>'progress'
        WHEN p_kind='research' AND p_stage IN ('extraction','synthesis')
            THEN item->>(p_stage || '_state')
        WHEN p_kind='strategy' AND p_stage IN ('extraction','synthesis')
            THEN item->>(CASE p_stage WHEN 'extraction' THEN 'synthesis_state'
                ELSE 'review_state' END) END;
    IF p_binding IS NULL OR jsonb_typeof(p_binding) IS DISTINCT FROM 'object'
       OR p_binding-ARRAY['operation_id','stage','model','request_sha256']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(p_binding))<>4
       OR p_binding->>'operation_id' IS DISTINCT FROM p_operation::text
       OR p_binding->>'stage' IS DISTINCT FROM p_stage
       OR p_binding->>'model' IS DISTINCT FROM policy->>'model'
       OR p_binding->>'request_sha256' IS NULL
       OR p_binding->>'request_sha256' !~ '^[0-9a-f]{64}$'
       OR octet_length(p_binding::text)>1024 OR state IS NULL
    THEN RAISE EXCEPTION 'Model request binding unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.model_executions
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage;
    IF p_observation IS NULL THEN
        IF prior.operation_id IS NOT NULL OR state<>'dispatched'
           OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
           OR item->>'slot_released' IS DISTINCT FROM 'false'
           OR (p_kind='research' AND item->>'closed' IS DISTINCT FROM 'false')
           OR (p_kind='strategy' AND item->>'state' IS DISTINCT FROM 'running')
        THEN RAISE EXCEPTION 'Model request registration unavailable.'; END IF;
        INSERT INTO gmi.model_executions(kind,operation_id,stage,owner_user_id,binding)
            VALUES(p_kind,p_operation,p_stage,p_owner,p_binding);
        RETURN true;
    END IF;
    status:=p_observation->>'status';
    IF prior.operation_id IS NULL OR prior.owner_user_id<>p_owner
       OR prior.binding IS DISTINCT FROM p_binding
       OR jsonb_typeof(p_observation) IS DISTINCT FROM 'object'
       OR p_observation-ARRAY['binding','response_id','status','response_sha256']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(p_observation))<>4
       OR p_observation->'binding' IS DISTINCT FROM p_binding
       OR status IS NULL OR status NOT IN
            ('queued','in_progress','completed','failed','incomplete','cancelled')
       OR p_observation->>'response_id' IS NULL
       OR p_observation->>'response_id' !~ '^resp_[A-Za-z0-9_-]{1,160}$'
       OR p_observation->>'response_sha256' IS NULL
       OR p_observation->>'response_sha256' !~ '^[0-9a-f]{64}$'
       OR octet_length(p_observation::text)>2048
       OR (prior.response_id IS NOT NULL
           AND prior.response_id IS DISTINCT FROM p_observation->>'response_id')
       OR (prior.remote_status IN ('completed','failed','incomplete','cancelled')
           AND prior.observation IS DISTINCT FROM p_observation)
       OR (prior.remote_status='in_progress' AND status='queued')
    THEN RAISE EXCEPTION 'Model response binding unavailable.'; END IF;
    IF prior.observation IS DISTINCT FROM p_observation THEN
        UPDATE gmi.model_executions SET observation=p_observation,
            response_id=p_observation->>'response_id',remote_status=status,
            updated_at=greatest(clock_timestamp(),updated_at)
            WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage;
    END IF;
    RETURN true;
END;
$execution_record$;
"""  # noqa: E501

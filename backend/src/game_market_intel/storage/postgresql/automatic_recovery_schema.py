"""SC20 recovery custody: finite lookup leases and provisions separate from usage."""

# Reviewed SQL is kept byte-exact in the restricted catalog.
# ruff: noqa: E501

TABLES = (
    "model_recovery_control",
    "model_recovery_changes",
    "model_recovery_jobs",
    "model_recovery_checks",
)
FUNCTIONS = (
    "configure_model_recovery",
    "enqueue_model_recovery",
    "claim_model_recovery",
    "finish_model_recovery",
    "next_model_recovery",
    "reconcile_bound_model_cost",
)
PUBLIC_FUNCTIONS = (
    "claim_model_recovery(uuid)",
    "finish_model_recovery(uuid,jsonb)",
    "next_model_recovery()",
)

DDL = """
CREATE TABLE gmi.model_recovery_control (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    enabled boolean NOT NULL,
    policy_version text NOT NULL CHECK(policy_version='bound-model-recovery-v1')
);
INSERT INTO gmi.model_recovery_control VALUES(1,false,'bound-model-recovery-v1');
CREATE TABLE gmi.model_recovery_changes (
    request_id uuid PRIMARY KEY,
    prior_enabled boolean NOT NULL,
    enabled boolean NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(changed_at)),
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$')
);
CREATE TABLE gmi.model_recovery_jobs (
    kind text NOT NULL CHECK(kind IN ('research','translation','strategy')),
    operation_id uuid NOT NULL,
    stage text NOT NULL CHECK(stage IN ('extraction','synthesis','translation')),
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    held_units bigint NOT NULL CHECK(held_units BETWEEN 1 AND 4500000000000000),
    isolated_at timestamptz NOT NULL CHECK(isfinite(isolated_at)),
    deadline timestamptz NOT NULL CHECK(deadline=isolated_at+interval '24 hours'),
    next_at timestamptz NOT NULL CHECK(isfinite(next_at) AND next_at<=deadline),
    state text NOT NULL DEFAULT 'waiting' CHECK(state IN ('waiting','leased','settled','provisioned')),
    attempts integer NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 4),
    lease_id uuid UNIQUE,
    lease_expires timestamptz CHECK(isfinite(lease_expires)),
    provisioned_at timestamptz CHECK(isfinite(provisioned_at) AND provisioned_at>=deadline),
    provisioned_units bigint NOT NULL DEFAULT 0 CHECK(provisioned_units IN (0,held_units)),
    settled_at timestamptz CHECK(isfinite(settled_at)),
    PRIMARY KEY(kind,operation_id,stage),
    CHECK((provisioned_at IS NULL)=(provisioned_units=0)),
    CHECK((state='leased')=(lease_id IS NOT NULL AND lease_expires IS NOT NULL)),
    CHECK((state='settled')=(settled_at IS NOT NULL)),
    CHECK(state<>'provisioned' OR provisioned_at IS NOT NULL)
);
CREATE INDEX model_recovery_due ON gmi.model_recovery_jobs(next_at)
    WHERE state IN ('waiting','leased');
CREATE TABLE gmi.model_recovery_checks (
    lease_id uuid PRIMARY KEY,
    kind text NOT NULL,
    operation_id uuid NOT NULL,
    stage text NOT NULL,
    attempt integer NOT NULL CHECK(attempt BETWEEN 1 AND 4),
    issued_at timestamptz NOT NULL CHECK(isfinite(issued_at)),
    expires_at timestamptz NOT NULL CHECK(isfinite(expires_at) AND expires_at>issued_at),
    result jsonb CHECK(jsonb_typeof(result)='object' AND octet_length(result::text)<=16384),
    finished_at timestamptz CHECK(isfinite(finished_at) AND finished_at>=issued_at),
    FOREIGN KEY(kind,operation_id,stage)
        REFERENCES gmi.model_recovery_jobs(kind,operation_id,stage) ON DELETE RESTRICT,
    UNIQUE(kind,operation_id,stage,attempt),
    CHECK((result IS NULL)=(finished_at IS NULL))
);
"""

ENQUEUE = """
CREATE FUNCTION gmi.enqueue_model_recovery(p_kind text,p_operation uuid)
RETURNS integer LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $auto_enqueue$
DECLARE item jsonb; stamp timestamptz; stage text; stages text[];
    field text; progress text; held bigint; inserted integer:=0; count_added integer;
BEGIN
    -- Internal: caller owns policy/global locks; no private content is selected.
    item:=gmi.inspect_model_cost_recovery(p_kind,p_operation)->'state';
    IF item->>'slot_released' IS DISTINCT FROM 'true' THEN RETURN 0; END IF;
    SELECT min(value) INTO stamp FROM (
        SELECT isolated_at AS value FROM gmi.model_risk_isolations
            WHERE kind=p_kind AND operation_id=p_operation
        UNION ALL
        SELECT released_at FROM gmi.model_execution_releases
            WHERE kind=p_kind AND operation_id=p_operation) stamps;
    IF stamp IS NULL THEN RETURN 0; END IF;
    stages:=CASE WHEN p_kind='translation' THEN ARRAY['translation']
        ELSE ARRAY['extraction','synthesis'] END;
    FOREACH stage IN ARRAY stages LOOP
        field:=CASE WHEN p_kind='strategy' THEN
            CASE stage WHEN 'extraction' THEN 'synthesis' ELSE 'review' END ELSE stage END;
        progress:=CASE WHEN p_kind='translation' THEN item->>'progress'
            ELSE item->>(field || '_state') END;
        IF progress NOT IN ('dispatched','uncertain') THEN CONTINUE; END IF;
        held:=CASE WHEN p_kind='translation' THEN (item->>'reserved_units')::bigint
            ELSE (item->>(field || '_reserved'))::bigint END;
        INSERT INTO gmi.model_recovery_jobs(kind,operation_id,stage,owner_user_id,
            held_units,isolated_at,deadline,next_at)
        VALUES(p_kind,p_operation,stage,(item->>'owner_user_id')::uuid,held,
            stamp,stamp+interval '24 hours',stamp+interval '60 seconds')
        ON CONFLICT ON CONSTRAINT model_recovery_jobs_pkey DO NOTHING;
        GET DIAGNOSTICS count_added=ROW_COUNT;
        inserted:=inserted+count_added;
    END LOOP;
    RETURN inserted;
END;
$auto_enqueue$;
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_model_recovery(p_request uuid,p_expected boolean,p_enabled boolean)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $auto_configure$
DECLARE control gmi.model_recovery_control%ROWTYPE; receipt gmi.model_recovery_changes%ROWTYPE;
BEGIN
__OPERATOR_GUARD__
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO control FROM gmi.model_recovery_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO receipt FROM gmi.model_recovery_changes WHERE request_id=p_request;
    IF FOUND THEN
        IF receipt.prior_enabled IS DISTINCT FROM p_expected
           OR receipt.enabled IS DISTINCT FROM p_enabled
        THEN RAISE EXCEPTION 'Model recovery configuration conflict.'; END IF;
        RETURN to_jsonb(receipt);
    END IF;
    IF p_expected IS NULL OR p_enabled IS NULL OR control.singleton IS NULL
       OR control.enabled IS DISTINCT FROM p_expected
       OR EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_jobs WHERE state='leased')
    THEN RAISE EXCEPTION 'Close and drain before model recovery configuration.'; END IF;
    UPDATE gmi.model_recovery_control SET enabled=p_enabled WHERE singleton=1;
    INSERT INTO gmi.model_recovery_changes(request_id,prior_enabled,enabled,actor_sha256)
    VALUES(p_request,p_expected,p_enabled,encode(sha256(convert_to(session_user,'UTF8')),'hex'))
    RETURNING * INTO receipt;
    RETURN to_jsonb(receipt);
END;
$auto_configure$;
"""

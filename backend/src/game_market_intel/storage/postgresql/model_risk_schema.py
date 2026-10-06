"""Finite unknown execution exposure, separately bounded from execution and money."""

# Keep reviewed PostgreSQL function literals byte-exact in the catalog.
# ruff: noqa: E501
TABLES = ("model_risk_control", "model_risk_changes", "model_risk_isolations")
FUNCTIONS = (
    "configure_model_risk",
    "model_risk_availability",
    "guard_model_risk_reservation",
    "refresh_model_risk",
)

DDL = """
CREATE TABLE gmi.model_risk_control (
    singleton integer PRIMARY KEY CHECK(singleton=1),
    enabled boolean NOT NULL,
    max_active integer NOT NULL CHECK(max_active BETWEEN 1 AND 3),
    max_unresolved integer NOT NULL CHECK(max_unresolved BETWEEN max_active AND 12),
    max_held_units bigint NOT NULL CHECK(max_held_units BETWEEN 1 AND 9000000000000000)
);
CREATE TABLE gmi.model_risk_changes (
    change_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    prior_sha256 text NOT NULL CHECK(prior_sha256 ~ '^[0-9a-f]{64}$'),
    configuration jsonb NOT NULL CHECK(jsonb_typeof(configuration)='object'
        AND octet_length(configuration::text)<=1024),
    actor_sha256 text NOT NULL CHECK(actor_sha256 ~ '^[0-9a-f]{64}$'),
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(changed_at))
);
CREATE TABLE gmi.model_risk_isolations (
    kind text NOT NULL CHECK(kind IN ('research','translation','strategy')),
    operation_id uuid NOT NULL,
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    stages text[] NOT NULL CHECK(cardinality(stages) BETWEEN 1 AND 2
        AND stages <@ ARRAY['extraction','synthesis','translation']::text[]),
    prior_state_sha256 text NOT NULL CHECK(prior_state_sha256 ~ '^[0-9a-f]{64}$'),
    held_units bigint NOT NULL CHECK(held_units BETWEEN 1 AND 9000000000000000),
    isolated_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(isolated_at)),
    resolved_at timestamptz CHECK(isfinite(resolved_at) AND resolved_at>=isolated_at),
    PRIMARY KEY(kind,operation_id)
);
CREATE INDEX model_risk_open ON gmi.model_risk_isolations(owner_user_id)
    WHERE resolved_at IS NULL;
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_model_risk(
    p_expected_sha256 text,p_enabled boolean,p_active integer,
    p_unresolved integer,p_held bigint
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $risk_configure$
DECLARE prior jsonb; next_value jsonb; control gmi.research_cost_control%ROWTYPE;
BEGIN
    PERFORM gmi.password_policy_lock();
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT to_jsonb(t) INTO prior FROM gmi.model_risk_control t WHERE singleton=1;
    prior:=coalesce(prior,'null'::jsonb);
    IF p_expected_sha256 IS DISTINCT FROM
        encode(sha256(convert_to(prior::text,'UTF8')),'hex')
       OR control.singleton IS NULL OR control.enabled OR control.active_count<>0
       OR p_enabled IS NULL OR p_active IS NULL OR p_unresolved IS NULL OR p_held IS NULL
       OR p_active NOT BETWEEN 1 AND 3 OR p_unresolved NOT BETWEEN p_active AND 12
       OR p_held NOT BETWEEN 1 AND 9000000000000000 OR p_held<control.held_units
       OR p_unresolved<(SELECT count(*) FROM gmi.model_risk_isolations
            WHERE resolved_at IS NULL)
    THEN RAISE EXCEPTION 'Model risk configuration requires a quiescent reviewed state.';
    END IF;
    INSERT INTO gmi.model_risk_control VALUES(1,p_enabled,p_active,p_unresolved,p_held)
        ON CONFLICT(singleton) DO UPDATE SET enabled=EXCLUDED.enabled,
        max_active=EXCLUDED.max_active,max_unresolved=EXCLUDED.max_unresolved,
        max_held_units=EXCLUDED.max_held_units;
    -- This explicit operator command is the sole adoption of the reviewed capacity.
    UPDATE gmi.research_cost_control SET max_active=p_active WHERE singleton=1;
    SELECT to_jsonb(t) INTO next_value FROM gmi.model_risk_control t WHERE singleton=1;
    INSERT INTO gmi.model_risk_changes(prior_sha256,configuration,actor_sha256)
        VALUES(p_expected_sha256,next_value,
            encode(sha256(convert_to(session_user,'UTF8')),'hex'));
    RETURN next_value;
END;
$risk_configure$;
"""

AVAILABILITY = """
CREATE FUNCTION gmi.model_risk_availability(p_owner uuid,p_reserve bigint)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $risk_available$
DECLARE control gmi.research_cost_control%ROWTYPE; risk gmi.model_risk_control%ROWTYPE;
BEGIN
    -- Internal only; the public entry owns password/session authorization.
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO risk FROM gmi.model_risk_control WHERE singleton=1;
    IF risk.singleton IS NULL OR NOT risk.enabled OR control.singleton IS NULL
       OR control.max_active<>risk.max_active OR p_reserve IS NULL OR p_reserve<0
    THEN RETURN 'disabled'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.model_risk_isolations
        WHERE owner_user_id=p_owner AND resolved_at IS NULL)
    THEN RETURN 'owner_risk_pending'; END IF;
    IF control.active_count+(SELECT count(*) FROM gmi.model_risk_isolations
            WHERE resolved_at IS NULL)>=risk.max_unresolved
       OR control.held_units+p_reserve>risk.max_held_units
    THEN RETURN 'risk_capacity'; END IF;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_owners
        WHERE owner_user_id=p_owner AND active_count>=1)
    THEN RETURN 'busy'; END IF;
    RETURN 'available';
END;
$risk_available$;
"""

GUARD = """
CREATE FUNCTION gmi.guard_model_risk_reservation() RETURNS trigger
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $risk_guard$
DECLARE item jsonb; reserve bigint; availability text;
BEGIN
    item:=to_jsonb(NEW);
    reserve:=CASE TG_TABLE_NAME
        WHEN 'research_cost_operations' THEN (item->>'extraction_reserved')::bigint+
            (item->>'synthesis_reserved')::bigint
        WHEN 'report_translation_attempts' THEN (item->>'reserved_units')::bigint
        WHEN 'strategy_attempts' THEN (item->>'synthesis_reserved')::bigint+
            (item->>'review_reserved')::bigint END;
    IF reserve IS NULL OR reserve<=0
    THEN RAISE EXCEPTION 'Model risk reservation unavailable.'; END IF;
    availability:=gmi.model_risk_availability((item->>'owner_user_id')::uuid,reserve);
    IF availability<>'available' THEN
        RAISE EXCEPTION 'Model risk admission unavailable.' USING DETAIL=availability;
    END IF;
    RETURN NEW;
END;
$risk_guard$;
"""

REFRESH = """
CREATE FUNCTION gmi.refresh_model_risk(p_kind text,p_operation uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $risk_refresh$
DECLARE item gmi.model_risk_isolations%ROWTYPE; selected_stage text;
BEGIN
    -- Internal only; caller owns the global lock and completion/operator proof.
    SELECT * INTO item FROM gmi.model_risk_isolations
        WHERE kind=p_kind AND operation_id=p_operation FOR UPDATE;
    IF item.operation_id IS NULL OR item.resolved_at IS NOT NULL THEN RETURN false; END IF;
    FOREACH selected_stage IN ARRAY item.stages LOOP
        IF NOT EXISTS(SELECT 1 FROM gmi.model_executions e
                WHERE e.kind=p_kind AND e.operation_id=p_operation
                    AND e.owner_user_id=item.owner_user_id AND e.stage=selected_stage
                    AND e.remote_status IN ('completed','failed','incomplete','cancelled'))
           AND NOT EXISTS(SELECT 1 FROM gmi.model_cost_recoveries e
                WHERE e.kind=p_kind AND e.operation_id=p_operation
                    AND e.owner_user_id=item.owner_user_id AND e.stage=selected_stage)
        THEN RETURN false; END IF;
    END LOOP;
    UPDATE gmi.model_risk_isolations SET resolved_at=greatest(clock_timestamp(),isolated_at)
        WHERE kind=p_kind AND operation_id=p_operation;
    -- Unknown usage still retains its financial hold; no active counter is changed.
    RETURN true;
END;
$risk_refresh$;
"""  # noqa: E501

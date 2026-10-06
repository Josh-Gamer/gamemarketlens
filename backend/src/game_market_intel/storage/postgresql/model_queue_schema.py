"""Durable bounded FIFO tickets; no inputs, outputs or retry authorization."""

# Keep PostgreSQL catalog literals byte-exact.
# ruff: noqa: E501
TABLES = ("model_queue", "model_queue_recoveries")
FUNCTIONS = ("model_queue_command", "reap_model_queue", "guard_model_queue")
DDL = """
CREATE TABLE gmi.model_queue (
    kind text NOT NULL CHECK(kind IN ('research','translation','strategy')),
    operation_id uuid NOT NULL,
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(char_length(session_policy) BETWEEN 1 AND 128),
    state text NOT NULL CHECK(state IN
        ('waiting','ready','running','recovering','finished','cancelled','expired')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(created_at)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND deadline>created_at),
    finished_at timestamptz CHECK(isfinite(finished_at) AND finished_at>=created_at),
    PRIMARY KEY(kind,operation_id),
    CHECK((state IN ('finished','cancelled','expired'))=(finished_at IS NOT NULL))
);
CREATE UNIQUE INDEX model_queue_one_waiting ON gmi.model_queue(owner_user_id)
    WHERE state='waiting';
CREATE UNIQUE INDEX model_queue_one_active ON gmi.model_queue(owner_user_id)
    WHERE state IN ('ready','running','recovering');
CREATE INDEX model_queue_order ON gmi.model_queue(created_at,operation_id)
    WHERE state='waiting';
CREATE TABLE gmi.model_queue_recoveries (
    kind text NOT NULL,
    operation_id uuid NOT NULL,
    prior_sha256 text NOT NULL CHECK(prior_sha256 ~ '^[0-9a-f]{64}$'),
    released_undispatched bigint NOT NULL CHECK(released_undispatched>=0),
    retained_unknown bigint NOT NULL CHECK(retained_unknown>=0),
    recovered_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(recovered_at)),
    PRIMARY KEY(kind,operation_id),
    FOREIGN KEY(kind,operation_id) REFERENCES gmi.model_queue(kind,operation_id)
        ON DELETE RESTRICT
);
"""

COMMAND = """
CREATE FUNCTION gmi.model_queue_command(
    p_owner uuid,p_kind text,p_operation uuid,p_action text
) RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $queue_command$
DECLARE item gmi.model_queue%ROWTYPE; head gmi.model_queue%ROWTYPE; status text;
    control gmi.research_cost_control%ROWTYPE; risk gmi.model_risk_control%ROWTYPE;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_kind IS NULL OR p_kind NOT IN ('research','translation','strategy')
       OR p_operation IS NULL OR p_action IS NULL
       OR p_action NOT IN ('enter','claim','cancel')
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN 'authentication_required'; END IF;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO risk FROM gmi.model_risk_control WHERE singleton=1;
    IF control.singleton IS NULL OR NOT control.enabled OR risk.singleton IS NULL
       OR NOT risk.enabled OR control.max_active<>risk.max_active
    THEN RETURN 'disabled'; END IF;
    -- Finite on-demand recovery only; read/PDF/health requests do not sweep or poll.
    PERFORM gmi.reap_model_queue();
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1;
    SELECT * INTO item FROM gmi.model_queue WHERE kind=p_kind AND operation_id=p_operation;
    IF item.operation_id IS NOT NULL AND (
        item.owner_user_id<>p_owner OR item.session_id IS DISTINCT FROM
            NULLIF(current_setting('app.password_session_id',true),'')::uuid
        OR item.credential_digest IS DISTINCT FROM decode(
            NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
        OR item.session_policy IS DISTINCT FROM
            NULLIF(current_setting('app.password_policy_version',true),''))
    THEN RETURN 'authentication_required'; END IF;
    IF p_action='cancel' THEN
        IF item.state IN ('waiting','ready') THEN
            UPDATE gmi.model_queue SET state='cancelled',finished_at=clock_timestamp()
                WHERE kind=p_kind AND operation_id=p_operation;
        END IF;
        RETURN 'cancelled';
    END IF;
    IF p_action='enter' THEN
        IF item.operation_id IS NOT NULL THEN RETURN 'queue_duplicate'; END IF;
        IF EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE owner_user_id=p_owner AND state='waiting')
        THEN RETURN 'queue_duplicate'; END IF;
        IF (SELECT count(*) FROM gmi.model_queue WHERE state='waiting')>=12
        THEN RETURN 'queue_full'; END IF;
        status:=gmi.model_risk_availability(p_owner,0);
        IF status='risk_capacity' AND control.active_count>0
           AND control.held_units<=risk.max_held_units THEN status:='busy'; END IF;
        IF status NOT IN ('available','busy') THEN RETURN status; END IF;
        IF NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners
            WHERE owner_user_id=p_owner AND eligible)
        THEN RETURN 'disabled'; END IF;
        INSERT INTO gmi.model_queue(kind,operation_id,owner_user_id,session_id,
            credential_digest,session_policy,state,deadline)
        VALUES(p_kind,p_operation,p_owner,
            NULLIF(current_setting('app.password_session_id',true),'')::uuid,
            decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'),
            NULLIF(current_setting('app.password_policy_version',true),''),
            'waiting',clock_timestamp()+interval '60 seconds');
        SELECT * INTO item FROM gmi.model_queue WHERE kind=p_kind AND operation_id=p_operation;
    END IF;
    IF item.operation_id IS NULL OR item.state NOT IN ('waiting','ready')
    THEN RETURN 'queue_expired'; END IF;
    IF item.state='ready' THEN RETURN 'ready'; END IF;
    status:=gmi.model_risk_availability(p_owner,0);
    IF status='risk_capacity' AND control.active_count>0
       AND control.held_units<=risk.max_held_units THEN status:='busy'; END IF;
    IF status NOT IN ('available','busy') THEN
        UPDATE gmi.model_queue SET state='cancelled',finished_at=clock_timestamp()
            WHERE kind=p_kind AND operation_id=p_operation;
        RETURN status;
    END IF;
    SELECT * INTO head FROM gmi.model_queue q
        WHERE q.state='waiting'
            AND NOT EXISTS(SELECT 1 FROM gmi.model_queue a
                WHERE a.owner_user_id=q.owner_user_id AND a.state IN ('ready','running','recovering'))
            AND NOT EXISTS(SELECT 1 FROM gmi.model_risk_isolations i
                WHERE i.owner_user_id=q.owner_user_id AND i.resolved_at IS NULL)
            AND EXISTS(SELECT 1 FROM gmi.research_cost_owners a
                WHERE a.owner_user_id=q.owner_user_id AND a.active_count=0 AND a.eligible)
        ORDER BY q.created_at,q.operation_id LIMIT 1;
    IF head.operation_id IS DISTINCT FROM p_operation OR head.kind IS DISTINCT FROM p_kind
       OR control.active_count+(SELECT count(*) FROM gmi.model_queue WHERE state='ready')>=risk.max_active
       OR control.active_count+(SELECT count(*) FROM gmi.model_queue WHERE state='ready')
            +(SELECT count(*) FROM gmi.model_risk_isolations WHERE resolved_at IS NULL)>=risk.max_unresolved
    THEN RETURN 'waiting'; END IF;
    UPDATE gmi.model_queue SET state='ready',deadline=clock_timestamp()+interval '15 seconds'
        WHERE kind=p_kind AND operation_id=p_operation;
    RETURN 'ready';
END;
$queue_command$;
"""

GUARD = """
CREATE FUNCTION gmi.guard_model_queue() RETURNS trigger
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $queue_guard$
DECLARE item jsonb:=to_jsonb(NEW); selected_kind text; identifier uuid;
    ticket gmi.model_queue%ROWTYPE;
BEGIN
    selected_kind:=CASE TG_TABLE_NAME WHEN 'research_cost_operations' THEN 'research'
        WHEN 'report_translation_attempts' THEN 'translation' ELSE 'strategy' END;
    identifier:=coalesce(item->>'operation_id',item->>'attempt_id',item->>'run_id')::uuid;
    SELECT * INTO ticket FROM gmi.model_queue WHERE kind=selected_kind AND operation_id=identifier;
    IF TG_OP='INSERT' THEN
        IF ticket.state IS DISTINCT FROM 'ready' OR ticket.deadline<=clock_timestamp()
           OR ticket.owner_user_id IS DISTINCT FROM (item->>'owner_user_id')::uuid
           OR ticket.session_id IS DISTINCT FROM
                NULLIF(current_setting('app.password_session_id',true),'')::uuid
           OR ticket.credential_digest IS DISTINCT FROM decode(
                NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
           OR ticket.session_policy IS DISTINCT FROM
                NULLIF(current_setting('app.password_policy_version',true),'')
        THEN RAISE EXCEPTION 'Model queue permit unavailable.'; END IF;
        UPDATE gmi.model_queue SET state='running',deadline=clock_timestamp()+interval '300 seconds'
            WHERE kind=selected_kind AND operation_id=identifier;
    ELSIF ticket.operation_id IS NOT NULL THEN
        IF ticket.state='recovering' THEN RETURN NEW; END IF;
        -- Only the independently reviewed operator path may settle fenced work.
        IF (ticket.state='expired' OR
            (ticket.state='running' AND ticket.deadline<=clock_timestamp()))
            AND NOT pg_has_role(session_user,'gmi_operator_runtime','member')
        THEN RAISE EXCEPTION 'Model queue execution expired.'; END IF;
        IF item->>'slot_released'='true' AND ticket.state='running' THEN
            UPDATE gmi.model_queue SET state='finished',finished_at=clock_timestamp()
                WHERE kind=selected_kind AND operation_id=identifier;
        END IF;
    END IF;
    RETURN NEW;
END;
$queue_guard$;
"""

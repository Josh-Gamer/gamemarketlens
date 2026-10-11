"""Minimal, append-only incident history projected from authoritative journals.

No private report, request payload, response ID or provider observation is copied.
Source transactions append after their existing locks. Acknowledgement changes
only an administrator's read watermark; it cannot settle fees or resume work.
"""

# Reviewed PostgreSQL definitions are kept exact in the successor catalog.
# ruff: noqa: E501

TABLES = (
    "administration_incidents",
    "administration_incident_events",
    "administration_incident_reads",
    "administration_attention_reads",
)

DDL = """
CREATE TABLE gmi.administration_incidents (
    incident_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    scope text NOT NULL CHECK(scope IN ('product','research','translation','strategy')),
    subject_id uuid NOT NULL CHECK(subject_id<>'00000000-0000-0000-0000-000000000000'),
    revision bigint NOT NULL DEFAULT 0 CHECK(revision>=0),
    first_recorded_at timestamptz NOT NULL CHECK(isfinite(first_recorded_at)),
    last_recorded_at timestamptz NOT NULL CHECK(isfinite(last_recorded_at)
        AND last_recorded_at>=first_recorded_at),
    UNIQUE(owner_user_id,scope,subject_id)
);
CREATE INDEX administration_incidents_recent
    ON gmi.administration_incidents(first_recorded_at DESC,incident_id DESC);
CREATE INDEX administration_incidents_owner
    ON gmi.administration_incidents(owner_user_id,first_recorded_at,incident_id);
CREATE TABLE gmi.administration_incident_events (
    incident_id uuid NOT NULL REFERENCES gmi.administration_incidents(incident_id),
    revision bigint NOT NULL CHECK(revision>0),
    source text NOT NULL CHECK(source IN ('product','isolation','recovery','verification','settlement')),
    source_key text NOT NULL CHECK(length(source_key) BETWEEN 1 AND 180),
    event text NOT NULL CHECK(event IN (
        'product_stopped','product_updated','execution_isolated','remote_status_known',
        'recovery_waiting','recovery_leased','recovery_provisioned','recovery_settled',
        'verification_finished','cost_settled','recovery_snapshot')),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at)),
    recorded_at timestamptz NOT NULL CHECK(isfinite(recorded_at)),
    facts jsonb NOT NULL CHECK(jsonb_typeof(facts)='object'
        AND octet_length(facts::text)<=2048),
    PRIMARY KEY(incident_id,revision),
    UNIQUE(source,source_key)
);
CREATE TABLE gmi.administration_incident_reads (
    actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    incident_id uuid NOT NULL REFERENCES gmi.administration_incidents(incident_id),
    revision bigint NOT NULL CHECK(revision>0),
    acknowledged_at timestamptz NOT NULL CHECK(isfinite(acknowledged_at)),
    PRIMARY KEY(actor_user_id,incident_id)
);
"""

APPEND = """
CREATE FUNCTION gmi.append_administration_incident(
    p_owner uuid,p_scope text,p_subject uuid,p_source text,p_key text,
    p_event text,p_occurred timestamptz,p_facts jsonb
) RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $incident$
DECLARE item gmi.administration_incidents%ROWTYPE;
    prior gmi.administration_incident_events%ROWTYPE;
    stamp timestamptz:=clock_timestamp();
BEGIN
    -- Internal trigger-only authority. Never callable by a web/runtime principal.
    INSERT INTO gmi.administration_incidents(
        owner_user_id,scope,subject_id,first_recorded_at,last_recorded_at)
    VALUES(p_owner,p_scope,p_subject,stamp,stamp)
    ON CONFLICT(owner_user_id,scope,subject_id) DO NOTHING;
    SELECT * INTO STRICT item FROM gmi.administration_incidents
        WHERE owner_user_id=p_owner AND scope=p_scope AND subject_id=p_subject
        FOR NO KEY UPDATE;
    SELECT * INTO prior FROM gmi.administration_incident_events
        WHERE source=p_source AND source_key=p_key;
    IF FOUND THEN
        IF prior.incident_id IS DISTINCT FROM item.incident_id
            OR prior.event IS DISTINCT FROM p_event
            OR prior.occurred_at IS DISTINCT FROM p_occurred
            OR prior.facts IS DISTINCT FROM p_facts
        THEN RAISE EXCEPTION 'Incident source conflict.'; END IF;
        RETURN item.incident_id;
    END IF;
    UPDATE gmi.administration_incidents SET revision=revision+1,
        last_recorded_at=greatest(last_recorded_at,stamp)
        WHERE incident_id=item.incident_id RETURNING * INTO item;
    INSERT INTO gmi.administration_incident_events VALUES(
        item.incident_id,item.revision,p_source,p_key,p_event,p_occurred,stamp,p_facts);
    RETURN item.incident_id;
END $incident$;
"""

PRODUCT = """
CREATE FUNCTION gmi.project_product_incident() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $incident$
DECLARE facts jsonb; exists_already boolean;
BEGIN
    SELECT EXISTS(SELECT 1 FROM gmi.administration_incidents
        WHERE owner_user_id=NEW.owner_user_id AND scope='product'
            AND subject_id=NEW.attempt_id) INTO exists_already;
    -- Successful normal work does not create an incident. Once created, later
    -- recovery events remain attached to the original request.
    IF NOT exists_already AND (
        NEW.state->>'closed_at' IS NULL OR NEW.state->>'result' IS NOT NULL)
    THEN RETURN NEW; END IF;
    SELECT jsonb_build_object(
        'product_kind',NEW.state->>'kind','action',NEW.action,
        'closed',NEW.state->>'closed_at' IS NOT NULL,
        'complete_saved',NEW.state->>'result' IS NOT NULL,
        'original_saved',NEW.state->>'original' IS NOT NULL,
        'held_units',coalesce(sum(CASE WHEN s->>'state' IN (
            'planned','claimed','dispatched','uncertain','unconfirmed')
            THEN (s->>'reserved_units')::bigint ELSE 0 END),0),
        'actual_units',coalesce(sum((s->>'actual_units')::bigint),0),
        'unknown_stages',count(*) FILTER(WHERE s->>'state' IN ('uncertain','unconfirmed')),
        'dispatched_stages',count(*) FILTER(WHERE s->>'dispatched_at' IS NOT NULL
            OR s->>'late_invocation_observed_at' IS NOT NULL))
    INTO facts FROM jsonb_array_elements(NEW.state->'stages') s;
    PERFORM gmi.append_administration_incident(NEW.owner_user_id,'product',
        NEW.attempt_id,'product',NEW.owner_user_id::text || '/' ||
            NEW.attempt_id::text || '/' || NEW.revision::text,
        CASE WHEN exists_already THEN 'product_updated' ELSE 'product_stopped' END,
        NEW.occurred_at,facts);
    RETURN NEW;
END $incident$;
"""

OPERATION = """
CREATE FUNCTION gmi.project_operation_incident() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $incident$
DECLARE row_value jsonb:=to_jsonb(NEW); bound uuid; owner_id uuid;
    source_name text; event_name text; happened timestamptz; facts jsonb;
    key_value text; changed boolean;
BEGIN
    IF TG_OP='UPDATE' THEN
        changed:=to_jsonb(OLD) IS DISTINCT FROM row_value;
        IF NOT changed THEN RETURN NEW; END IF;
    END IF;
    IF TG_TABLE_NAME='model_recovery_checks' THEN
        IF NEW.finished_at IS NULL THEN RETURN NEW; END IF;
        SELECT owner_user_id INTO STRICT owner_id FROM gmi.model_recovery_jobs
            WHERE kind=NEW.kind AND operation_id=NEW.operation_id AND stage=NEW.stage;
        source_name:='verification'; event_name:='verification_finished';
        happened:=NEW.finished_at;
        facts:=jsonb_build_object('stage',NEW.stage,'attempt',NEW.attempt,
            'issued_at',NEW.issued_at,
            -- Closed allowlist: never copy raw observation/evidence/error text.
            'outcome',CASE WHEN NEW.result->>'result' IN (
                'terminal_usage','terminal_usage_missing','pending','binding_mismatch',
                'not_found','transport_unavailable','invalid_response','local_deadline')
                THEN NEW.result->>'result' ELSE 'unverified' END);
        key_value:=NEW.lease_id::text;
    ELSIF TG_TABLE_NAME='model_risk_isolations' THEN
        owner_id:=NEW.owner_user_id; source_name:='isolation';
        event_name:=CASE WHEN NEW.resolved_at IS NULL
            THEN 'execution_isolated' ELSE 'remote_status_known' END;
        happened:=coalesce(NEW.resolved_at,NEW.isolated_at);
        -- resolved_at proves remote status only, NEVER known or zero fees.
        facts:=jsonb_build_object('held_at_isolation',NEW.held_units,
            'isolated_at',NEW.isolated_at,'remote_status_known_at',NEW.resolved_at);
        key_value:=NEW.kind || '/' || NEW.operation_id::text || '/' || event_name;
    ELSIF TG_TABLE_NAME='model_recovery_jobs' THEN
        owner_id:=NEW.owner_user_id; source_name:='recovery';
        event_name:='recovery_' || NEW.state;
        happened:=clock_timestamp();
        facts:=jsonb_build_object('stage',NEW.stage,'state',NEW.state,
            'attempts',NEW.attempts,'held_units',NEW.held_units,
            'next_at',NEW.next_at,'deadline',NEW.deadline,
            'provisioned_units',NEW.provisioned_units,'settled_at',NEW.settled_at);
        key_value:=NEW.kind || '/' || NEW.operation_id::text || '/' || NEW.stage || '/' ||
            encode(sha256(convert_to(facts::text,'UTF8')),'hex');
        -- Unchanged safe state is not another alert (e.g. lease housekeeping).
        IF EXISTS(SELECT 1 FROM gmi.administration_incident_events
            WHERE source=source_name AND source_key=key_value) THEN RETURN NEW; END IF;
    ELSIF TG_TABLE_NAME='model_cost_recoveries' THEN
        owner_id:=NEW.owner_user_id; source_name:='settlement';
        event_name:='cost_settled'; happened:=NEW.recovered_at;
        facts:=jsonb_build_object('stage',NEW.stage,
            'actual_units',NEW.settled_usd_nano,'released_units',NEW.released_units);
        key_value:=NEW.kind || '/' || NEW.operation_id::text || '/' || NEW.stage;
    ELSE RAISE EXCEPTION 'Incident source unavailable.';
    END IF;
    SELECT attempt_id INTO bound FROM gmi.daily_product_operations
        WHERE owner_user_id=owner_id AND kind=NEW.kind AND operation_id=NEW.operation_id;
    facts:=facts || jsonb_build_object('operation_kind',NEW.kind,'operation_id',NEW.operation_id);
    PERFORM gmi.append_administration_incident(owner_id,
        CASE WHEN bound IS NULL THEN NEW.kind ELSE 'product' END,
        coalesce(bound,NEW.operation_id),source_name,key_value,event_name,happened,facts);
    RETURN NEW;
END $incident$;
"""

ACKNOWLEDGE = """
CREATE FUNCTION gmi.acknowledge_administration_incident(
    p_actor uuid,p_incident uuid,p_revision bigint,p_request uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $incident$
DECLARE item gmi.administration_incidents%ROWTYPE; first_request boolean;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    SELECT * INTO item FROM gmi.administration_incidents WHERE incident_id=p_incident;
    IF item.incident_id IS NULL OR p_revision IS NULL
        OR p_revision NOT BETWEEN 1 AND item.revision
    THEN RAISE EXCEPTION 'Incident acknowledgement conflict.'; END IF;
    first_request:=gmi.administration_record(p_request,p_actor,'incident_acknowledged',
        jsonb_build_object('incident_id',p_incident,'revision',p_revision));
    IF first_request THEN
        INSERT INTO gmi.administration_incident_reads VALUES(
            p_actor,p_incident,p_revision,clock_timestamp())
        ON CONFLICT(actor_user_id,incident_id) DO UPDATE
            SET revision=greatest(gmi.administration_incident_reads.revision,EXCLUDED.revision),
                acknowledged_at=CASE WHEN EXCLUDED.revision>gmi.administration_incident_reads.revision
                    THEN EXCLUDED.acknowledged_at ELSE gmi.administration_incident_reads.acknowledged_at END;
    END IF;
    -- Return the exact requested watermark, not a claim that newer events were read.
    RETURN jsonb_build_object('incident_id',p_incident,'acknowledged_revision',p_revision);
END $incident$;
"""

FUNCTIONS = (
    (
        "append_administration_incident(uuid,text,uuid,text,text,text,timestamp with time zone,jsonb)",
        APPEND,
        False,
    ),
    ("project_product_incident()", PRODUCT, False),
    ("project_operation_incident()", OPERATION, False),
    ("acknowledge_administration_incident(uuid,uuid,bigint,uuid)", ACKNOWLEDGE, True),
)

TRIGGERS = """
CREATE TRIGGER administration_product_incident AFTER INSERT ON gmi.daily_product_events
    FOR EACH ROW EXECUTE FUNCTION gmi.project_product_incident();
CREATE TRIGGER administration_isolation_incident AFTER INSERT OR UPDATE ON gmi.model_risk_isolations
    FOR EACH ROW EXECUTE FUNCTION gmi.project_operation_incident();
CREATE TRIGGER administration_recovery_incident AFTER INSERT OR UPDATE ON gmi.model_recovery_jobs
    FOR EACH ROW EXECUTE FUNCTION gmi.project_operation_incident();
CREATE TRIGGER administration_verification_incident AFTER INSERT OR UPDATE ON gmi.model_recovery_checks
    FOR EACH ROW EXECUTE FUNCTION gmi.project_operation_incident();
CREATE TRIGGER administration_settlement_incident AFTER INSERT ON gmi.model_cost_recoveries
    FOR EACH ROW EXECUTE FUNCTION gmi.project_operation_incident();
"""

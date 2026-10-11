"""Finite incident escalation from current records; reads never write or dispatch.

A 24-hour pending-cost boundary matches the existing bounded recovery window.
Three distinct incident subjects within one hour indicate repeated failures.
These are presentation priorities, never account admission or fee decisions.
"""

# Reviewed SQL is frozen by the enclosing successor catalog.
# ruff: noqa: E501
TABLE = "administration_attention_reads"
DDL = """
CREATE TABLE gmi.administration_attention_reads (
    actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    incident_id uuid NOT NULL REFERENCES gmi.administration_incidents(incident_id),
    seen_mask integer NOT NULL CHECK(seen_mask BETWEEN 0 AND 3),
    acknowledged_at timestamptz NOT NULL CHECK(isfinite(acknowledged_at)),
    PRIMARY KEY(actor_user_id,incident_id)
);
"""

STATE = """
CREATE FUNCTION gmi.administration_attention_state(p_incident uuid,p_now timestamptz)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $attention$
SELECT value FROM gmi.administration_attention_states(ARRAY[p_incident],p_now);
$attention$;
"""

READ = """
CREATE FUNCTION gmi.read_administration_incident_attention(p_actor uuid,p_incident uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $attention$
DECLARE result jsonb; observed timestamptz;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    -- Capture after authorization, so waiting for its locks cannot stale the
    -- observation clock relative to the source snapshot below.
    observed:=clock_timestamp();
    WITH state AS MATERIALIZED (
        SELECT gmi.administration_attention_state(p_incident,observed) value
    )
    SELECT s.value || jsonb_build_object('observed_at',observed,
        'acknowledged_revision',coalesce(r.revision,0),
        'acknowledged_mask',coalesce(a.seen_mask,0),
        'unread',(s.value->>'revision')::bigint>coalesce(r.revision,0)
            OR ((s.value->>'attention_mask')::integer & ~coalesce(a.seen_mask,0))<>0)
    INTO result FROM state s
    LEFT JOIN gmi.administration_incident_reads r
        ON r.incident_id=p_incident AND r.actor_user_id=p_actor
    LEFT JOIN gmi.administration_attention_reads a
        ON a.incident_id=p_incident AND a.actor_user_id=p_actor;
    IF result IS NULL THEN RAISE EXCEPTION 'Incident unavailable.'; END IF;
    RETURN result;
END $attention$;
"""

ACKNOWLEDGE = """
CREATE FUNCTION gmi.acknowledge_administration_attention(
    p_actor uuid,p_incident uuid,p_revision bigint,p_mask integer,p_request uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $attention$
DECLARE current_state jsonb; first_request boolean; receipt jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    IF p_incident IS NULL OR p_revision IS NULL OR p_revision<1
        OR p_mask IS NULL OR p_mask NOT BETWEEN 0 AND 3
    THEN RAISE EXCEPTION 'Incident acknowledgement conflict.'; END IF;
    receipt:=jsonb_build_object('incident_id',p_incident,
        'acknowledged_revision',p_revision,'acknowledged_mask',p_mask);
    first_request:=gmi.administration_record(p_request,p_actor,
        'incident_attention_acknowledged',receipt);
    IF NOT first_request THEN RETURN receipt; END IF;
    current_state:=gmi.administration_attention_state(p_incident,clock_timestamp());
    IF current_state IS NULL OR p_revision>(current_state->>'revision')::bigint
        OR (p_mask & (current_state->>'attention_mask')::integer)<>p_mask
    THEN RAISE EXCEPTION 'Incident acknowledgement conflict.'; END IF;
    -- Same read-watermark order as the existing acknowledgement; no target
    -- execution/fee rows are locked and no recovery decision is recorded.
    INSERT INTO gmi.administration_incident_reads VALUES(
        p_actor,p_incident,p_revision,clock_timestamp())
    ON CONFLICT(actor_user_id,incident_id) DO UPDATE
        SET revision=greatest(gmi.administration_incident_reads.revision,EXCLUDED.revision),
            acknowledged_at=CASE WHEN EXCLUDED.revision>gmi.administration_incident_reads.revision
                THEN EXCLUDED.acknowledged_at ELSE gmi.administration_incident_reads.acknowledged_at END;
    INSERT INTO gmi.administration_attention_reads VALUES(
        p_actor,p_incident,p_mask,clock_timestamp())
    ON CONFLICT(actor_user_id,incident_id) DO UPDATE
        SET seen_mask=gmi.administration_attention_reads.seen_mask | EXCLUDED.seen_mask,
            acknowledged_at=CASE WHEN (EXCLUDED.seen_mask & ~gmi.administration_attention_reads.seen_mask)<>0
                THEN EXCLUDED.acknowledged_at ELSE gmi.administration_attention_reads.acknowledged_at END;
    RETURN receipt;
END $attention$;
"""

FUNCTIONS = (
    ("administration_attention_state(uuid,timestamp with time zone)", STATE, False),
    ("read_administration_incident_attention(uuid,uuid)", READ, True),
    (
        "acknowledge_administration_attention(uuid,uuid,bigint,integer,uuid)",
        ACKNOWLEDGE,
        True,
    ),
)

"""Guarded, bounded incident journal reads; no fee or execution locks or writes."""

# Exact PostgreSQL function definitions belong to the successor catalog.
# ruff: noqa: E501

LIST = """
CREATE FUNCTION gmi.read_administration_incidents(
    p_actor uuid,p_before_time timestamptz,p_before_id uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $incident$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    IF (p_before_time IS NULL)<>(p_before_id IS NULL)
        OR (p_before_time IS NOT NULL AND NOT isfinite(p_before_time))
        OR p_before_id='00000000-0000-0000-0000-000000000000'
    THEN RAISE EXCEPTION 'Incident cursor conflict.'; END IF;
    -- Immutable creation order prevents an updated incident moving across pages.
    -- One SQL snapshot owns the summary, latest event and caller's read marker.
    WITH selected AS MATERIALIZED (
        SELECT i.*,coalesce(r.revision,0) AS acknowledged_revision,e.event AS latest_event
        FROM gmi.administration_incidents i
        LEFT JOIN gmi.administration_incident_reads r
            ON r.incident_id=i.incident_id AND r.actor_user_id=p_actor
        JOIN gmi.administration_incident_events e
            ON e.incident_id=i.incident_id AND e.revision=i.revision
        WHERE p_before_time IS NULL
            OR (i.first_recorded_at,i.incident_id)<(p_before_time,p_before_id)
        ORDER BY i.first_recorded_at DESC,i.incident_id DESC LIMIT 11
    ), page AS MATERIALIZED (
        SELECT * FROM selected ORDER BY first_recorded_at DESC,incident_id DESC LIMIT 10
    )
    SELECT jsonb_build_object(
        'observed_at',clock_timestamp(),
        'items',coalesce((SELECT jsonb_agg(to_jsonb(p)
            ORDER BY first_recorded_at DESC,incident_id DESC) FROM page p),'[]'::jsonb),
        'next_cursor',CASE WHEN (SELECT count(*) FROM selected)>10 THEN (
            SELECT jsonb_build_object('first_recorded_at',first_recorded_at,
                'incident_id',incident_id) FROM page
            ORDER BY first_recorded_at,incident_id LIMIT 1) ELSE NULL END)
    INTO result;
    RETURN result;
END $incident$;
"""

TIMELINE = """
CREATE FUNCTION gmi.read_administration_incident(
    p_actor uuid,p_incident uuid,p_after bigint,p_through bigint
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $incident$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    IF p_incident IS NULL OR p_incident='00000000-0000-0000-0000-000000000000'
        OR p_after IS NULL OR p_after<0 OR (p_after>0 AND p_through IS NULL)
        OR (p_through IS NOT NULL AND p_after>=p_through)
    THEN RAISE EXCEPTION 'Incident cursor conflict.'; END IF;
    -- The fixed through revision makes a multi-page timeline complete even if
    -- recovery appends more events between requests. New events remain unread.
    WITH item AS MATERIALIZED (
        SELECT i.*,coalesce(r.revision,0) AS acknowledged_revision,e.event AS latest_event
        FROM gmi.administration_incidents i
        LEFT JOIN gmi.administration_incident_reads r
            ON r.incident_id=i.incident_id AND r.actor_user_id=p_actor
        JOIN gmi.administration_incident_events e
            ON e.incident_id=i.incident_id AND e.revision=i.revision
        WHERE i.incident_id=p_incident
            AND coalesce(p_through,i.revision)<=i.revision
    ), page AS MATERIALIZED (
        SELECT e.revision,e.event,e.occurred_at,e.recorded_at,e.facts
        FROM gmi.administration_incident_events e,item i
        WHERE e.incident_id=i.incident_id AND e.revision>p_after
            AND e.revision<=coalesce(p_through,i.revision)
        ORDER BY e.revision LIMIT 10
    )
    SELECT jsonb_build_object(
        'observed_at',clock_timestamp(),'incident',to_jsonb(i),
        'after_revision',p_after,'through_revision',coalesce(p_through,i.revision),
        'events',coalesce((SELECT jsonb_agg(to_jsonb(p) ORDER BY revision) FROM page p),'[]'::jsonb),
        'next_after_revision',CASE WHEN (SELECT max(revision) FROM page)<coalesce(p_through,i.revision)
            THEN (SELECT max(revision) FROM page) ELSE NULL END)
    INTO result FROM item i;
    IF result IS NULL THEN RAISE EXCEPTION 'Incident unavailable.'; END IF;
    RETURN result;
END $incident$;
"""

FUNCTIONS = (
    ("read_administration_incidents(uuid,timestamp with time zone,uuid)", LIST, True),
    ("read_administration_incident(uuid,uuid,bigint,bigint)", TIMELINE, True),
)

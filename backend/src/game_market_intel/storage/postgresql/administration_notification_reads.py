"""Successor notification reads over immutable journal and authoritative costs."""

# Reviewed SQL is frozen by the successor catalog.
# ruff: noqa: E501

STATES = """
CREATE FUNCTION gmi.administration_notification_states(
    p_actor uuid,p_incidents uuid[],p_now timestamptz
) RETURNS TABLE(incident_id uuid,value jsonb)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $notice$
SELECT s.incident_id,s.value || jsonb_build_object(
    'notification_revision',coalesce(n.revision,0),'notification_kind',n.kind,
    'acknowledged_revision',coalesce(r.revision,0),
    'acknowledged_mask',coalesce(a.seen_mask,0),
    'unread',coalesce(n.revision,0)>coalesce(r.revision,0)
        OR ((s.value->>'attention_mask')::integer & ~coalesce(a.seen_mask,0))<>0,
    'work_state',CASE
        WHEN s.value->>'cost_state'='records_missing' THEN 'review'
        WHEN s.value->>'cost_state'='no_pending_cost' THEN 'none'
        WHEN ((s.value->>'attention_mask')::integer & 1)<>0 THEN 'review'
        ELSE 'monitoring' END)
FROM gmi.administration_attention_states(p_incidents,p_now) s
LEFT JOIN LATERAL (
    SELECT revision,kind FROM gmi.administration_notifications
    WHERE incident_id=s.incident_id ORDER BY revision DESC,
        CASE kind WHEN 'risk' THEN 3 WHEN 'fault' THEN 2 ELSE 1 END DESC LIMIT 1
) n ON true
LEFT JOIN gmi.administration_incident_reads r
    ON r.incident_id=s.incident_id AND r.actor_user_id=p_actor
LEFT JOIN gmi.administration_attention_reads a
    ON a.incident_id=s.incident_id AND a.actor_user_id=p_actor;
$notice$;
"""

SUMMARY = """
CREATE FUNCTION gmi.read_administration_notification_summary(p_actor uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $notice$
DECLARE observed timestamptz; result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    -- Acquire the statement snapshot before its observation clock, so concurrent
    -- commits cannot produce a journal timestamp newer than the returned clock.
    WITH observation AS MATERIALIZED (SELECT clock_timestamp() stamp)
    SELECT jsonb_build_object('observed_at',o.stamp,'has_unread',
        EXISTS(SELECT 1 FROM gmi.administration_notification_states(p_actor,NULL,o.stamp)
            WHERE value->'unread'='true'::jsonb))
    INTO result FROM observation o;
    RETURN result;
END $notice$;
"""

PAGE = """
CREATE FUNCTION gmi.read_administration_notifications(
    p_actor uuid,p_before_time timestamptz,p_before_id uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $notice$
DECLARE observed timestamptz; result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    IF (p_before_time IS NULL)<>(p_before_id IS NULL)
        OR (p_before_time IS NOT NULL AND NOT isfinite(p_before_time))
        OR p_before_id='00000000-0000-0000-0000-000000000000'
    THEN RAISE EXCEPTION 'Incident cursor conflict.'; END IF;
    -- One statement snapshot owns list, per-item state and global badge.
    WITH observation AS MATERIALIZED (SELECT clock_timestamp() stamp),
    selected AS MATERIALIZED (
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
    ), states AS MATERIALIZED (
        SELECT s.* FROM observation o,
            LATERAL gmi.administration_notification_states(p_actor,NULL,o.stamp) s
    )
    SELECT jsonb_build_object(
        'page',jsonb_build_object('observed_at',o.stamp,
            'items',coalesce((SELECT jsonb_agg(to_jsonb(p)
                ORDER BY first_recorded_at DESC,incident_id DESC) FROM page p),'[]'::jsonb),
            'next_cursor',CASE WHEN (SELECT count(*) FROM selected)>10 THEN (
                SELECT jsonb_build_object('first_recorded_at',first_recorded_at,
                    'incident_id',incident_id) FROM page
                ORDER BY first_recorded_at,incident_id LIMIT 1) ELSE NULL END),
        'states',coalesce((SELECT jsonb_agg(s.value
            ORDER BY p.first_recorded_at DESC,p.incident_id DESC)
            FROM page p JOIN states s USING(incident_id)),'[]'::jsonb),
        'summary',jsonb_build_object('observed_at',o.stamp,'has_unread',
            EXISTS(SELECT 1 FROM states WHERE value->'unread'='true'::jsonb)))
    INTO result FROM observation o;
    RETURN result;
END $notice$;
"""

READ = """
CREATE FUNCTION gmi.read_administration_notification_state(p_actor uuid,p_incident uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $notice$
DECLARE observed timestamptz; result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    IF p_incident IS NULL THEN RAISE EXCEPTION 'Incident unavailable.'; END IF;
    WITH observation AS MATERIALIZED (SELECT clock_timestamp() stamp)
    SELECT jsonb_build_object('observed_at',o.stamp,'state',s.value)
    INTO result FROM observation o,
        LATERAL gmi.administration_notification_states(p_actor,ARRAY[p_incident],o.stamp) s;
    IF result IS NULL THEN RAISE EXCEPTION 'Incident unavailable.'; END IF;
    RETURN result;
END $notice$;
"""

FUNCTIONS = (
    (
        "administration_notification_states(uuid,uuid[],timestamp with time zone)",
        STATES,
        False,
    ),
    ("read_administration_notification_summary(uuid)", SUMMARY, True),
    (
        "read_administration_notifications(uuid,timestamp with time zone,uuid)",
        PAGE,
        True,
    ),
    ("read_administration_notification_state(uuid,uuid)", READ, True),
)

"""Set-based incident attention for single-item and whole-menu reads.

One source snapshot groups each incident and owner once; a badge never scans only
the newest page or performs a separate ledger query for every historical item.
Database statement deadlines remain enforced by the administration transport.
"""

# Exact reviewed SQL belongs to the enclosing successor catalog.
# ruff: noqa: E501

STATES = """
CREATE FUNCTION gmi.administration_attention_states(p_incidents uuid[],p_now timestamptz)
RETURNS TABLE(incident_id uuid,value jsonb) LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $attention$
WITH item AS MATERIALIZED (
    SELECT * FROM gmi.administration_incidents
    WHERE p_incidents IS NULL OR incident_id=ANY(p_incidents)
), owners AS (
    SELECT DISTINCT owner_user_id FROM item
), origins AS MATERIALIZED (
    -- Historical source time owns escalation; backfill observation time does not.
    SELECT i.incident_id,i.owner_user_id,min(e.occurred_at) AS started_at
    FROM gmi.administration_incidents i JOIN owners USING(owner_user_id)
    JOIN gmi.administration_incident_events e USING(incident_id)
    WHERE e.event<>'recovery_snapshot'
    GROUP BY i.incident_id,i.owner_user_id
), bursts AS (
    SELECT owner_user_id,count(*) recent_incidents FROM origins
    WHERE started_at BETWEEN p_now-interval '1 hour' AND p_now GROUP BY owner_user_id
), links AS MATERIALIZED (
    SELECT i.incident_id,o.kind,o.operation_id,i.owner_user_id FROM item i
    JOIN gmi.daily_product_operations o ON i.scope='product'
        AND o.owner_user_id=i.owner_user_id AND o.attempt_id=i.subject_id
    UNION ALL
    SELECT incident_id,scope,subject_id,owner_user_id FROM item WHERE scope<>'product'
), ledgers AS MATERIALIZED (
    SELECT l.incident_id,l.kind,l.operation_id,
        ((t.extraction_state IN ('reserved','dispatched','uncertain') AND t.extraction_spent IS NULL)
        OR (t.synthesis_state IN ('reserved','dispatched','uncertain') AND t.synthesis_spent IS NULL)) pending
    FROM links l JOIN gmi.research_cost_operations t
      ON l.kind='research' AND t.owner_user_id=l.owner_user_id AND t.operation_id=l.operation_id
    UNION ALL
    SELECT l.incident_id,l.kind,l.operation_id,
        t.progress IN ('reserved','dispatched','uncertain') AND t.settled_usd_nano IS NULL
    FROM links l JOIN gmi.report_translation_attempts t
      ON l.kind='translation' AND t.owner_user_id=l.owner_user_id AND t.attempt_id=l.operation_id
    UNION ALL
    SELECT l.incident_id,l.kind,l.operation_id,
        ((t.synthesis_state IN ('reserved','dispatched','uncertain') AND t.synthesis_spent IS NULL)
        OR (t.review_state IN ('reserved','dispatched','uncertain') AND t.review_spent IS NULL))
    FROM links l JOIN gmi.strategy_attempts t
      ON l.kind='strategy' AND t.owner_user_id=l.owner_user_id AND t.run_id=l.operation_id
), costs AS (
    SELECT l.incident_id,count(*) FILTER(WHERE f.operation_id IS NULL) AS missing,
        count(*) FILTER(WHERE f.pending) AS pending,
        min(r.isolated_at) FILTER(WHERE f.operation_id IS NULL OR f.pending) AS isolated_at
    FROM links l LEFT JOIN ledgers f USING(incident_id,kind,operation_id)
    LEFT JOIN gmi.model_risk_isolations r
        ON r.owner_user_id=l.owner_user_id AND r.kind=l.kind AND r.operation_id=l.operation_id
    GROUP BY l.incident_id
), facts AS (
    SELECT i.*,CASE WHEN c.missing>0 THEN 'records_missing'
            WHEN c.pending>0 THEN 'pending_cost' ELSE 'no_pending_cost' END cost_state,
        CASE WHEN c.missing>0 OR c.pending>0
            THEN coalesce(c.isolated_at,o.started_at,i.first_recorded_at) END pending_since,
        CASE WHEN o.started_at BETWEEN p_now-interval '1 hour' AND p_now
            THEN coalesce(b.recent_incidents,0) ELSE 0 END recent_incidents
    FROM item i LEFT JOIN costs c USING(incident_id)
    LEFT JOIN origins o USING(incident_id)
    LEFT JOIN bursts b ON b.owner_user_id=i.owner_user_id
)
SELECT incident_id,jsonb_build_object(
    'incident_id',incident_id,'owner_user_id',owner_user_id,'revision',revision,
    'cost_state',cost_state,'pending_since',pending_since,
    'recent_incidents',recent_incidents,
    'attention_mask',(CASE WHEN pending_since<=p_now-interval '24 hours' THEN 1 ELSE 0 END)
        +(CASE WHEN recent_incidents>=3 THEN 2 ELSE 0 END))
FROM facts;
$attention$;
"""

SUMMARY = """
CREATE FUNCTION gmi.read_administration_attention_summary(p_actor uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $attention$
DECLARE result jsonb; observed timestamptz;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    observed:=clock_timestamp();
    -- Same snapshot for new journal revisions and time-derived priority.
    -- The result is only a presence indicator, never an approximate count.
    SELECT jsonb_build_object('observed_at',observed,'has_unread',
        EXISTS(SELECT 1 FROM gmi.administration_incidents i
            LEFT JOIN gmi.administration_incident_reads r
                ON r.incident_id=i.incident_id AND r.actor_user_id=p_actor
            WHERE i.revision>coalesce(r.revision,0))
        OR EXISTS(SELECT 1 FROM gmi.administration_attention_states(NULL,observed) s
            LEFT JOIN gmi.administration_attention_reads a
                ON a.incident_id=s.incident_id AND a.actor_user_id=p_actor
            WHERE ((s.value->>'attention_mask')::integer & ~coalesce(a.seen_mask,0))<>0))
    INTO result;
    RETURN result;
END $attention$;
"""

FUNCTIONS = (
    ("administration_attention_states(uuid[],timestamp with time zone)", STATES, False),
    ("read_administration_attention_summary(uuid)", SUMMARY, True),
)

"""Incident-bound admission projection; never lock or mutate target execution."""

# Exact definitions are admitted by the final successor catalog.
# ruff: noqa: E501
READ_COLUMNS = {
    "research_cost_control": (
        "singleton,enabled,limit_units,spent_units,held_units,active_count,max_active"
    ),
    "research_cost_owners": (
        "owner_user_id,eligible,limit_units,spent_units,held_units,active_count,max_active"
    ),
    "model_risk_control": "singleton,enabled,max_active,max_unresolved,max_held_units",
}
SIGNATURE = "read_administration_incident_admission(uuid,uuid)"
READ = """
CREATE FUNCTION gmi.read_administration_incident_admission(p_actor uuid,p_incident uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admission_state$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    IF p_incident IS NULL OR p_incident='00000000-0000-0000-0000-000000000000'
    THEN RAISE EXCEPTION 'Incident unavailable.'; END IF;
    -- All facts share one statement snapshot. Admission commands and allowance
    -- preview lock global/target rows and must not be used for this passive view.
    WITH item AS MATERIALIZED (
        SELECT i.incident_id,i.owner_user_id,
            u.status='active' AND u.deleted_at IS NULL AS account_active,
            gmi.designated_test_account(i.owner_user_id) AS exempt
        FROM gmi.administration_incidents i JOIN gmi.users u ON u.user_id=i.owner_user_id
        WHERE i.incident_id=p_incident
    ), stamp AS MATERIALIZED (
        SELECT statement_timestamp() AS now,
            date_trunc('day',statement_timestamp() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS start
    ), policy AS MATERIALIZED (
        SELECT p.version,p.limits FROM gmi.daily_product_control c
        JOIN gmi.daily_product_policies p ON p.version=c.active_version WHERE c.singleton=1
    ), recent AS MATERIALIZED (
        SELECT r.owner_user_id,r.isolated_at FROM gmi.model_risk_isolations r,stamp s
        WHERE r.resolved_at IS NULL AND r.isolated_at>s.now-interval '60 seconds'
    ), cooldown AS (
        SELECT i.owner_user_id,
            (SELECT max(r.isolated_at)+interval '60 seconds' FROM recent r
                WHERE r.owner_user_id=i.owner_user_id) AS short_until,
            CASE WHEN i.exempt THEN NULL
                WHEN p.version='public-five-stage-2026-10-10-v1' THEN
                    (gmi.public_product_cooldown(i.owner_user_id)->>'recovers_at')::timestamptz
                ELSE (SELECT max(t.isolated_at)+interval '3 hours'
                    FROM gmi.model_risk_isolations t
                    WHERE t.owner_user_id=i.owner_user_id AND t.resolved_at IS NULL
                      AND t.isolated_at>s.now-interval '3 hours'
                      AND (SELECT count(*) FROM gmi.model_risk_isolations r
                          WHERE r.owner_user_id=i.owner_user_id AND r.resolved_at IS NULL
                            AND r.isolated_at<=t.isolated_at
                            AND r.isolated_at>t.isolated_at-interval '1 hour')>=3)
                END AS personal_until
        FROM item i CROSS JOIN stamp s LEFT JOIN policy p ON true
    ), queue AS (
        SELECT count(*) FILTER(WHERE state='waiting') AS waiting,
            count(*) FILTER(WHERE state='ready') AS ready,
            count(*) FILTER(WHERE state='running') AS running,
            count(*) FILTER(WHERE state='recovering') AS recovering
        FROM gmi.model_queue WHERE state IN ('waiting','ready','running','recovering')
    )
    SELECT jsonb_build_object(
        'incident_id',i.incident_id,'owner_user_id',i.owner_user_id,
        'observed_at',s.now,'basis','current_admission_records','dispatch_authorized',false,
        'account_active',i.account_active,'long_term_exempt',i.exempt,
        'owner_budget',CASE WHEN o.owner_user_id IS NULL THEN NULL ELSE jsonb_build_object(
            'eligible',o.eligible,'limit_units',o.limit_units,'spent_units',o.spent_units,
            'held_units',o.held_units,'active',o.active_count,'max_active',o.max_active) END,
        'platform_budget',CASE WHEN c.singleton IS NULL THEN NULL ELSE jsonb_build_object(
            'enabled',c.enabled,'limit_units',c.limit_units,'spent_units',c.spent_units,
            'held_units',c.held_units,'active',c.active_count,'max_active',c.max_active) END,
        'risk',CASE WHEN r.singleton IS NULL THEN NULL ELSE jsonb_build_object(
            'enabled',r.enabled,'max_active',r.max_active,'max_unresolved',r.max_unresolved,
            'max_held_units',r.max_held_units,'recent_unresolved',(SELECT count(*) FROM recent)) END,
        'queue',jsonb_build_object('waiting',q.waiting,'ready',q.ready,
            'running',q.running,'recovering',q.recovering),
        'daily',jsonb_build_object(
            'window',jsonb_build_object('day',(s.start AT TIME ZONE 'UTC')::date,
                'starts_at',s.start,'resets_at',s.start+interval '24 hours'),
            'policy',p.limits,'usage',d.usage,
            'allowance',CASE WHEN a.revision IS NULL THEN NULL ELSE jsonb_build_object(
                'revision',a.revision,'values',a.limits) END),
        'cooldown',jsonb_build_object(
            'short_isolation_until',b.short_until,'personal_until',b.personal_until,
            'personal_basis',CASE WHEN p.version='public-five-stage-2026-10-10-v1'
                THEN 'public_product_failures' ELSE 'legacy_operation_isolations' END))
    INTO result FROM item i CROSS JOIN stamp s CROSS JOIN queue q
    JOIN cooldown b ON b.owner_user_id=i.owner_user_id
    LEFT JOIN policy p ON true
    LEFT JOIN gmi.research_cost_owners o ON o.owner_user_id=i.owner_user_id
    LEFT JOIN gmi.research_cost_control c ON c.singleton=1
    LEFT JOIN gmi.model_risk_control r ON r.singleton=1
    LEFT JOIN gmi.daily_product_days d ON d.owner_user_id=i.owner_user_id
        AND d.day=(s.start AT TIME ZONE 'UTC')::date
    LEFT JOIN gmi.administration_allowances a ON a.owner_user_id=i.owner_user_id
        AND a.day=(s.start AT TIME ZONE 'UTC')::date AND a.policy_version=p.version;
    IF result IS NULL THEN RAISE EXCEPTION 'Incident unavailable.'; END IF;
    RETURN result;
END $admission_state$;
"""
FUNCTIONS = ((SIGNATURE, READ, True),)

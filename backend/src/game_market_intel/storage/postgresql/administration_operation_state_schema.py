"""Read incident-bound current records without locking or mutating the target."""

# Exact definitions are admitted by the final successor catalog.
# ruff: noqa: E501
READ_COLUMNS = {
    "research_cost_operations": (
        "owner_user_id,operation_id,slot_released,extraction_state,synthesis_state,"
        "extraction_reserved,synthesis_reserved,extraction_spent,synthesis_spent"
    ),
    "report_translation_attempts": (
        "owner_user_id,attempt_id,slot_released,progress,reserved_units,settled_usd_nano"
    ),
    "strategy_attempts": (
        "owner_user_id,run_id,slot_released,synthesis_state,review_state,"
        "synthesis_reserved,review_reserved,synthesis_spent,review_spent"
    ),
    "model_queue": "owner_user_id,kind,operation_id,state,created_at,deadline,finished_at",
    "model_executions": (
        "owner_user_id,kind,operation_id,stage,remote_status,created_at,updated_at"
    ),
    "model_risk_isolations": (
        "owner_user_id,kind,operation_id,held_units,isolated_at,resolved_at"
    ),
}

SIGNATURE = "read_administration_incident_state(uuid,uuid)"
READ = """
CREATE FUNCTION gmi.read_administration_incident_state(p_actor uuid,p_incident uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $incident_state$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    IF p_incident IS NULL OR p_incident='00000000-0000-0000-0000-000000000000'
    THEN RAISE EXCEPTION 'Incident unavailable.'; END IF;
    -- One statement snapshot; do not call model_execution_item, risk admission
    -- or any recovery command. Those functions acquire execution locks or write.
    WITH item AS MATERIALIZED (
        SELECT incident_id,owner_user_id,scope,subject_id
        FROM gmi.administration_incidents WHERE incident_id=p_incident
    ), links AS MATERIALIZED (
        SELECT o.kind,o.operation_id,i.owner_user_id FROM item i
        JOIN gmi.daily_product_operations o
          ON i.scope='product' AND o.owner_user_id=i.owner_user_id AND o.attempt_id=i.subject_id
        UNION ALL
        SELECT scope,subject_id,owner_user_id FROM item WHERE scope<>'product'
    ), records AS MATERIALIZED (
        SELECT l.kind,l.operation_id,t.slot_released,
            t.extraction_state AS first_state,t.extraction_reserved AS first_reserved,
            t.extraction_spent AS first_spent,t.synthesis_state AS second_state,
            t.synthesis_reserved AS second_reserved,t.synthesis_spent AS second_spent
        FROM links l JOIN gmi.research_cost_operations t
          ON l.kind='research' AND t.operation_id=l.operation_id AND t.owner_user_id=l.owner_user_id
        UNION ALL
        SELECT l.kind,l.operation_id,t.slot_released,t.progress,t.reserved_units,
            t.settled_usd_nano,NULL,NULL,NULL
        FROM links l JOIN gmi.report_translation_attempts t
          ON l.kind='translation' AND t.attempt_id=l.operation_id AND t.owner_user_id=l.owner_user_id
        UNION ALL
        SELECT l.kind,l.operation_id,t.slot_released,t.synthesis_state,t.synthesis_reserved,
            t.synthesis_spent,t.review_state,t.review_reserved,t.review_spent
        FROM links l JOIN gmi.strategy_attempts t
          ON l.kind='strategy' AND t.run_id=l.operation_id AND t.owner_user_id=l.owner_user_id
    ), ledgers AS (
        SELECT r.kind,r.operation_id,jsonb_build_object(
            'slot_released',r.slot_released,'stages',jsonb_agg(jsonb_build_object(
                'stage',s.stage,'state',s.state,'reserved_units',s.reserved,
                'actual_units',s.spent,'held_units',CASE
                    WHEN s.state IN ('reserved','dispatched','uncertain') AND s.spent IS NULL
                    THEN s.reserved ELSE 0 END) ORDER BY s.stage)) AS value
        FROM records r CROSS JOIN LATERAL (
            VALUES(CASE WHEN r.kind='translation' THEN 'translation' ELSE 'extraction' END,
                r.first_state,r.first_reserved,r.first_spent),
                ('synthesis',r.second_state,r.second_reserved,r.second_spent)
        ) s(stage,state,reserved,spent)
        WHERE s.state IS NOT NULL GROUP BY r.kind,r.operation_id,r.slot_released
    ), operations AS (
        SELECT l.kind,l.operation_id,jsonb_build_object(
            'operation_kind',l.kind,'operation_id',l.operation_id,'ledger',f.value,
            'queue',CASE WHEN q.operation_id IS NULL THEN NULL ELSE jsonb_build_object(
                'state',q.state,'created_at',q.created_at,'deadline',q.deadline,
                'finished_at',q.finished_at) END,
            'remote',coalesce((SELECT jsonb_agg(jsonb_build_object(
                'stage',e.stage,'status',e.remote_status,'created_at',e.created_at,
                'updated_at',e.updated_at) ORDER BY e.stage) FROM gmi.model_executions e
                WHERE e.owner_user_id=l.owner_user_id AND e.kind=l.kind
                    AND e.operation_id=l.operation_id),'[]'::jsonb),
            'isolation',CASE WHEN r.operation_id IS NULL THEN NULL ELSE jsonb_build_object(
                'held_at_isolation',r.held_units,'isolated_at',r.isolated_at,
                'remote_status_known_at',r.resolved_at) END
        ) AS value
        FROM links l
        LEFT JOIN ledgers f ON f.kind=l.kind AND f.operation_id=l.operation_id
        LEFT JOIN gmi.model_queue q ON q.owner_user_id=l.owner_user_id
            AND q.kind=l.kind AND q.operation_id=l.operation_id
        LEFT JOIN gmi.model_risk_isolations r ON r.owner_user_id=l.owner_user_id
            AND r.kind=l.kind AND r.operation_id=l.operation_id
    )
    SELECT jsonb_build_object(
        'incident_id',i.incident_id,'owner_user_id',i.owner_user_id,
        'observed_at',clock_timestamp(),'basis','current_operation_records',
        'operations',coalesce((SELECT jsonb_agg(value ORDER BY kind,operation_id)
            FROM operations),'[]'::jsonb))
    INTO result FROM item i;
    IF result IS NULL THEN RAISE EXCEPTION 'Incident unavailable.'; END IF;
    RETURN result;
END $incident_state$;
"""
FUNCTIONS = ((SIGNATURE, READ, True),)

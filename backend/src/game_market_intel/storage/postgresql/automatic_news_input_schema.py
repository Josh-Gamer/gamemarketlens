"""Inactive restricted B-to-C snapshot read; no dispatch or state mutation."""

# Explicit SQL is reviewed and catalogued with the successor, not on import.
# ruff: noqa: E501

SIGNATURE = "read_automatic_news_input(uuid,uuid,text)"
READ = """
CREATE FUNCTION gmi.read_automatic_news_input(p_owner uuid,p_attempt uuid,p_execution text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $news_input_read$
DECLARE result jsonb;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_execution IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Automatic news input authentication unavailable.'; END IF;
    -- One statement captures immutable byte custody and the corresponding run.
    -- B and C operation IDs need not match: find B only by owner/product attempt.
    SELECT jsonb_build_object(
        'execution',encode(e.content,'hex'), 'attempt',a.state,
        'original',encode(root.content,'hex'),
        'target',encode(COALESCE(t.content,o.content),'hex'),
        'run_id',COALESCE(t.run_id,o.run_id),
        'candidate',encode(c.content,'hex'), 'prior_receipts',c.prior_receipts,
        'discovery',encode(d.content,'hex'), 'bundle',encode(b.content,'hex'),
        'collection',CASE WHEN r.run_id IS NULL THEN NULL ELSE
            jsonb_build_object('version','competition-collection-run-v1',
                'owner_user_id',r.owner_user_id,'run_id',r.run_id,'report_id',r.report_id,
                'binding_sha256',r.binding_sha256,'plan',r.plan,'state',r.state,
                'collection_receipts',r.collection_receipts,'created_at',r.created_at,
                'updated_at',r.updated_at,'deadline_at',r.deadline_at,
                'closed_at',r.closed_at,'bundle_sha256',r.bundle_sha256,
                'automatic_budget',a.state->'execution_budget') END)
    INTO result
    FROM gmi.automatic_research_plans e
    JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)
    JOIN gmi.automatic_reports report ON report.owner_user_id=e.owner_user_id
        AND report.report_id=a.state#>>'{original,report_id}'
        AND report.lifecycle_state='active' AND report.report_family='joint_game_evidence'
    JOIN gmi.automatic_report_artifacts root ON root.owner_user_id=report.owner_user_id
        AND root.report_id=report.report_id AND root.artifact_kind='json'
        AND root.sha256=a.state#>>'{original,content_sha256}'
        AND root.sha256=encode(sha256(root.content),'hex')
    LEFT JOIN gmi.automatic_collection_targets t ON t.owner_user_id=e.owner_user_id
        AND t.attempt_id=e.attempt_id
    LEFT JOIN gmi.automatic_strategy_originals o ON o.owner_user_id=e.owner_user_id
        AND o.attempt_id=e.attempt_id
    LEFT JOIN gmi.automatic_collection_candidates c ON c.owner_user_id=t.owner_user_id
        AND c.run_id=t.run_id
    LEFT JOIN gmi.automatic_collection_discovery d ON d.owner_user_id=c.owner_user_id
        AND d.run_id=c.run_id
    LEFT JOIN gmi.competition_collection_runs r ON r.owner_user_id=t.owner_user_id
        AND r.run_id=t.run_id AND r.product_attempt_id=e.attempt_id
    LEFT JOIN gmi.competition_collection_artifacts b ON b.owner_user_id=r.owner_user_id
        AND b.run_id=r.run_id
    WHERE e.owner_user_id=p_owner AND e.attempt_id=p_attempt AND e.sha256=p_execution
        AND e.sha256=encode(sha256(e.content),'hex')
        AND e.request_sha256=a.state->>'request_sha256'
        AND ((t.run_id IS NOT NULL AND o.run_id IS NULL
            AND t.sha256=encode(sha256(t.content),'hex')
            AND t.binding->>'execution_sha256'=e.sha256
            AND c.parent_sha256=t.sha256 AND c.sha256=encode(sha256(c.content),'hex')
            AND c.binding->>'execution_sha256'=e.sha256
            AND r.product_request_sha256=e.request_sha256
            AND r.original_sha256=root.sha256 AND r.report_id=report.report_id
            AND r.state='collected' AND r.binding_sha256=c.sha256
            AND b.sha256=r.bundle_sha256 AND b.sha256=encode(sha256(b.content),'hex')
            AND (b.retention_until IS NULL OR b.retention_until>statement_timestamp())
            AND ((c.discovery_sha256 IS NULL AND d.run_id IS NULL)
                OR (c.discovery_sha256 IS NOT NULL AND d.sha256=c.discovery_bytes_sha256
                    AND d.sha256=encode(sha256(d.content),'hex')
                    AND (d.retention_until IS NULL OR d.retention_until>statement_timestamp())))
            AND EXISTS(SELECT 1 FROM gmi.competition_collection_inputs i
                WHERE i.owner_user_id=p_owner AND i.run_id=r.run_id
                    AND i.report_id=report.report_id AND i.original_sha256=root.sha256))
        OR (o.run_id IS NOT NULL AND t.run_id IS NULL
            AND o.sha256=encode(sha256(o.content),'hex')
            AND o.binding->>'execution_sha256'=e.sha256
            AND o.binding->>'original_report_id'=report.report_id
            AND o.binding->>'original_sha256'=root.sha256
            AND o.binding->'plan'='null'::jsonb
            AND NOT EXISTS(SELECT 1 FROM gmi.competition_collection_runs other
                WHERE other.owner_user_id=p_owner AND other.product_attempt_id=p_attempt)));
    IF result IS NULL THEN RAISE EXCEPTION 'Automatic news input custody unavailable.'; END IF;
    -- The caller still rederives the graph after its read transaction closes.
    -- A current dispatch must reacquire its independent phase/fence/fee guards.
    RETURN result;
END;
$news_input_read$;
"""

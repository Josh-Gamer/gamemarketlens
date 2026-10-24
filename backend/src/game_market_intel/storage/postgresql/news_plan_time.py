"""Server-side C clock derived from persisted plan fields, never computed JSON."""

# Fixed candidate helper; no runtime grant or installation on import.
# ruff: noqa: E501
SIGNATURE = "news_plan_deadline(jsonb)"
DEADLINE = """
CREATE FUNCTION gmi.news_plan_deadline(p_plan jsonb)
RETURNS timestamptz LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_plan_deadline$
DECLARE started timestamptz; parent_end timestamptz; deadline timestamptz; sources integer;
BEGIN
    IF p_plan IS NULL OR jsonb_typeof(p_plan) IS DISTINCT FROM 'object'
       OR p_plan->>'version' IS DISTINCT FROM 'news-execution-plan-v1'
       OR jsonb_typeof(p_plan->'created_at') IS DISTINCT FROM 'string'
       OR jsonb_typeof(p_plan->'product_deadline_at') IS DISTINCT FROM 'string'
       OR jsonb_typeof(p_plan->'sources') IS DISTINCT FROM 'array'
       OR p_plan ? 'deadline_at'
    THEN RAISE EXCEPTION 'News plan clock fields unavailable.'; END IF;
    started:=(p_plan->>'created_at')::timestamptz;
    parent_end:=(p_plan->>'product_deadline_at')::timestamptz;
    sources:=jsonb_array_length(p_plan->'sources');
    IF NOT isfinite(started) OR NOT isfinite(parent_end) OR sources NOT BETWEEN 1 AND 6
    THEN RAISE EXCEPTION 'News plan clock bounds unavailable.'; END IF;
    -- Same fixed source wait90 + transport8, queue330 + model270 + completion30
    -- as NewsExecutionPlan. No caller timestamp or synthetic distant expiry.
    deadline:=started+make_interval(secs=>98*sources+630);
    IF deadline>parent_end THEN RAISE EXCEPTION 'News plan exceeds its parent clock.'; END IF;
    RETURN deadline;
END;
$news_plan_deadline$;
"""

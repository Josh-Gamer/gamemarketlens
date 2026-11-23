"""Receipt arithmetic, one-shot daily admission and report-retirement cleanup."""

# ruff: noqa: E501

CHARGE = """
CREATE FUNCTION gmi.saved_event_review_charge(b jsonb) RETURNS bigint
LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path=pg_catalog AS $f$
DECLARE u jsonb:=b->'usage'; i jsonb:=u->'input_tokens_details'; o jsonb:=u->'output_tokens_details'; v jsonb;
    incoming bigint; outgoing bigint; cached bigint; written bigint;
BEGIN
    IF b->>'model' IS DISTINCT FROM 'gpt-6-luna' OR b->>'service_tier' IS DISTINCT FROM 'default'
       OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(b) k) IS DISTINCT FROM ARRAY['model','service_tier','usage']
       OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(u) k) IS DISTINCT FROM
            ARRAY['input_tokens','input_tokens_details','output_tokens','output_tokens_details','total_tokens']
       OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(i-'cache_write_tokens_details') k)
            IS DISTINCT FROM ARRAY['cache_write_tokens','cached_tokens']
       OR (SELECT array_agg(k ORDER BY k COLLATE "C") FROM jsonb_object_keys(o) k) IS DISTINCT FROM ARRAY['reasoning_tokens']
    THEN RETURN NULL; END IF;
    FOREACH v IN ARRAY ARRAY[u->'input_tokens',u->'output_tokens',u->'total_tokens',i->'cached_tokens',
                              i->'cache_write_tokens',o->'reasoning_tokens'] LOOP
        IF jsonb_typeof(v) IS DISTINCT FROM 'number' OR v::text !~ '^[0-9]{1,7}$' THEN RETURN NULL; END IF;
    END LOOP;
    incoming:=(u->>'input_tokens')::bigint; outgoing:=(u->>'output_tokens')::bigint;
    cached:=(i->>'cached_tokens')::bigint; written:=(i->>'cache_write_tokens')::bigint;
    IF incoming>922000 OR outgoing>16384 OR (u->>'total_tokens')::bigint<>incoming+outgoing
       OR written+cached>incoming OR (o->>'reasoning_tokens')::bigint>outgoing
       OR (i ? 'cache_write_tokens_details' AND (
            i->'cache_write_tokens_details' IS DISTINCT FROM jsonb_build_object('ttl_12h_tokens',0,'ttl_30m_tokens',written)
            OR (i#>'{cache_write_tokens_details,ttl_12h_tokens}')::text !~ '^[0-9]+$'
            OR (i#>'{cache_write_tokens_details,ttl_30m_tokens}')::text !~ '^[0-9]+$'))
    THEN RETURN NULL; END IF;
    IF incoming>272000 THEN RETURN (incoming-cached-written)*200+cached*20+written*250+outgoing*750; END IF;
    RETURN (incoming-cached-written)*100+cached*10+written*125+outgoing*500;
END;$f$;
"""

GUARD = """
CREATE FUNCTION gmi.saved_event_review_daily_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE s gmi.saved_event_reviews%ROWTYPE; stage jsonb:=NEW.state#>'{stages,0}';
BEGIN
    SELECT * INTO s FROM gmi.saved_event_reviews WHERE owner_user_id=NEW.owner_user_id AND operation_id=NEW.attempt_id;
    IF s.operation_id IS NULL OR NEW.state->>'request_sha256' IS DISTINCT FROM s.grant_data->>'review_manifest_sha256'
       OR jsonb_array_length(NEW.state->'stages') IS DISTINCT FROM 1
       OR stage->>'stage' IS DISTINCT FROM 'news_review' OR stage->'cost_policy' IS DISTINCT FROM s.policy
       OR stage->'reserved_units' IS DISTINCT FROM '242788000'::jsonb
       OR NEW.state->>'result' IS NOT NULL OR NEW.state->>'original' IS NOT NULL OR NEW.state->>'execution_budget' IS NOT NULL
       OR (TG_OP='INSERT' AND (s.registered_at IS NOT NULL OR s.deadline<=clock_timestamp() OR s.revoked_at IS NOT NULL
           OR stage->>'state' IS DISTINCT FROM 'planned' OR stage->>'execution' IS NOT NULL))
       OR (stage->>'execution' IS NOT NULL AND (stage#>>'{execution,kind}' IS DISTINCT FROM 'news'
           OR stage#>'{execution,request}' IS DISTINCT FROM s.request_binding))
       OR (stage->>'state'='settled' AND (s.actual_units IS NULL OR stage->'actual_units' IS DISTINCT FROM to_jsonb(s.actual_units)))
    THEN RAISE EXCEPTION 'Invalid supplemental daily journal.'; END IF;
    RETURN NEW;
END;$f$;
"""

RETIRE = """
CREATE FUNCTION gmi.retire_saved_event_review() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
BEGIN
    UPDATE gmi.saved_event_reviews SET revoked_at=COALESCE(revoked_at,clock_timestamp()),payload=NULL
        WHERE owner_user_id=OLD.owner_user_id AND report_id=OLD.report_id;
    RETURN NULL;
END;$f$;
"""

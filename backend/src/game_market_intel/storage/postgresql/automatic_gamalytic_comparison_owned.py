"""Owned comparison capture, immutable binding and on-demand call reservation.

Inactive definitions: no installer or runtime grants. Snapshot reads use the
existing B custody reader under the same current execution lock as the target.
"""

# Reviewed fixed SQL; never interpolate caller input.
# ruff: noqa: E501

READ_SIGNATURE = "read_automatic_gamalytic_comparison_input(uuid,uuid,text)"
BIND_SIGNATURE = "bind_automatic_gamalytic_comparisons(uuid,uuid,bytea)"
RESERVE_SIGNATURE = "reserve_automatic_gamalytic_comparison(uuid,uuid,bytea,uuid)"
FUNCTION_SIGNATURES = (READ_SIGNATURE, BIND_SIGNATURE, RESERVE_SIGNATURE)

READ = """
CREATE FUNCTION gmi.read_automatic_gamalytic_comparison_input(
    p_owner uuid,p_attempt uuid,p_execution text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_comparison_read$
DECLARE current_input jsonb; saved jsonb;
BEGIN
    current_input:=gmi.capture_automatic_gamalytic_input(
        p_owner,p_attempt,p_execution,'commercial_comparisons');
    saved:=gmi.read_automatic_news_input(p_owner,p_attempt,p_execution);
    IF saved->'execution' IS DISTINCT FROM current_input->'execution'
       OR saved->'attempt' IS DISTINCT FROM current_input->'attempt'
    THEN RAISE EXCEPTION 'Commercial comparison snapshot changed.'; END IF;
    RETURN current_input||jsonb_build_object('collection_input',saved);
END;
$gamalytic_comparison_read$;
"""

BIND = """
CREATE FUNCTION gmi.bind_automatic_gamalytic_comparisons(p_owner uuid,p_attempt uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_comparison_bind$
DECLARE supplied jsonb; snapshot jsonb; expected jsonb; checkpoint jsonb;
    operations jsonb; calls jsonb;
BEGIN
    calls:=gmi.gamalytic_phase_calls_internal(p_content);
    supplied:=convert_from(p_content,'UTF8')::jsonb;
    IF supplied->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR supplied->>'attempt_id' IS DISTINCT FROM p_attempt::text
       OR supplied#>>'{preview,phase,phase}' IS DISTINCT FROM 'commercial_comparisons'
    THEN RAISE EXCEPTION 'Commercial comparison owner differs.'; END IF;
    snapshot:=gmi.read_automatic_gamalytic_comparison_input(p_owner,p_attempt,supplied->>'execution_sha256');
    checkpoint:=convert_from(decode(snapshot->>'checkpoint','hex'),'UTF8')::jsonb;
    SELECT COALESCE(jsonb_object_agg(c#>>'{request,subject_id}',c->'operation_id'),'{}'::jsonb)
        INTO operations FROM jsonb_array_elements(calls) c;
    expected:=gmi.derive_automatic_gamalytic_comparisons(snapshot->'collection_input',checkpoint,
        (supplied#>>'{preview,operation_id}')::uuid,operations,clock_timestamp());
    IF p_content IS DISTINCT FROM gmi.news_binding_canonical(expected,0)
       OR NOT EXISTS(SELECT 1 FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_attempt
            AND session_deadline>=(expected#>>'{preview,phase,deadline_at}')::timestamptz)
    THEN RAISE EXCEPTION 'Commercial comparison differs from current owned input.'; END IF;
    RETURN gmi.register_gamalytic_phase_internal(p_owner,p_content);
END;
$gamalytic_comparison_bind$;
"""

RESERVE = """
CREATE FUNCTION gmi.reserve_automatic_gamalytic_comparison(
    p_owner uuid,p_attempt uuid,p_content bytea,p_operation uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_comparison_reserve$
DECLARE saved bytea; call jsonb;
BEGIN
    IF p_operation IS NULL OR p_operation='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Commercial comparison operation unavailable.'; END IF;
    saved:=gmi.bind_automatic_gamalytic_comparisons(p_owner,p_attempt,p_content);
    SELECT c INTO call FROM jsonb_array_elements(gmi.gamalytic_phase_calls_internal(saved)) c
        WHERE c->>'operation_id'=p_operation::text;
    IF call IS NULL THEN RAISE EXCEPTION 'Commercial comparison call not planned.'; END IF;
    -- Acquire only the requested call, never the whole comparison allowance.
    -- Existing dispatched/unknown receipts replay unchanged, not as permission.
    RETURN gmi.register_gamalytic_phase_call_internal(p_owner,encode(sha256(saved),'hex'),
        gmi.news_binding_canonical(call,0));
END;
$gamalytic_comparison_reserve$;
"""

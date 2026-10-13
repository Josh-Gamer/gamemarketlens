"""Candidate finite source authority; no current runtime activation.

Validation retains the reviewed source-use shapes from the isolated SC14 draft,
with explicit V2 timing. It does not import or enable that old migration.
"""

VALIDATE = """
CREATE FUNCTION gmi.validate_competition_plan(p_plan jsonb) RETURNS void
LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_plan$
DECLARE
    source_use jsonb;
    request_row jsonb;
    binding jsonb;
    flag text;
    stamp timestamptz:=statement_timestamp();
BEGIN
    IF jsonb_typeof(p_plan) IS DISTINCT FROM 'object'
       OR octet_length(p_plan::text)>16384
       OR (SELECT count(*) FROM jsonb_object_keys(p_plan))<>11
       OR p_plan-ARRAY['version','model_plan','collection_authorization_reference',
            'source_charge','profiles','histories','maximum_subjects','maximum_candidates',
            'source_concurrency','source_retries','deadline_seconds']<>'{}'::jsonb
       OR p_plan->>'version' IS DISTINCT FROM 'strategic-competition-plan-v2'
       OR jsonb_typeof(p_plan->'model_plan') IS DISTINCT FROM 'object'
       OR p_plan->>'source_charge' IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
       OR COALESCE(char_length(p_plan->>'collection_authorization_reference'),0)
            NOT BETWEEN 1 AND 160
       OR p_plan->'maximum_subjects' IS DISTINCT FROM '6'::jsonb
       OR p_plan->'maximum_candidates' IS DISTINCT FROM '20'::jsonb
       OR p_plan->'source_concurrency' IS DISTINCT FROM '1'::jsonb
       OR p_plan->'source_retries' IS DISTINCT FROM '0'::jsonb
       OR jsonb_typeof(p_plan->'profiles') IS DISTINCT FROM 'array'
       OR jsonb_typeof(p_plan->'histories') IS DISTINCT FROM 'array'
    THEN RAISE EXCEPTION 'Competitive configuration unavailable.'; END IF;
    IF jsonb_array_length(p_plan->'profiles')>6
       OR jsonb_array_length(p_plan->'histories')>6
       OR jsonb_array_length(p_plan->'profiles')+jsonb_array_length(p_plan->'histories')=0
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan->'profiles') AS r
            GROUP BY r->>'igdb_id' HAVING count(*)>1)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan->'histories') AS r
            GROUP BY r->'request' HAVING count(*)>1)
    THEN RAISE EXCEPTION 'Competitive source bounds unavailable.'; END IF;
    IF p_plan->'deadline_seconds' IS DISTINCT FROM to_jsonb(
        jsonb_array_length(p_plan->'profiles')*114
        +jsonb_array_length(p_plan->'histories')*102+510)
    THEN RAISE EXCEPTION 'Competitive timing unavailable.'; END IF;
    FOR source_use IN
        SELECT value FROM jsonb_array_elements(p_plan->'profiles')
        UNION ALL
        SELECT value->'use' FROM jsonb_array_elements(p_plan->'histories')
    LOOP
        IF jsonb_typeof(source_use) IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(source_use))<>11
           OR COALESCE(char_length(source_use->>'authorization_reference'),0)
                NOT BETWEEN 1 AND 160
           OR source_use->'collection' IS DISTINCT FROM 'true'::jsonb
           OR source_use->'storage' IS DISTINCT FROM 'true'::jsonb
           OR source_use->'synthetic' IS DISTINCT FROM p_plan#>'{model_plan,cost,synthetic}'
           OR source_use->>'expires_at' IS NULL OR source_use->>'retention_until' IS NULL
           OR NOT isfinite((source_use->>'expires_at')::timestamptz)
           OR NOT isfinite((source_use->>'retention_until')::timestamptz)
           OR (source_use->>'expires_at')::timestamptz<=stamp
           OR (source_use->>'expires_at')::timestamptz>
                (p_plan#>>'{model_plan,expires_at}')::timestamptz
           OR (source_use->>'retention_until')::timestamptz<=
                (source_use->>'expires_at')::timestamptz
        THEN RAISE EXCEPTION 'Competitive source authority unavailable.'; END IF;
        FOREACH flag IN ARRAY ARRAY['collection','storage','synthetic','display','export'] LOOP
            IF jsonb_typeof(source_use->flag) IS DISTINCT FROM 'boolean'
            THEN RAISE EXCEPTION 'Competitive source permission unavailable.'; END IF;
        END LOOP;
    END LOOP;
    FOR source_use IN SELECT value FROM jsonb_array_elements(p_plan->'profiles') LOOP
        IF source_use-ARRAY['version','igdb_id','authorization_reference','expires_at',
            'retention_until','collection','storage','model_text','display','export','synthetic']
                <>'{}'::jsonb
           OR source_use->>'version' IS DISTINCT FROM 'strategic-igdb-profile-use-v1'
           OR jsonb_typeof(source_use->'model_text') IS DISTINCT FROM 'boolean'
           OR jsonb_typeof(source_use->'igdb_id') IS DISTINCT FROM 'number'
           OR source_use->>'igdb_id' !~ '^[1-9][0-9]{0,9}$'
           OR (source_use->>'igdb_id')::bigint>2147483647
        THEN RAISE EXCEPTION 'Competitive profile authority unavailable.'; END IF;
    END LOOP;
    FOR request_row,source_use IN
        SELECT value->'request',value->'use'
        FROM jsonb_array_elements(p_plan->'histories') AS h
        WHERE (h-ARRAY['request','use']='{}'::jsonb)
            AND (SELECT count(*) FROM jsonb_object_keys(h))=2
    LOOP
        IF source_use-ARRAY['version','request_sha256','authorization_reference','expires_at',
            'retention_until','collection','storage','model_metrics','display','export','synthetic']
                <>'{}'::jsonb
           OR source_use->>'version' IS DISTINCT FROM 'strategic-itad-history-use-v1'
           OR jsonb_typeof(source_use->'model_metrics') IS DISTINCT FROM 'boolean'
           OR COALESCE(source_use->>'request_sha256','') !~ '^[0-9a-f]{64}$'
           OR jsonb_typeof(request_row) IS DISTINCT FROM 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(request_row))<>9
           OR request_row-ARRAY['version','binding','country','currency','platform','shop',
                'window_start','window_end','baseline_lookback_days']<>'{}'::jsonb
           OR request_row->>'version' IS DISTINCT FROM 'itad-history-request-v1'
           OR request_row->>'country' IS DISTINCT FROM 'US'
           OR request_row->>'currency' IS DISTINCT FROM 'USD'
           OR request_row->>'platform' IS DISTINCT FROM 'Windows'
           OR request_row->'shop' IS DISTINCT FROM '61'::jsonb
           OR COALESCE(request_row->>'baseline_lookback_days','') !~ '^(0|[1-9][0-9]?)$'
           OR jsonb_typeof(request_row->'baseline_lookback_days') IS DISTINCT FROM 'number'
           OR (request_row->>'baseline_lookback_days')::integer>30
           OR request_row->>'window_start' IS NULL OR request_row->>'window_end' IS NULL
           OR NOT isfinite((request_row->>'window_start')::timestamptz)
           OR NOT isfinite((request_row->>'window_end')::timestamptz)
           OR (request_row->>'window_end')::timestamptz>stamp
           OR (request_row->>'window_end')::timestamptz<=
                (request_row->>'window_start')::timestamptz
           OR (request_row->>'window_end')::timestamptz-
                (request_row->>'window_start')::timestamptz>interval '730 days'
        THEN RAISE EXCEPTION 'Competitive history authority unavailable.'; END IF;
        binding:=request_row->'binding';
        IF jsonb_typeof(binding) IS DISTINCT FROM 'object'
           OR COALESCE(binding->>'itad_id','') !~
                '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
           OR jsonb_typeof(binding->'selection_revision') IS DISTINCT FROM 'number'
           OR COALESCE(binding->>'selection_revision','') !~ '^[1-9][0-9]*$'
        THEN RAISE EXCEPTION 'Competitive history identity unavailable.'; END IF;
        IF binding ? 'igdb_id' THEN
            IF binding-ARRAY['igdb_id','steam_app_id','itad_id','selection_revision',
                'country','shops','platform','vouchers','contract']<>'{}'::jsonb
               OR (SELECT count(*) FROM jsonb_object_keys(binding))<>9
               OR binding->>'contract' IS DISTINCT FROM 'selected_igdb_itad_price_snapshot_v1'
               OR COALESCE(binding->>'igdb_id','') !~ '^[1-9][0-9]{0,9}$'
               OR jsonb_typeof(binding->'igdb_id') IS DISTINCT FROM 'number'
            THEN RAISE EXCEPTION 'Competitive IGDB price binding unavailable.'; END IF;
        ELSE
            IF binding-ARRAY['native_identity','steam_app_id','itad_id','selection_revision',
                'country','shops','platform','vouchers','contract']<>'{}'::jsonb
               OR (SELECT count(*) FROM jsonb_object_keys(binding))<>9
               OR binding->>'contract' IS DISTINCT FROM 'joint_native_itad_price_snapshot_v1'
               OR COALESCE(binding->>'native_identity','') NOT IN ('steam','provider')
               OR (binding->>'native_identity'='steam'
                    AND jsonb_typeof(binding->'steam_app_id') IS DISTINCT FROM 'number')
            THEN RAISE EXCEPTION 'Competitive native price binding unavailable.'; END IF;
        END IF;
        IF binding->>'country' IS DISTINCT FROM 'US'
           OR binding->'shops' IS DISTINCT FROM '[61,35]'::jsonb
           OR binding->>'platform' IS DISTINCT FROM 'Windows'
           OR binding->'vouchers' IS DISTINCT FROM 'false'::jsonb
        THEN RAISE EXCEPTION 'Competitive price scope unavailable.'; END IF;
    END LOOP;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_plan->'histories') AS h
        WHERE jsonb_typeof(h) IS DISTINCT FROM 'object'
            OR h-ARRAY['request','use']<>'{}'::jsonb
            OR (SELECT count(*) FROM jsonb_object_keys(h))<>2)
    THEN RAISE EXCEPTION 'Competitive history shape unavailable.'; END IF;
END;
$competition_plan$;
"""  # noqa: E501

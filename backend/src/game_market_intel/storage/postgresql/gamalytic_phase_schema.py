"""Private immutable phase inventory and exact-call registration primitives.

These ungranted helpers do not derive authority from caller data. The successor's
owned wrapper must independently recapture plan/identity/phase, compare this
inventory, and check session, worker, fees and source rights before using them.
"""
# Fixed reviewed SQL; no import-time installation, grants or provider access.
# ruff: noqa: E501

TABLES = ("gamalytic_collection_phases",)
VALIDATE_SIGNATURE = "gamalytic_phase_calls_internal(bytea)"
REGISTER_SIGNATURE = "register_gamalytic_phase_internal(uuid,bytea)"
READ_SIGNATURE = "read_gamalytic_phase_internal(uuid,uuid,text,text)"
CALL_SIGNATURE = "register_gamalytic_phase_call_internal(uuid,text,bytea)"
FUNCTION_SIGNATURES = (
    VALIDATE_SIGNATURE,
    REGISTER_SIGNATURE,
    READ_SIGNATURE,
    CALL_SIGNATURE,
)

DDL = """
CREATE TABLE gmi.gamalytic_collection_phases (
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    phase text NOT NULL CHECK(phase IN('commercial_target','commercial_comparisons')),
    operation_id uuid NOT NULL UNIQUE,
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 65536),
    sha256 text NOT NULL CHECK(sha256=encode(sha256(content),'hex')),
    binding jsonb NOT NULL CHECK(binding=convert_from(content,'UTF8')::jsonb),
    registered_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(owner_user_id,attempt_id,phase),
    FOREIGN KEY(owner_user_id,attempt_id) REFERENCES gmi.automatic_research_plans(owner_user_id,attempt_id),
    CHECK(binding->>'owner_user_id' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(binding->>'attempt_id' IS NOT DISTINCT FROM attempt_id::text),
    CHECK(binding#>>'{preview,phase,phase}' IS NOT DISTINCT FROM phase),
    CHECK(binding#>>'{preview,operation_id}' IS NOT DISTINCT FROM operation_id::text)
);
"""

VALIDATE = """
CREATE FUNCTION gmi.gamalytic_phase_calls_internal(p_content bytea)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_phase_calls$
DECLARE value jsonb; preview jsonb; phase jsonb; calls jsonb:='[]'; item jsonb;
    call jsonb; field text; maximum integer; started timestamptz; deadline timestamptz;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 65536
    THEN RAISE EXCEPTION 'Commercial phase bytes unavailable.'; END IF;
    value:=convert_from(p_content,'UTF8')::jsonb; preview:=value->'preview'; phase:=preview->'phase';
    IF jsonb_typeof(value) IS DISTINCT FROM 'object'
       OR p_content IS DISTINCT FROM gmi.news_binding_canonical(value,0)
       OR value->>'version' IS DISTINCT FROM 'gamalytic-phase-binding-v1'
       OR NOT value ?& ARRAY['version','owner_user_id','attempt_id','request_sha256','execution_sha256','policy_sha256','preview']
       OR value-ARRAY['version','owner_user_id','attempt_id','request_sha256','execution_sha256','policy_sha256','preview']<>'{}'::jsonb
       OR jsonb_typeof(preview) IS DISTINCT FROM 'object' OR jsonb_typeof(phase) IS DISTINCT FROM 'object'
       OR NOT phase ?& ARRAY['phase','started_at','deadline_at']
       OR phase-ARRAY['phase','started_at','deadline_at']<>'{}'::jsonb
       OR preview->>'execution_sha256' IS DISTINCT FROM value->>'execution_sha256'
       OR jsonb_typeof(phase->'started_at') IS DISTINCT FROM 'string'
       OR jsonb_typeof(phase->'deadline_at') IS DISTINCT FROM 'string'
    THEN RAISE EXCEPTION 'Commercial phase shape differs.'; END IF;
    FOREACH field IN ARRAY ARRAY['owner_user_id','attempt_id'] LOOP
        IF jsonb_typeof(value->field) IS DISTINCT FROM 'string'
           OR (value->>field)::uuid='00000000-0000-0000-0000-000000000000'::uuid
        THEN RAISE EXCEPTION 'Commercial phase owner differs.'; END IF;
    END LOOP;
    FOREACH field IN ARRAY ARRAY['request_sha256','execution_sha256','policy_sha256'] LOOP
        IF jsonb_typeof(value->field) IS DISTINCT FROM 'string' OR value->>field !~ '^[0-9a-f]{64}$'
        THEN RAISE EXCEPTION 'Commercial phase hash differs.'; END IF;
    END LOOP;
    IF jsonb_typeof(preview->'operation_id') IS DISTINCT FROM 'string'
       OR (preview->>'operation_id')::uuid='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Commercial phase operation differs.'; END IF;
    started:=(phase->>'started_at')::timestamptz; deadline:=(phase->>'deadline_at')::timestamptz;
    IF NOT isfinite(started) OR NOT isfinite(deadline) OR started>=deadline
    THEN RAISE EXCEPTION 'Commercial phase clock differs.'; END IF;
    IF phase->>'phase'='commercial_target' THEN
        IF preview->>'version' IS DISTINCT FROM 'automatic-gamalytic-target-v1'
           OR NOT preview ?& ARRAY['version','execution_sha256','command_sha256','identity_sha256','phase','operation_id','metric_scope','purchase_option_not_measured','collection','omission']
           OR preview-ARRAY['version','execution_sha256','command_sha256','identity_sha256','phase','operation_id','metric_scope','purchase_option_not_measured','collection','omission']<>'{}'::jsonb
           OR preview->>'metric_scope' IS DISTINCT FROM 'steam_game'
           OR jsonb_typeof(preview->'purchase_option_not_measured') IS DISTINCT FROM 'boolean'
           OR deadline-started<>interval '150 seconds'
           OR (preview->'collection'='null'::jsonb)=(preview->'omission'='null'::jsonb)
           OR (preview->'omission'<>'null'::jsonb AND preview->>'omission' NOT IN(
                'missing_steam_identity','inherited_base_identity','selected_edition_identity','non_game_identity','unqualified_steam_identity'))
        THEN RAISE EXCEPTION 'Commercial target shape differs.'; END IF;
        FOREACH field IN ARRAY ARRAY['command_sha256','identity_sha256'] LOOP
            IF jsonb_typeof(preview->field) IS DISTINCT FROM 'string' OR preview->>field !~ '^[0-9a-f]{64}$'
            THEN RAISE EXCEPTION 'Commercial target hash differs.'; END IF;
        END LOOP;
        IF preview->'collection'<>'null'::jsonb THEN
            call:=preview->'collection';
            IF call->>'operation_id' IS DISTINCT FROM preview->>'operation_id'
               OR call->>'identity_sha256' IS DISTINCT FROM preview->>'identity_sha256'
               OR call#>>'{request,subject_id}' IS DISTINCT FROM 'subject-0'
            THEN RAISE EXCEPTION 'Commercial target call differs.'; END IF;
            calls:=jsonb_build_array(call);
        END IF;
    ELSIF phase->>'phase'='commercial_comparisons' THEN
        IF preview->>'version' IS DISTINCT FROM 'automatic-gamalytic-comparisons-v1'
           OR NOT preview ?& ARRAY['version','execution_sha256','original_sha256','collection_binding_sha256','collection_run_id','bundle_sha256','phase','operation_id','maximum_calls','subjects','discovery_unavailable']
           OR preview-ARRAY['version','execution_sha256','original_sha256','collection_binding_sha256','collection_run_id','bundle_sha256','phase','operation_id','maximum_calls','subjects','discovery_unavailable']<>'{}'::jsonb
           OR jsonb_typeof(preview->'maximum_calls') IS DISTINCT FROM 'number'
           OR preview->>'maximum_calls' !~ '^[1-5]$'
           OR jsonb_typeof(preview->'subjects') IS DISTINCT FROM 'array'
           OR jsonb_array_length(preview->'subjects')>5
           OR jsonb_typeof(preview->'discovery_unavailable') IS DISTINCT FROM 'boolean'
           OR (preview->>'discovery_unavailable'='true' AND preview->'subjects'<>'[]'::jsonb)
           OR jsonb_typeof(preview->'collection_run_id') IS DISTINCT FROM 'string'
           OR (preview->>'collection_run_id')::uuid='00000000-0000-0000-0000-000000000000'::uuid
        THEN RAISE EXCEPTION 'Commercial comparisons shape differs.'; END IF;
        maximum:=(preview->>'maximum_calls')::integer;
        IF deadline-started<>make_interval(secs=>120*maximum+30)
        THEN RAISE EXCEPTION 'Commercial comparisons clock differs.'; END IF;
        FOREACH field IN ARRAY ARRAY['original_sha256','collection_binding_sha256','bundle_sha256'] LOOP
            IF jsonb_typeof(preview->field) IS DISTINCT FROM 'string' OR preview->>field !~ '^[0-9a-f]{64}$'
            THEN RAISE EXCEPTION 'Commercial comparisons hash differs.'; END IF;
        END LOOP;
        FOR item IN SELECT jsonb_array_elements(preview->'subjects') LOOP
            IF jsonb_typeof(item) IS DISTINCT FROM 'object'
               OR NOT item ?& ARRAY['igdb_id','identity_sha256','collection','omission']
               OR item-ARRAY['igdb_id','identity_sha256','collection','omission']<>'{}'::jsonb
               OR jsonb_typeof(item->'igdb_id') IS DISTINCT FROM 'number'
               OR item->>'igdb_id' !~ '^[1-9][0-9]{0,9}$'
               OR (item->>'igdb_id')::bigint>2147483647
               OR (item->'collection'='null'::jsonb)=(item->'omission'='null'::jsonb)
               OR (item->'identity_sha256'<>'null'::jsonb AND (jsonb_typeof(item->'identity_sha256')<>'string' OR item->>'identity_sha256' !~ '^[0-9a-f]{64}$'))
               OR (item->'omission'<>'null'::jsonb AND item->>'omission' NOT IN(
                    'profile_unavailable','unqualified_comparison','missing_steam_identity','ambiguous_steam_identity',
                    'non_base_game_identity','duplicate_steam_identity','commercial_subject_limit'))
            THEN RAISE EXCEPTION 'Commercial comparison subject differs.'; END IF;
            IF item->'collection'<>'null'::jsonb THEN
                call:=item->'collection';
                IF call->>'identity_sha256' IS DISTINCT FROM item->>'identity_sha256'
                   OR call#>>'{request,subject_id}' IS DISTINCT FROM 'igdb-'||(item->>'igdb_id')
                THEN RAISE EXCEPTION 'Commercial comparison call differs.'; END IF;
                calls:=calls||jsonb_build_array(call);
            END IF;
        END LOOP;
        IF jsonb_array_length(calls)>maximum OR EXISTS(
            SELECT 1 FROM jsonb_array_elements(preview->'subjects') s GROUP BY s->>'igdb_id' HAVING count(*)>1)
        THEN RAISE EXCEPTION 'Commercial comparison inventory repeats or exceeds capacity.'; END IF;
    ELSE RAISE EXCEPTION 'Commercial phase kind unavailable.';
    END IF;
    FOR call IN SELECT jsonb_array_elements(calls) LOOP
        IF jsonb_typeof(call) IS DISTINCT FROM 'object'
           OR NOT call ?& ARRAY['version','owner_user_id','attempt_id','request_sha256','parent_execution_sha256','policy_sha256','operation_id','identity_sha256','request','permission','supplier_allowance_sha256','source_charge','created_at','deadline_at']
           OR call-ARRAY['version','owner_user_id','attempt_id','request_sha256','parent_execution_sha256','policy_sha256','operation_id','identity_sha256','request','permission','supplier_allowance_sha256','source_charge','created_at','deadline_at']<>'{}'::jsonb
           OR call->>'version' IS DISTINCT FROM 'gamalytic-collection-binding-v1'
           OR jsonb_typeof(call->'request') IS DISTINCT FROM 'object'
           OR NOT (call->'request') ?& ARRAY['version','subject_id','steam_app_id']
           OR (call->'request')-ARRAY['version','subject_id','steam_app_id']<>'{}'::jsonb
           OR COALESCE(call#>>'{request,version}','') NOT IN('gamalytic-detail-request-v1','gamalytic-detail-request-v2')
           OR call#>>'{request,version}' IS DISTINCT FROM calls#>>'{0,request,version}'
           OR jsonb_typeof(call#>'{request,steam_app_id}') IS DISTINCT FROM 'number'
           OR call#>>'{request,steam_app_id}' !~ '^[1-9][0-9]{0,9}$'
           OR (call#>>'{request,steam_app_id}')::bigint>4294967295
           OR call->>'owner_user_id' IS DISTINCT FROM value->>'owner_user_id'
           OR call->>'attempt_id' IS DISTINCT FROM value->>'attempt_id'
           OR call->>'request_sha256' IS DISTINCT FROM value->>'request_sha256'
           OR call->>'parent_execution_sha256' IS DISTINCT FROM value->>'execution_sha256'
           OR call->>'policy_sha256' IS DISTINCT FROM value->>'policy_sha256'
           OR (call->>'created_at')::timestamptz IS DISTINCT FROM started
           OR (call->>'deadline_at')::timestamptz IS DISTINCT FROM deadline-interval '30 seconds'
           OR call->'permission' IS DISTINCT FROM calls#>'{0,permission}'
           OR call->'supplier_allowance_sha256' IS DISTINCT FROM calls#>'{0,supplier_allowance_sha256}'
           OR call->>'source_charge' IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
           OR jsonb_typeof(call->'operation_id') IS DISTINCT FROM 'string'
           OR (call->>'operation_id')::uuid='00000000-0000-0000-0000-000000000000'::uuid
        THEN RAISE EXCEPTION 'Commercial phase call custody differs.'; END IF;
        FOREACH field IN ARRAY ARRAY['identity_sha256','supplier_allowance_sha256'] LOOP
            IF jsonb_typeof(call->field) IS DISTINCT FROM 'string' OR call->>field !~ '^[0-9a-f]{64}$'
            THEN RAISE EXCEPTION 'Commercial phase call hash differs.'; END IF;
        END LOOP;
        item:=call->'permission';
        IF jsonb_typeof(item) IS DISTINCT FROM 'object'
           OR NOT item ?& ARRAY['authorization_reference','expires_at','retention_until','collection','storage','model_text','model_metrics','display','export','synthetic']
           OR item-ARRAY['authorization_reference','expires_at','retention_until','collection','storage','model_text','model_metrics','display','export','synthetic']<>'{}'::jsonb
           OR jsonb_typeof(item->'authorization_reference') IS DISTINCT FROM 'string'
           OR length(item->>'authorization_reference') NOT BETWEEN 1 AND 160
           OR jsonb_typeof(item->'expires_at') IS DISTINCT FROM 'string'
           OR NOT isfinite((item->>'expires_at')::timestamptz)
           OR (item->>'expires_at')::timestamptz<deadline-interval '30 seconds'
           OR (item->'retention_until'<>'null'::jsonb AND (
                jsonb_typeof(item->'retention_until')<>'string'
                OR NOT isfinite((item->>'retention_until')::timestamptz)
                OR (item->>'retention_until')::timestamptz<=(item->>'expires_at')::timestamptz))
        THEN RAISE EXCEPTION 'Commercial phase permission shape differs.'; END IF;
        FOREACH field IN ARRAY ARRAY['collection','storage','model_text','model_metrics','display','export','synthetic'] LOOP
            IF jsonb_typeof(item->field) IS DISTINCT FROM 'boolean'
            THEN RAISE EXCEPTION 'Commercial phase permission type differs.'; END IF;
        END LOOP;
    END LOOP;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(calls) c GROUP BY c->>'operation_id' HAVING count(*)>1)
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(calls) c GROUP BY c#>>'{request,steam_app_id}' HAVING count(*)>1)
    THEN RAISE EXCEPTION 'Commercial phase repeats a supplier identity.'; END IF;
    RETURN calls;
END;
$gamalytic_phase_calls$;
"""

READ = """
CREATE FUNCTION gmi.read_gamalytic_phase_internal(p_owner uuid,p_attempt uuid,p_phase text,p_hash text)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_phase_read$
DECLARE result bytea;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Commercial phase owner unavailable.'; END IF;
    SELECT content INTO result FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt AND phase=p_phase AND sha256=p_hash;
    IF result IS NULL THEN RAISE EXCEPTION 'Commercial phase unavailable.'; END IF;
    RETURN result;
END;
$gamalytic_phase_read$;
"""

REGISTER = """
CREATE FUNCTION gmi.register_gamalytic_phase_internal(p_owner uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_phase_register$
DECLARE value jsonb; existing bytea; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Commercial phase registration unavailable.'; END IF;
    PERFORM gmi.gamalytic_phase_calls_internal(p_content);
    value:=convert_from(p_content,'UTF8')::jsonb; stamp:=clock_timestamp();
    IF value->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR stamp<(value#>>'{preview,phase,started_at}')::timestamptz
       OR stamp>=(value#>>'{preview,phase,deadline_at}')::timestamptz
    THEN RAISE EXCEPTION 'Commercial phase owner or clock differs.'; END IF;
    -- Unique immutable owner/attempt/phase prevents new UUIDs renewing an inventory.
    -- This short insert precedes allowance/journal locks and performs no provider I/O.
    INSERT INTO gmi.gamalytic_collection_phases(owner_user_id,attempt_id,phase,operation_id,content,sha256,binding)
        VALUES(p_owner,(value->>'attempt_id')::uuid,value#>>'{preview,phase,phase}',
            (value#>>'{preview,operation_id}')::uuid,p_content,encode(sha256(p_content),'hex'),value)
        ON CONFLICT(owner_user_id,attempt_id,phase) DO NOTHING;
    SELECT content INTO existing FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=(value->>'attempt_id')::uuid
            AND phase=value#>>'{preview,phase,phase}';
    IF existing IS DISTINCT FROM p_content THEN RAISE EXCEPTION 'Commercial phase cannot rebind.'; END IF;
    RETURN existing;
END;
$gamalytic_phase_register$;
"""

REGISTER_CALL = """
CREATE FUNCTION gmi.register_gamalytic_phase_call_internal(p_owner uuid,p_phase_hash text,p_content bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_phase_call$
DECLARE call jsonb; phase_content bytea; matches integer;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_phase_hash IS NULL OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 16384
    THEN RAISE EXCEPTION 'Commercial phase call unavailable.'; END IF;
    call:=convert_from(p_content,'UTF8')::jsonb;
    SELECT content INTO phase_content FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=(call->>'attempt_id')::uuid AND sha256=p_phase_hash;
    IF phase_content IS NULL THEN RAISE EXCEPTION 'Commercial phase call has no saved inventory.'; END IF;
    SELECT count(*) INTO matches FROM jsonb_array_elements(gmi.gamalytic_phase_calls_internal(phase_content)) c
        WHERE gmi.news_binding_canonical(c,0)=p_content;
    IF matches<>1 THEN RAISE EXCEPTION 'Commercial phase call differs from saved inventory.'; END IF;
    RETURN gmi.register_gamalytic_collection_internal(p_owner,p_content);
END;
$gamalytic_phase_call$;
"""


def security_statements() -> tuple[str, ...]:
    return (
        "ALTER TABLE gmi.gamalytic_collection_phases ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.gamalytic_collection_phases FORCE ROW LEVEL SECURITY",
        "REVOKE ALL ON gmi.gamalytic_collection_phases FROM PUBLIC",
        "GRANT SELECT,INSERT ON gmi.gamalytic_collection_phases TO gmi_auth_function_owner",
        "CREATE POLICY gamalytic_phase_internal ON gmi.gamalytic_collection_phases "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
        *(f"REVOKE ALL ON FUNCTION gmi.{s} FROM PUBLIC" for s in FUNCTION_SIGNATURES),
    )

"""Independently derive and reserve the owned first commercial call.

Inactive successor definitions only: no installer or runtime grant. The operation
UUID is an opaque correlation key here, pinned by immutable owner/attempt/phase
uniqueness. Python additionally derives UUID5; SQL independently derives every
authority-bearing field, rather than trusting that UUID or a supplied preview.
Registration is not provider dispatch: current scheduler/lease checks still apply.
"""

# Fixed reviewed SQL; never execute provider I/O while holding these locks.
# ruff: noqa: E501

DERIVE_SIGNATURE = (
    "derive_automatic_gamalytic_target(jsonb,uuid,timestamp with time zone)"
)
BIND_SIGNATURE = "bind_automatic_gamalytic_target(uuid,uuid,bytea)"
RESERVE_SIGNATURE = "reserve_automatic_gamalytic_target(uuid,uuid,bytea)"
FUNCTION_SIGNATURES = (DERIVE_SIGNATURE, BIND_SIGNATURE, RESERVE_SIGNATURE)

DERIVE = """
CREATE FUNCTION gmi.derive_automatic_gamalytic_target(p_input jsonb,p_operation uuid,p_now timestamptz)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_target_derive$
DECLARE execution jsonb; command jsonb; checkpoint jsonb; manifest jsonb; scope jsonb;
    phase jsonb; policy jsonb; commercial jsonb; steam jsonb; canonical jsonb;
    catalog jsonb; catalog_game boolean;
    permission jsonb; call jsonb:='null'; preview jsonb; omission text;
    execution_hash text; command_hash text; identity_hash text; canonical_stream text;
    started timestamptz; deadline timestamptz; product_deadline timestamptz; purchase boolean;
BEGIN
    IF p_input IS NULL OR p_operation IS NULL OR p_now IS NULL OR NOT isfinite(p_now)
       OR p_operation='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Commercial derivation context unavailable.'; END IF;
    execution:=convert_from(decode(p_input->>'execution','hex'),'UTF8')::jsonb;
    command:=convert_from(decode(p_input->>'command','hex'),'UTF8')::jsonb;
    checkpoint:=convert_from(decode(p_input->>'checkpoint','hex'),'UTF8')::jsonb;
    execution_hash:=encode(sha256(decode(p_input->>'execution','hex')),'hex');
    command_hash:=encode(sha256(decode(p_input->>'command','hex')),'hex');
    manifest:=command#>'{command,identity}'; scope:=manifest->'scope';
    phase:=checkpoint->'current'; policy:=execution->'policy'; commercial:=policy->'gamalytic';
    started:=(phase->>'started_at')::timestamptz; deadline:=(phase->>'deadline_at')::timestamptz;
    product_deadline:=(checkpoint->>'execution_deadline')::timestamptz;
    IF execution->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'
       OR policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'
       OR jsonb_typeof(commercial) IS DISTINCT FROM 'object'
       OR COALESCE(commercial->>'detail_contract','') NOT IN('gamalytic-detail-v1','gamalytic-detail-v2')
       OR commercial->>'source_charge' IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
       OR p_input->>'execution_sha256' IS DISTINCT FROM execution_hash
       OR p_input->>'command_sha256' IS DISTINCT FROM command_hash
       OR checkpoint->>'plan_sha256' IS DISTINCT FROM execution_hash
       OR command#>>'{command,kind}' IS DISTINCT FROM 'report'
       OR command#>'{command,parent}' IS DISTINCT FROM 'null'::jsonb
       OR phase->>'phase' IS DISTINCT FROM 'commercial_target'
       OR checkpoint->'completed' IS DISTINCT FROM '[]'::jsonb
       OR started IS NULL OR deadline IS NULL OR product_deadline IS NULL
       OR NOT isfinite(started) OR NOT isfinite(deadline) OR NOT isfinite(product_deadline)
       OR started>p_now OR deadline<=p_now OR deadline-started<>interval '150 seconds'
       OR deadline>product_deadline
       OR manifest->>'revoked' IS DISTINCT FROM 'false'
       OR (manifest->>'verified_at')::timestamptz IS NULL
       OR (manifest->>'expires_at')::timestamptz IS NULL
       OR NOT isfinite((manifest->>'verified_at')::timestamptz)
       OR NOT isfinite((manifest->>'expires_at')::timestamptz)
       OR (manifest->>'verified_at')::timestamptz>started
       OR (manifest->>'expires_at')::timestamptz<deadline
       OR jsonb_typeof(scope->'research_object') IS DISTINCT FROM 'object'
       OR encode(sha256(gmi.news_binding_canonical(scope->'research_object',0)),'hex')
            IS DISTINCT FROM execution->>'selected_object_sha256'
       OR jsonb_typeof(scope->'bindings') IS DISTINCT FROM 'array'
    THEN RAISE EXCEPTION 'Commercial derivation custody differs.'; END IF;
    -- research_object is stored; canonical_binding/base_for are Python properties.
    canonical_stream:=CASE scope#>>'{research_object,canonical_source}'
        WHEN 'IGDB' THEN 'igdb' WHEN 'Wikidata' THEN 'wikidata' WHEN 'Steam' THEN 'steam_store' END;
    IF canonical_stream IS NULL OR
       (SELECT count(*) FROM jsonb_array_elements(scope->'bindings') b
            WHERE b->>'stream'=canonical_stream)<>1 OR
       (SELECT count(*) FROM jsonb_array_elements(scope->'bindings') b
            WHERE b->>'stream'='steam_store')>1
    THEN RAISE EXCEPTION 'Commercial canonical identity unavailable.'; END IF;
    SELECT value INTO canonical FROM jsonb_array_elements(scope->'bindings')
        WHERE value->>'stream'=canonical_stream;
    SELECT value INTO steam FROM jsonb_array_elements(scope->'bindings')
        WHERE value->>'stream'='steam_store';
    purchase:=COALESCE(scope->'purchase_selection'<>'null'::jsonb,false);
    identity_hash:=encode(sha256(gmi.news_binding_canonical(jsonb_build_object(
        'manifest',manifest,'selected_object_sha256',execution->'selected_object_sha256',
        'steam_binding',steam,'metric_scope','steam_game','purchase_option_not_measured',purchase),0)),'hex');
    SELECT value INTO catalog FROM jsonb_array_elements(scope->'bindings')
        WHERE value->>'stream'='itad';
    -- Reuse only the manifest's exact IGDB -> Steam -> verified ITAD game chain.
    -- This never reclassifies the original subject or borrows source permission.
    catalog_game:=COALESCE(
        canonical_stream='igdb' AND canonical->>'method'='canonical_igdb'
        AND canonical->>'game_type' IN('base_game','unknown','remake','remaster','port')
        AND canonical->>'edition'='base_game'
        AND canonical->'evidence_references'=jsonb_build_array('igdb:'||(canonical->>'provider_id'))
        AND COALESCE(scope->'edition_base','null'::jsonb)='null'::jsonb
        AND COALESCE(scope->'steam_edition','null'::jsonb)='null'::jsonb
        AND scope->'requested_streams' ? 'itad'
        AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(scope->'binding_exclusions') b
            WHERE b->>'stream' IN('steam_store','itad'))
        AND steam->>'method'='official_cross_id' AND steam->>'game_type' IN('base_game','unknown')
        AND steam->>'edition'='base_game'
        AND steam->'evidence_references'=jsonb_build_array(
            'igdb:'||(canonical->>'provider_id')||'/steam:'||(steam->>'provider_id'))
        AND catalog->>'method'='official_cross_id' AND catalog->>'game_type'='base_game'
        AND catalog->>'edition'='base_game'
        AND catalog->'evidence_references'=jsonb_build_array(
            'steam:'||(steam->>'provider_id')||'/itad:'||(catalog->>'provider_id')),false);
    IF steam IS NULL THEN omission:='missing_steam_identity';
    ELSIF COALESCE(scope#>'{edition_base,inherited_streams}' ? 'steam_store',false)
        THEN omission:='inherited_base_identity';
    ELSIF COALESCE(scope->'steam_edition'<>'null'::jsonb,false)
        OR canonical->>'edition'='selected_edition' OR canonical->>'game_type'='version'
        THEN omission:='selected_edition_identity';
    ELSIF (canonical->>'game_type' IS NULL OR canonical->>'game_type' NOT IN('base_game','remake','remaster','port'))
        AND NOT catalog_game THEN omission:='non_game_identity';
    ELSIF steam->>'edition' IS DISTINCT FROM 'base_game'
        OR (steam->>'game_type' IS DISTINCT FROM 'base_game' AND NOT catalog_game)
        THEN omission:='unqualified_steam_identity';
    END IF;
    IF omission IS NULL THEN
        permission:=commercial->'permission';
        IF policy->'expires_at'='null'::jsonb THEN
            permission:=permission||jsonb_build_object('expires_at',gmi.news_binding_time(
                least((permission->>'expires_at')::timestamptz,product_deadline)));
        END IF;
        IF steam->>'provider_id' IS NULL OR steam->>'provider_id' !~ '^[1-9][0-9]{0,9}$'
           OR (steam->>'provider_id')::bigint>4294967295
           OR permission->>'collection' IS DISTINCT FROM 'true'
           OR permission->>'storage' IS DISTINCT FROM 'true'
           OR permission->>'model_text' IS DISTINCT FROM 'true'
           OR permission->>'model_metrics' IS DISTINCT FROM 'true'
           OR permission->>'display' IS DISTINCT FROM 'true'
           OR permission->>'export' IS DISTINCT FROM 'true'
           OR (permission->>'expires_at')::timestamptz IS NULL
           OR NOT isfinite((permission->>'expires_at')::timestamptz)
           OR (permission->>'expires_at')::timestamptz<deadline-interval '30 seconds'
           OR (permission->'retention_until'<>'null'::jsonb AND
                (permission->>'retention_until')::timestamptz<=(permission->>'expires_at')::timestamptz)
        THEN RAISE EXCEPTION 'Commercial independent source permission unavailable.'; END IF;
        call:=jsonb_build_object('version','gamalytic-collection-binding-v1',
            'owner_user_id',execution->'owner_user_id','attempt_id',execution->'attempt_id',
            'request_sha256',execution->'request_sha256','parent_execution_sha256',execution_hash,
            'policy_sha256',encode(sha256(gmi.news_binding_canonical(policy,0)),'hex'),
            'operation_id',p_operation,'identity_sha256',identity_hash,
            'request',jsonb_build_object('version',CASE WHEN commercial->>'detail_contract'='gamalytic-detail-v2'
                THEN 'gamalytic-detail-request-v2' ELSE 'gamalytic-detail-request-v1' END,'subject_id','subject-0',
                'steam_app_id',(steam->>'provider_id')::bigint),
            'permission',permission,'supplier_allowance_sha256',commercial->'supplier_allowance_sha256',
            'source_charge',commercial->'source_charge','created_at',gmi.news_binding_time(started),
            'deadline_at',gmi.news_binding_time(deadline-interval '30 seconds'));
    END IF;
    preview:=jsonb_build_object('version','automatic-gamalytic-target-v1',
        'execution_sha256',execution_hash,'command_sha256',command_hash,'identity_sha256',identity_hash,
        'phase',phase,'operation_id',p_operation,'metric_scope','steam_game',
        'purchase_option_not_measured',purchase,'collection',call,'omission',omission);
    RETURN jsonb_build_object('version','gamalytic-phase-binding-v1',
        'owner_user_id',execution->'owner_user_id','attempt_id',execution->'attempt_id',
        'request_sha256',execution->'request_sha256','execution_sha256',execution_hash,
        'policy_sha256',encode(sha256(gmi.news_binding_canonical(policy,0)),'hex'),'preview',preview);
END;
$gamalytic_target_derive$;
"""

BIND = """
CREATE FUNCTION gmi.bind_automatic_gamalytic_target(p_owner uuid,p_attempt uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_target_bind$
DECLARE supplied jsonb; snapshot jsonb; expected jsonb; stamp timestamptz;
BEGIN
    PERFORM gmi.gamalytic_phase_calls_internal(p_content);
    supplied:=convert_from(p_content,'UTF8')::jsonb;
    IF supplied->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR supplied->>'attempt_id' IS DISTINCT FROM p_attempt::text
       OR supplied#>>'{preview,phase,phase}' IS DISTINCT FROM 'commercial_target'
    THEN RAISE EXCEPTION 'Commercial target owner differs.'; END IF;
    snapshot:=gmi.read_automatic_gamalytic_input(p_owner,p_attempt,supplied->>'execution_sha256');
    stamp:=clock_timestamp();
    expected:=gmi.derive_automatic_gamalytic_target(snapshot,(supplied#>>'{preview,operation_id}')::uuid,stamp);
    IF p_content IS DISTINCT FROM gmi.news_binding_canonical(expected,0)
       OR NOT EXISTS(SELECT 1 FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_attempt
            AND session_deadline>=(expected#>>'{preview,phase,deadline_at}')::timestamptz)
    THEN RAISE EXCEPTION 'Commercial target differs from current owned input.'; END IF;
    RETURN gmi.register_gamalytic_phase_internal(p_owner,p_content);
END;
$gamalytic_target_bind$;
"""

RESERVE = """
CREATE FUNCTION gmi.reserve_automatic_gamalytic_target(p_owner uuid,p_attempt uuid,p_content bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_target_reserve$
DECLARE saved bytea; call jsonb;
BEGIN
    saved:=gmi.bind_automatic_gamalytic_target(p_owner,p_attempt,p_content);
    call:=convert_from(saved,'UTF8')::jsonb#>'{preview,collection}';
    IF call='null'::jsonb THEN RETURN NULL; END IF;
    -- One transaction: current owner/fence -> immutable phase -> allowance -> journal.
    -- A quota refusal is a saved source omission, never a new identity or model call.
    RETURN gmi.register_gamalytic_phase_call_internal(p_owner,encode(sha256(saved),'hex'),
        gmi.news_binding_canonical(call,0));
END;
$gamalytic_target_reserve$;
"""

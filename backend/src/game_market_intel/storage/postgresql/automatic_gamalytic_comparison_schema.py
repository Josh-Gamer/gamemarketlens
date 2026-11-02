"""Inactive independent commercial inventory from authenticated saved B custody.

The caller must obtain the snapshot under current owner/worker/session/fee and
phase guards, then compare canonical bytes before registration or dispatch.
This pure derivation confers no execution permission and changes no rows.
Operation UUIDs are opaque correlation keys, later pinned by immutable phase
registration; every supplier, scope, permission, clock and count is derived.
"""

from game_market_intel.sources.igdb_language_profile import (
    LANGUAGE_FIELDS,
    PLAY_STRUCTURE_FIELDS,
)
from game_market_intel.sources.igdb_news_identity import NEWS_IDENTITY_FIELDS

# Fixed, reviewed SQL; only a code-owned query field constant is substituted.
# ruff: noqa: E501
SIGNATURE = "derive_automatic_gamalytic_comparisons(jsonb,jsonb,uuid,jsonb,timestamp with time zone)"
DERIVE = (
    """
CREATE FUNCTION gmi.derive_automatic_gamalytic_comparisons(
    p_input jsonb,p_checkpoint jsonb,p_operation uuid,p_operations jsonb,p_now timestamptz)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_comparisons_derive$
DECLARE execution jsonb; policy jsonb; commercial jsonb; target jsonb; candidate jsonb;
    original jsonb; saved jsonb; bundle jsonb; receipt jsonb; completed jsonb; phase jsonb;
    permission jsonb; profiles jsonb; row_value jsonb; profile jsonb; disposition jsonb;
    identities jsonb:='[]'; subjects jsonb:='[]'; used_operations jsonb:='{}';
    calls jsonb; plan jsonb; rows jsonb; request_hash text; query_text text; stage text;
    call jsonb; preview jsonb; number text; reason text; operation uuid;
    execution_hash text; target_hash text; candidate_hash text; bundle_hash text;
    started timestamptz; deadline timestamptz; product_deadline timestamptz;
    maximum integer; used integer:=0; pass integer; position integer;
BEGIN
    IF p_input IS NULL OR jsonb_typeof(p_input) IS DISTINCT FROM 'object'
       OR octet_length(p_input::text)>5000000 OR p_checkpoint IS NULL
       OR octet_length(p_checkpoint::text)>16384 OR p_now IS NULL OR NOT isfinite(p_now)
       OR p_operation IS NULL OR p_operation='00000000-0000-0000-0000-000000000000'::uuid
       OR jsonb_typeof(p_operations) IS DISTINCT FROM 'object'
       OR octet_length(p_operations::text)>512
    THEN RAISE EXCEPTION 'Commercial comparison context unavailable.'; END IF;
    execution:=convert_from(decode(p_input->>'execution','hex'),'UTF8')::jsonb;
    target:=convert_from(decode(p_input->>'target','hex'),'UTF8')::jsonb;
    candidate:=convert_from(decode(p_input->>'candidate','hex'),'UTF8')::jsonb;
    original:=convert_from(decode(p_input->>'original','hex'),'UTF8')::jsonb;
    bundle:=convert_from(decode(p_input->>'bundle','hex'),'UTF8')::jsonb;
    execution_hash:=encode(sha256(decode(p_input->>'execution','hex')),'hex');
    target_hash:=encode(sha256(decode(p_input->>'target','hex')),'hex');
    candidate_hash:=encode(sha256(decode(p_input->>'candidate','hex')),'hex');
    bundle_hash:=encode(sha256(decode(p_input->>'bundle','hex')),'hex');
    saved:=p_input#>'{attempt,original}'; receipt:=p_input->'collection';
    policy:=execution->'policy'; commercial:=policy->'gamalytic'; phase:=p_checkpoint->'current';
    started:=(phase->>'started_at')::timestamptz; deadline:=(phase->>'deadline_at')::timestamptz;
    product_deadline:=(p_checkpoint->>'execution_deadline')::timestamptz;
    maximum:=(commercial->>'maximum_comparison_details')::integer;
    IF execution->>'version' IS DISTINCT FROM 'automatic-research-plan-v6'
       OR policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v8'
       OR COALESCE(commercial->>'detail_contract','') NOT IN('gamalytic-detail-v1','gamalytic-detail-v2')
       OR commercial->>'source_charge' IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
       OR maximum IS NULL OR maximum NOT BETWEEN 1 AND 5
       OR p_checkpoint->>'version' IS DISTINCT FROM 'product-job-checkpoint-v2'
       OR p_checkpoint->>'plan_sha256' IS DISTINCT FROM execution_hash
       OR p_checkpoint->'owner_user_id' IS DISTINCT FROM execution->'owner_user_id'
       OR p_checkpoint->'request_id' IS DISTINCT FROM execution->'attempt_id'
       OR p_checkpoint->'request_sha256' IS DISTINCT FROM execution->'request_sha256'
       OR phase->>'phase' IS DISTINCT FROM 'commercial_comparisons'
       OR started IS NULL OR deadline IS NULL OR product_deadline IS NULL
       OR NOT isfinite(started) OR NOT isfinite(deadline) OR NOT isfinite(product_deadline)
       OR started>p_now OR deadline<=p_now OR deadline>product_deadline
       OR deadline-started<>make_interval(secs=>120*maximum+30)
       OR p_input#>'{attempt,result}' IS DISTINCT FROM 'null'::jsonb
       OR p_input#>'{attempt,closed_at}' IS DISTINCT FROM 'null'::jsonb
       OR p_input#>>'{attempt,execution_budget,plan_sha256}' IS DISTINCT FROM execution_hash
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_input#>'{attempt,stages}') s
            WHERE s->>'state' IS DISTINCT FROM CASE WHEN s->>'stage' IN('extraction','synthesis')
                THEN 'settled' ELSE 'planned' END)
       OR jsonb_typeof(target->'plan') IS DISTINCT FROM 'object'
       OR jsonb_typeof(candidate->'plan') IS DISTINCT FROM 'object'
       OR jsonb_typeof(bundle) IS DISTINCT FROM 'object'
       OR jsonb_typeof(receipt) IS DISTINCT FROM 'object'
       OR jsonb_typeof(p_input->'prior_receipts') IS DISTINCT FROM 'array'
       OR target->>'execution_sha256' IS DISTINCT FROM execution_hash
       OR candidate->>'execution_sha256' IS DISTINCT FROM execution_hash
       OR candidate->>'parent_sha256' IS DISTINCT FROM target_hash
       OR target->>'original_report_id' IS DISTINCT FROM saved->>'report_id'
       OR candidate->>'original_report_id' IS DISTINCT FROM saved->>'report_id'
       OR target->>'original_sha256' IS DISTINCT FROM saved->>'content_sha256'
       OR candidate->>'original_sha256' IS DISTINCT FROM saved->>'content_sha256'
       OR saved->>'content_sha256' IS DISTINCT FROM encode(sha256(decode(p_input->>'original','hex')),'hex')
       OR receipt->'owner_user_id' IS DISTINCT FROM execution->'owner_user_id'
       OR receipt->'run_id' IS DISTINCT FROM p_input->'run_id'
       OR receipt->>'report_id' IS DISTINCT FROM saved->>'report_id'
       OR receipt->>'state' IS DISTINCT FROM 'collected'
       OR receipt->>'binding_sha256' IS DISTINCT FROM candidate_hash
       OR receipt->>'bundle_sha256' IS DISTINCT FROM bundle_hash
       OR receipt->'plan' IS DISTINCT FROM candidate->'plan'
       OR receipt->'automatic_budget' IS DISTINCT FROM p_input#>'{attempt,execution_budget}'
       OR bundle->>'schema_version' IS DISTINCT FROM (CASE WHEN
            policy->'language_profile'='"igdb-language-profile-request-v2"'::jsonb
            THEN 'strategy_evidence_v7' WHEN
            policy->'language_profile'='"igdb-language-profile-request-v1"'::jsonb
            THEN 'strategy_evidence_v6' ELSE 'strategy_evidence_v3' END)
       OR bundle#>>'{base,scope,subjects,0,original_report_id}' IS DISTINCT FROM saved->>'report_id'
       OR bundle#>>'{base,scope,subjects,0,original_sha256}' IS DISTINCT FROM saved->>'content_sha256'
       OR jsonb_array_length(bundle#>'{base,scope,subjects}')<>1
       OR bundle->'discovery' IS DISTINCT FROM (CASE WHEN p_input->'discovery'='null'::jsonb
            THEN 'null'::jsonb ELSE convert_from(decode(p_input->>'discovery','hex'),'UTF8')::jsonb END)
    THEN RAISE EXCEPTION 'Commercial comparison custody differs.'; END IF;
    SELECT value INTO completed FROM jsonb_array_elements(p_checkpoint->'completed')
        WHERE value->>'phase'='competition_collection';
    IF completed IS NULL OR completed#>>'{reference,kind}' IS DISTINCT FROM 'collection'
       OR completed#>'{reference,operation_id}' IS DISTINCT FROM receipt->'run_id'
       OR completed#>>'{reference,content_sha256}' IS DISTINCT FROM bundle_hash
       OR (receipt->>'created_at')::timestamptz<(completed->>'started_at')::timestamptz
       OR (receipt->>'created_at')::timestamptz<(saved->>'bound_at')::timestamptz
       OR (receipt->>'deadline_at')::timestamptz>(completed->>'deadline_at')::timestamptz
       OR (receipt->>'closed_at')::timestamptz IS NULL
       OR (receipt->>'closed_at')::timestamptz>(completed->>'completed_at')::timestamptz
       OR (completed->>'completed_at')::timestamptz>started
       OR (receipt->>'updated_at')::timestamptz>p_now
       OR (bundle->>'collected_at')::timestamptz NOT BETWEEN
            (receipt->>'created_at')::timestamptz AND (receipt->>'closed_at')::timestamptz
    THEN RAISE EXCEPTION 'Commercial comparison completed handoff differs.'; END IF;
    -- Calls are computed from the saved plan, not assumed to be stored JSON properties.
    FOR pass IN 0..1 LOOP
        plan:=CASE WHEN pass=0 THEN target->'plan' ELSE candidate->'plan' END;
        rows:=CASE WHEN pass=0 THEN p_input->'prior_receipts' ELSE receipt->'collection_receipts' END;
        calls:='[]';
        IF plan->>'version' IS DISTINCT FROM (CASE WHEN
            policy->'language_profile'='"igdb-language-profile-request-v2"'::jsonb
            THEN 'strategic-competition-plan-v9' WHEN
            policy->'language_profile'='"igdb-language-profile-request-v1"'::jsonb
            THEN 'strategic-competition-plan-v8' ELSE 'strategic-competition-plan-v7' END)
           OR jsonb_typeof(rows) IS DISTINCT FROM 'array' OR jsonb_array_length(rows)>30
        THEN RAISE EXCEPTION 'Commercial comparison query inventory unavailable.'; END IF;
        FOR profile IN SELECT value FROM jsonb_array_elements(plan->'profiles') LOOP
            number:=profile->>'igdb_id';
            query_text:='where id = '||number||CASE WHEN
                plan->>'version'='strategic-competition-plan-v9'
                THEN E';\nfields __PLAY_FIELDS__;\nlimit 1;'
                WHEN plan->>'version'='strategic-competition-plan-v8'
                THEN E';\nfields __LANGUAGE_FIELDS__;\nlimit 1;'
                ELSE E';\nfields __NEWS_FIELDS__;\nlimit 1;' END;
            request_hash:=encode(sha256(gmi.news_binding_canonical(
                jsonb_build_object('use',profile,'query',query_text),0)),'hex');
            FOREACH stage IN ARRAY ARRAY['token','validate','games','revoke'] LOOP
                calls:=calls||jsonb_build_array(jsonb_build_object('call_id','igdb-'||number||'-'||stage,
                    'stage',stage,'request_sha256',request_hash,'response_bytes',
                    CASE stage WHEN 'games' THEN 524288 WHEN 'revoke' THEN 1024 ELSE 8192 END,
                    'timeout_seconds',CASE stage WHEN 'games' THEN 8 WHEN 'validate' THEN 3 ELSE 4 END));
            END LOOP;
        END LOOP;
        FOR row_value,position IN SELECT value,ordinality::integer-1
            FROM jsonb_array_elements(plan->'histories') WITH ORDINALITY LOOP
            calls:=calls||jsonb_build_array(jsonb_build_object('call_id','history-'||position,
                'stage','history','request_sha256',encode(sha256(gmi.news_binding_canonical(row_value->'request',0)),'hex'),
                'response_bytes',1048576,'timeout_seconds',8));
        END LOOP;
        IF calls IS DISTINCT FROM (SELECT COALESCE(jsonb_agg(value->'call' ORDER BY ordinality),'[]'::jsonb)
                FROM jsonb_array_elements(rows) WITH ORDINALITY)
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(rows) r WHERE
                CASE WHEN r#>>'{call,stage}'='history' THEN
                    COALESCE(r->>'state','') NOT IN('reserved','settled','released','transport_timeout','transport_failure')
                    OR (pass=1 AND r->>'state'='reserved')
                ELSE COALESCE(r->>'state','') NOT IN('settled','released') END)
           OR (pass=0 AND EXISTS(SELECT 1 FROM jsonb_array_elements(rows) r
                WHERE r#>>'{call,stage}'='history' AND r->>'state'<>'reserved'))
        THEN RAISE EXCEPTION 'Commercial comparison query journal differs.'; END IF;
    END LOOP;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_input->'prior_receipts') prior
        WHERE prior#>>'{call,stage}'<>'history' AND NOT EXISTS(
            SELECT 1 FROM jsonb_array_elements(receipt->'collection_receipts') r WHERE r=prior))
    THEN RAISE EXCEPTION 'Commercial comparison changed prior custody.'; END IF;
    PERFORM gmi.validate_competition_news_identities(candidate->'plan',bundle);
    profiles:=bundle->'profiles'||CASE WHEN bundle->'discovery'='null'::jsonb
        THEN '[]'::jsonb ELSE jsonb_build_array(bundle->'discovery') END;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(profiles) p
        WHERE (p#>>'{content,retrieved_at}')::timestamptz>p_now
            OR (p#>>'{use,retention_until}')::timestamptz<=p_now
            OR p->>'content_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(
                (p->'content')||jsonb_build_object(
                    'retrieved_at',replace(gmi.news_binding_time((p#>>'{content,retrieved_at}')::timestamptz),'Z','+00:00'),
                    'provider_updated_at',CASE WHEN p#>>'{content,provider_updated_at}' IS NULL THEN NULL ELSE
                        replace(gmi.news_binding_time((p#>>'{content,provider_updated_at}')::timestamptz),'Z','+00:00') END),0)),'hex'))
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(bundle->'histories') h
            WHERE (h#>>'{snapshot,retrieved_at}')::timestamptz>p_now
                OR (h#>>'{snapshot,use,retention_until}')::timestamptz<=p_now)
    THEN RAISE EXCEPTION 'Commercial comparison retained input unavailable.'; END IF;
    FOR row_value IN SELECT value FROM jsonb_array_elements(bundle->'news_identities') LOOP
        number:=row_value#>>'{content,igdb_id}';
        IF EXISTS(SELECT 1 FROM jsonb_array_elements(target#>'{plan,profiles}') p
            WHERE p->>'igdb_id'=number) THEN CONTINUE; END IF;
        IF NOT EXISTS(SELECT 1 FROM jsonb_array_elements(candidate#>'{plan,profiles}') p
                WHERE p=row_value#>'{profile,use}')
           OR (row_value#>>'{profile,content,retrieved_at}')::timestamptz<(execution->>'created_at')::timestamptz
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(receipt->'collection_receipts') r
                WHERE r#>>'{call,call_id}' LIKE 'igdb-'||number||'-%' AND
                    (r->>'state'<>'settled' OR r#>>'{observation,status_code}' IS DISTINCT FROM '200'
                        OR r#>>'{observation,body_complete}' IS DISTINCT FROM 'true'))
        THEN RAISE EXCEPTION 'Commercial comparison identity lacks successful custody.'; END IF;
        identities:=identities||jsonb_build_array(gmi.news_binding_identity(row_value,bundle->'discovery',p_now));
    END LOOP;
    permission:=commercial->'permission';
    IF policy->'expires_at'='null'::jsonb THEN
        permission:=permission||jsonb_build_object('expires_at',
            gmi.news_binding_time(least((permission->>'expires_at')::timestamptz,product_deadline)));
    END IF;
    FOR profile IN SELECT value FROM jsonb_array_elements(candidate#>'{plan,profiles}') LOOP
        number:=profile->>'igdb_id';
        IF EXISTS(SELECT 1 FROM jsonb_array_elements(target#>'{plan,profiles}') t
            WHERE t->>'igdb_id'=number) THEN CONTINUE; END IF;
        SELECT value INTO disposition FROM jsonb_array_elements(identities) i WHERE i->>'igdb_id'=number;
        reason:=NULL; call:='null';
        IF disposition IS NULL OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(bundle->'profiles') p
            WHERE p#>>'{content,profile,source_game_id}'=number) THEN reason:='profile_unavailable';
        ELSIF disposition->>'qualified'<>'true' THEN reason:='unqualified_comparison';
        ELSIF disposition->>'reason'<>'verified_direct_identity' THEN reason:=disposition->>'reason';
        ELSIF (SELECT count(*) FROM jsonb_array_elements(identities) i WHERE i->'app_id'=disposition->'app_id')>1
            OR EXISTS(SELECT 1 FROM jsonb_array_elements(original#>'{descriptor,scope,bindings}') b
                WHERE b->>'stream'='steam_store' AND b->>'provider_id'=disposition->>'app_id')
            THEN reason:='duplicate_steam_identity';
        ELSIF used>=maximum THEN reason:='commercial_subject_limit';
        END IF;
        IF reason IS NULL THEN
            operation:=(p_operations->>('igdb-'||number))::uuid;
            IF operation IS NULL OR operation='00000000-0000-0000-0000-000000000000'::uuid
               OR permission->>'collection' IS DISTINCT FROM 'true' OR permission->>'storage' IS DISTINCT FROM 'true'
               OR permission->>'model_text' IS DISTINCT FROM 'true' OR permission->>'model_metrics' IS DISTINCT FROM 'true'
               OR permission->>'display' IS DISTINCT FROM 'true' OR permission->>'export' IS DISTINCT FROM 'true'
               OR (permission->>'expires_at')::timestamptz IS NULL
               OR NOT isfinite((permission->>'expires_at')::timestamptz)
               OR (permission->>'expires_at')::timestamptz<deadline-interval '30 seconds'
               OR (permission->>'retention_until')::timestamptz<=(permission->>'expires_at')::timestamptz
            THEN RAISE EXCEPTION 'Commercial comparison independent permission unavailable.'; END IF;
            used_operations:=used_operations||jsonb_build_object('igdb-'||number,operation);
            call:=jsonb_build_object('version','gamalytic-collection-binding-v1',
                'owner_user_id',execution->'owner_user_id','attempt_id',execution->'attempt_id',
                'request_sha256',execution->'request_sha256','parent_execution_sha256',execution_hash,
                'policy_sha256',encode(sha256(gmi.news_binding_canonical(policy,0)),'hex'),
                'operation_id',operation,'identity_sha256',disposition->'hash',
                'request',jsonb_build_object('version',CASE WHEN commercial->>'detail_contract'='gamalytic-detail-v2'
                    THEN 'gamalytic-detail-request-v2' ELSE 'gamalytic-detail-request-v1' END,'subject_id','igdb-'||number,
                    'steam_app_id',disposition->'app_id'),
                'permission',permission,'supplier_allowance_sha256',commercial->'supplier_allowance_sha256',
                'source_charge',commercial->'source_charge','created_at',gmi.news_binding_time(started),
                'deadline_at',gmi.news_binding_time(deadline-interval '30 seconds'));
            used:=used+1;
        END IF;
        subjects:=subjects||jsonb_build_array(jsonb_build_object('igdb_id',number::integer,
            'identity_sha256',disposition->'hash','collection',call,'omission',reason));
    END LOOP;
    IF used_operations IS DISTINCT FROM p_operations OR
       EXISTS(SELECT 1 FROM jsonb_each(used_operations) GROUP BY value HAVING count(*)>1)
       OR (bundle->'discovery'='null'::jsonb AND subjects<>'[]'::jsonb)
    THEN RAISE EXCEPTION 'Commercial comparison operation inventory differs.'; END IF;
    preview:=jsonb_build_object('version','automatic-gamalytic-comparisons-v1',
        'execution_sha256',execution_hash,'original_sha256',saved->'content_sha256',
        'collection_binding_sha256',candidate_hash,'collection_run_id',receipt->'run_id','bundle_sha256',bundle_hash,
        'phase',phase,'operation_id',p_operation,'maximum_calls',maximum,'subjects',subjects,
        'discovery_unavailable',bundle->'discovery'='null'::jsonb);
    RETURN jsonb_build_object('version','gamalytic-phase-binding-v1',
        'owner_user_id',execution->'owner_user_id','attempt_id',execution->'attempt_id',
        'request_sha256',execution->'request_sha256','execution_sha256',execution_hash,
        'policy_sha256',encode(sha256(gmi.news_binding_canonical(policy,0)),'hex'),'preview',preview);
END;
$gamalytic_comparisons_derive$;
""".replace("__NEWS_FIELDS__", NEWS_IDENTITY_FIELDS)
    .replace("__LANGUAGE_FIELDS__", LANGUAGE_FIELDS)
    .replace("__PLAY_FIELDS__", PLAY_STRUCTURE_FIELDS)
)

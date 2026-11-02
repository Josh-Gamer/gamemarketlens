"""Independent webpage model-input recapture from retained source custody.

Inactive internal helper only. It grants no model/fee permit: the mixed admission
caller must also verify current execution, policy, checkpoint, expected source
inventory and Steam custody. No installer or runtime grant imports this module.
"""

# Fixed SQL; source text remains data and is never evaluated.
# ruff: noqa: E501
SIGNATURE = "read_official_web_event_input_internal(uuid,uuid)"
READ = """
CREATE FUNCTION gmi.read_official_web_event_input_internal(p_owner uuid,p_attempt uuid)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_event_input$
DECLARE attempt gmi.daily_product_attempts%ROWTYPE;
    row gmi.official_web_collection_records%ROWTYPE;
    v jsonb; b jsonb; snapshot jsonb; request jsonb; initial jsonb;
    search jsonb; page jsonb; candidate jsonb; grant_value jsonb; permission jsonb;
    records jsonb:='[]'::jsonb; seals jsonb:='[]'::jsonb; value jsonb; seal text;
    stamp timestamptz; retained_until timestamptz; page_index integer; length_value integer;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Web event owner unavailable.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    IF attempt.attempt_id IS NULL
       OR gmi.product_job_official_web_calls_ready(attempt.state) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web event source accounting unavailable.'; END IF;
    stamp:=clock_timestamp();
    SELECT record INTO search FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt
            AND record#>>'{binding,request,version}'='official-web-search-v1';
    FOR row IN SELECT * FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt ORDER BY operation_id LOOP
        v:=row.record; b:=v->'binding'; snapshot:=v->'snapshot'; request:=b->'request';
        PERFORM gmi.validate_official_web_journal_internal(v);
        IF row.content IS DISTINCT FROM gmi.news_binding_canonical(v,0)
           OR row.binding_sha256 IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(b,0)),'hex')
           OR b->>'owner_user_id' IS DISTINCT FROM p_owner::text
           OR b->>'attempt_id' IS DISTINCT FROM p_attempt::text
           OR (v->>'updated_at')::timestamptz>stamp
           OR (SELECT count(*) FROM gmi.official_web_collection_events
                WHERE owner_user_id=p_owner AND operation_id=row.operation_id)<>row.revision
           OR NOT EXISTS(SELECT 1 FROM gmi.official_web_collection_events
                WHERE owner_user_id=p_owner AND operation_id=row.operation_id AND revision=row.revision
                    AND record_sha256=encode(sha256(row.content),'hex'))
           OR EXISTS(SELECT 1 FROM (
                SELECT revision,previous_sha256,row_number() OVER(ORDER BY revision) AS ordinal,
                    lag(record_sha256) OVER(ORDER BY revision) AS previous
                FROM gmi.official_web_collection_events
                WHERE owner_user_id=p_owner AND operation_id=row.operation_id) e
                WHERE revision<>ordinal OR previous_sha256 IS DISTINCT FROM previous)
        THEN RAISE EXCEPTION 'Web event journal seal differs.'; END IF;
        initial:=jsonb_build_object('version',v->'version',
            'binding',b,'revision',1,'state','reserved','updated_at',b->'created_at',
            'dispatched_at',NULL,'completed_at',NULL,'observation',NULL,'snapshot',NULL,
            'failure',NULL,'release_reason',NULL,'money',NULL,'credits',NULL);
        IF NOT EXISTS(SELECT 1 FROM gmi.official_web_collection_events
            WHERE owner_user_id=p_owner AND operation_id=row.operation_id AND revision=1
                AND action='register' AND previous_sha256 IS NULL
                AND record_sha256=encode(sha256(gmi.news_binding_canonical(initial,0)),'hex'))
        THEN RAISE EXCEPTION 'Web event registered binding differs.'; END IF;
        IF snapshot='null'::jsonb THEN
            seal:=encode(sha256(gmi.news_binding_canonical(jsonb_build_array(
                row.binding_sha256,v->'state',
                replace(gmi.news_binding_time((v->>'completed_at')::timestamptz),'Z','+00:00'),
                v->'failure',v->'release_reason'),0)),'hex');
        ELSE
            seal:=encode(sha256(gmi.news_binding_canonical(jsonb_build_array(row.binding_sha256,snapshot),0)),'hex');
        END IF;
        seals:=seals||jsonb_build_array(seal);
        IF request->>'version'<>'official-web-extract-v1' OR snapshot='null'::jsonb THEN
            CONTINUE;
        END IF;
        IF search IS NULL OR search->>'state' IS DISTINCT FROM 'finished'
           OR search->'snapshot'='null'::jsonb
           OR request->'search' IS DISTINCT FROM search#>'{binding,request}'
           OR request->'search_response_sha256' IS DISTINCT FROM search#>'{snapshot,response_sha256}'
           OR request->'pages' IS DISTINCT FROM
                (SELECT jsonb_agg(c ORDER BY ord) FROM jsonb_array_elements(search#>'{snapshot,candidates}')
                    WITH ORDINALITY s(c,ord) WHERE ord<=3)
           OR jsonb_typeof(snapshot->'pages') IS DISTINCT FROM 'array'
           OR jsonb_array_length(snapshot->'pages') NOT BETWEEN 1 AND 3
           OR jsonb_array_length(snapshot->'pages')<>jsonb_array_length(request->'pages')
           OR jsonb_typeof(b->'page_permissions') IS DISTINCT FROM 'array'
           OR jsonb_array_length(b->'page_permissions')<>jsonb_array_length(request->'pages')
           OR COALESCE(snapshot->>'response_sha256','') !~ '^[0-9a-f]{64}$'
        THEN RAISE EXCEPTION 'Web event saved search or page inventory differs.'; END IF;
        page_index:=0;
        FOR page IN SELECT p FROM jsonb_array_elements(snapshot->'pages') p LOOP
            candidate:=request->'pages'->page_index;
            grant_value:=b->'page_permissions'->page_index;
            permission:=grant_value->'permission';
            IF (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(page) key)
                IS DISTINCT FROM ARRAY['candidate','capture_extent','excerpt','excerpt_sha256',
                    'locally_truncated','published_at','publisher_authorship','received_characters',
                    'received_content_sha256','status','subject_relevance']
               OR page->'candidate' IS DISTINCT FROM candidate
               OR grant_value->'url' IS DISTINCT FROM candidate->'url'
               OR permission->'storage' IS DISTINCT FROM 'true'::jsonb
               OR permission->'synthetic' IS DISTINCT FROM b#>'{supplier_quote,synthetic}'
               OR jsonb_typeof(permission->'model_text') IS DISTINCT FROM 'boolean'
               OR jsonb_typeof(permission->'display') IS DISTINCT FROM 'boolean'
               OR jsonb_typeof(permission->'export') IS DISTINCT FROM 'boolean'
               OR char_length(COALESCE(permission->>'authorization_reference','')) NOT BETWEEN 1 AND 160
               OR NOT permission ? 'retention_until'
               OR page->>'capture_extent' IS DISTINCT FROM 'provider_extracted_excerpt'
               OR page->>'subject_relevance' IS DISTINCT FROM 'unreviewed'
               OR page->>'publisher_authorship' IS DISTINCT FROM 'unverified'
               OR page->'published_at' IS DISTINCT FROM 'null'::jsonb
               OR COALESCE(page->>'status','') NOT IN('extracted','not_returned','provider_failed','invalid_content','conflicting_response')
            THEN RAISE EXCEPTION 'Web event page custody differs.'; END IF;
            IF page->>'status'<>'extracted' THEN
                IF page->'excerpt' IS DISTINCT FROM 'null'::jsonb
                   OR page->'excerpt_sha256' IS DISTINCT FROM 'null'::jsonb
                   OR page->'received_content_sha256' IS DISTINCT FROM 'null'::jsonb
                   OR page->'received_characters' IS DISTINCT FROM 'null'::jsonb
                   OR page->'locally_truncated' IS DISTINCT FROM 'false'::jsonb
                THEN RAISE EXCEPTION 'Web failed page contains invented evidence.'; END IF;
                page_index:=page_index+1;
                CONTINUE;
            END IF;
            length_value:=char_length(page->>'excerpt');
            retained_until:=(permission->>'retention_until')::timestamptz;
            IF jsonb_typeof(page->'excerpt') IS DISTINCT FROM 'string'
               OR length_value NOT BETWEEN 1 AND 4000
               OR btrim(page->>'excerpt',(SELECT string_agg(chr(code),'') FROM unnest(
                    ARRAY[9,10,11,12,13,28,29,30,31,32,133,160,5760,8192,8193,8194,8195,8196,
                        8197,8198,8199,8200,8201,8202,8232,8233,8239,8287,12288]) w(code)))=''
               OR (page->>'excerpt') COLLATE "C" ~ ('['||chr(1)||'-'||chr(8)||chr(11)||chr(12)||
                    chr(14)||'-'||chr(31)||chr(127)||'-'||chr(159)||']')
               OR page->>'excerpt_sha256' IS DISTINCT FROM encode(sha256(convert_to(page->>'excerpt','UTF8')),'hex')
               OR COALESCE(page->>'received_content_sha256','') !~ '^[0-9a-f]{64}$'
               OR jsonb_typeof(page->'received_characters') IS DISTINCT FROM 'number'
               OR (page->>'received_characters')::integer NOT BETWEEN 1 AND 65536
               OR length_value<>least((page->>'received_characters')::integer,4000)
               OR page->'locally_truncated' IS DISTINCT FROM to_jsonb((page->>'received_characters')::integer>length_value)
               OR (page->'locally_truncated'='false'::jsonb
                    AND page->'received_content_sha256' IS DISTINCT FROM page->'excerpt_sha256')
               OR (retained_until IS NOT NULL AND (NOT isfinite(retained_until) OR retained_until<=stamp))
            THEN RAISE EXCEPTION 'Web event retained excerpt differs.'; END IF;
            IF permission->'model_text'='true'::jsonb THEN
                value:=jsonb_build_object('version','retained-official-web-excerpt-v1',
                    'request',request,'page',page,
                    'use',jsonb_build_object('version','official-web-excerpt-use-v1',
                        'owner_user_id',p_owner,'product_request_id',p_attempt,
                        'request_sha256',encode(sha256(gmi.news_binding_canonical(request,0)),'hex'),
                        'binding_sha256',row.binding_sha256,'collection_sha256',seal,
                        'page_sha256',encode(sha256(gmi.news_binding_canonical(page,0)),'hex'),
                        'authorization_reference',permission->'authorization_reference',
                        'storage',true,'model_text',true,'display',permission->'display','export',permission->'export',
                        'synthetic',permission->'synthetic','retention_until',permission->'retention_until',
                        'custody',CASE WHEN retained_until IS NULL THEN 'report_manual_deletion' ELSE 'external_deadline' END),
                    'retrieved_at',snapshot->'retrieved_at','response_sha256',snapshot->'response_sha256',
                    'response_bytes',snapshot->'response_bytes','capture_extent','provider_extracted_excerpt');
                records:=records||jsonb_build_array(value);
            END IF;
            page_index:=page_index+1;
        END LOOP;
    END LOOP;
    IF jsonb_array_length(seals)>2 OR jsonb_array_length(records)>3
       OR (SELECT count(DISTINCT r#>>'{page,candidate,url}') FROM jsonb_array_elements(records) r)<>jsonb_array_length(records)
    THEN RAISE EXCEPTION 'Web event bounded inventory differs.'; END IF;
    SELECT COALESCE(jsonb_agg(r ORDER BY encode(sha256(gmi.news_binding_canonical(r,0)),'hex')),'[]'::jsonb)
        INTO records FROM jsonb_array_elements(records) r;
    SELECT COALESCE(jsonb_agg(s ORDER BY s),'[]'::jsonb) INTO seals FROM jsonb_array_elements(seals) s;
    RETURN gmi.news_binding_canonical(jsonb_build_object('records',records,'collection_sha256',seals),0);
END;
$web_event_input$;
"""

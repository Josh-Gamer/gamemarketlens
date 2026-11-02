"""Mixed C input recapture under the existing current model-phase authority.

No queue claim, fee reservation or provider call occurs here. The caller still
owns execution locks; running input is available only with an existing bound
model operation. Empty aggregate evidence cannot start the two model stages.
"""

# Fixed SQL; all source text is data.
# ruff: noqa: E501
SIGNATURE = "read_event_model_input_internal(uuid,uuid,integer)"
READ = """
CREATE FUNCTION gmi.read_event_model_input_internal(p_owner uuid,p_attempt uuid,p_seconds integer)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $event_model_input$
DECLARE job gmi.product_jobs%ROWTYPE; execution gmi.automatic_research_plans%ROWTYPE;
    journal gmi.news_collection_runs%ROWTYPE; attempt gmi.daily_product_attempts%ROWTYPE;
    row gmi.official_web_collection_records%ROWTYPE;
    checkpoint jsonb; input jsonb; policy jsonb; web jsonb; discovery jsonb; search jsonb;
    b jsonb; expected jsonb; request jsonb; provider jsonb; page_grant jsonb; permissions jsonb;
    steam jsonb; pages jsonb; records jsonb; scope jsonb; journal_value jsonb;
    stamp timestamptz; started timestamptz; deadline timestamptz; source_deadline timestamptz;
    search_count integer; extract_count integer; need_extract boolean;
BEGIN
    IF p_owner IS NULL OR p_attempt IS NULL OR p_seconds IS NULL OR p_seconds NOT IN(0,300,630)
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.require_product_job_model_phase(p_owner,p_attempt,'news') IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Mixed event model authority unavailable.'; END IF;
    -- The Steam reader repeats the current known/running binding guard. Running
    -- requires the original model operation, session, fee and stage sequence.
    steam:=convert_from(gmi.read_event_steam_input_internal(p_owner,p_attempt,p_seconds=0),'UTF8')::jsonb;
    SELECT * INTO job FROM gmi.product_jobs WHERE owner_user_id=p_owner AND request_id=p_attempt;
    SELECT * INTO execution FROM gmi.automatic_research_plans WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT * INTO journal FROM gmi.news_collection_runs WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT * INTO attempt FROM gmi.daily_product_attempts WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    stamp:=clock_timestamp();
    IF job.request_id IS NULL OR execution.attempt_id IS NULL OR journal.run_id IS NULL OR attempt.attempt_id IS NULL
       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v7'
       OR execution.plan#>>'{policy,version}' IS DISTINCT FROM 'uniform-research-policy-v9'
       OR execution.plan IS DISTINCT FROM convert_from(execution.content,'UTF8')::jsonb
       OR execution.sha256 IS DISTINCT FROM encode(sha256(execution.content),'hex')
       OR execution.request_sha256 IS DISTINCT FROM job.request_sha256
       OR journal.request_sha256 IS DISTINCT FROM job.request_sha256
       OR journal.execution_sha256 IS DISTINCT FROM execution.sha256
       OR attempt.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v6'
       OR job.execution_checkpoint_sha256 IS DISTINCT FROM encode(sha256(job.execution_checkpoint_content),'hex')
    THEN RAISE EXCEPTION 'Mixed event parent custody differs.'; END IF;
    checkpoint:=gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content);
    -- The typed reference supplies null for an absent optional operation_id.
    -- Normalize the hash input only, after checking the original stored bytes;
    -- preserve any bound ID and every other reference field.
    checkpoint:=checkpoint||jsonb_build_object('completed',(
        SELECT COALESCE(jsonb_agg(item||jsonb_build_object('reference',
            (item->'reference')||jsonb_build_object('operation_id',item#>'{reference,operation_id}'))
            ORDER BY ord),'[]'::jsonb)
        FROM jsonb_array_elements(checkpoint->'completed') WITH ORDINALITY completed(item,ord)));
    started:=(checkpoint#>>'{current,started_at}')::timestamptz;
    deadline:=(checkpoint#>>'{current,deadline_at}')::timestamptz;
    IF checkpoint->>'version' IS DISTINCT FROM 'product-job-checkpoint-v3'
       OR checkpoint#>>'{current,phase}' IS DISTINCT FROM 'news'
       OR started IS NULL OR deadline IS NULL OR NOT isfinite(started) OR NOT isfinite(deadline)
       OR started>stamp OR deadline<=stamp OR deadline<stamp+make_interval(secs=>p_seconds)
       OR journal.created_at IS DISTINCT FROM started
    THEN RAISE EXCEPTION 'Mixed event original phase budget unavailable.'; END IF;
    input:=gmi.read_automatic_news_input(p_owner,p_attempt,execution.sha256);
    IF input->>'execution' IS DISTINCT FROM encode(execution.content,'hex')
       OR input->'attempt' IS DISTINCT FROM attempt.state
    THEN RAISE EXCEPTION 'Mixed event captured custody differs.'; END IF;
    policy:=execution.plan->'policy'; web:=policy->'official_web';
    IF jsonb_typeof(web) IS DISTINCT FROM 'object' OR jsonb_typeof(policy->'news') IS DISTINCT FROM 'object'
    THEN RAISE EXCEPTION 'Mixed event source policy unavailable.'; END IF;
    -- Rebuild the original selection at its original start. This comparison
    -- cannot reauthorize source collection or renew its expired call window.
    discovery:=gmi.derive_official_web_search(decode(input->>'original','hex'),started);
    SELECT count(*) FILTER(WHERE record#>>'{binding,request,version}'='official-web-search-v1'),
           count(*) FILTER(WHERE record#>>'{binding,request,version}'='official-web-extract-v1')
        INTO search_count,extract_count FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt;
    SELECT record INTO search FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt
            AND record#>>'{binding,request,version}'='official-web-search-v1';
    need_extract:=COALESCE(jsonb_typeof(search->'snapshot')='object'
        AND jsonb_array_length(search#>'{snapshot,candidates}')>0
        AND jsonb_typeof(web->'page_permission')='object',false);
    IF search_count<>(CASE WHEN discovery IS NULL THEN 0 ELSE 1 END)
       OR extract_count<>(CASE WHEN need_extract THEN 1 ELSE 0 END)
    THEN RAISE EXCEPTION 'Mixed event expected source inventory differs.'; END IF;
    FOR row IN SELECT * FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt LOOP
        b:=row.record->'binding'; request:=b->'request'; permissions:='[]'::jsonb;
        source_deadline:=started+make_interval(secs=>CASE request->>'version'
            WHEN 'official-web-search-v1' THEN 120 ELSE 240 END);
        provider:=(web->'provider_permission')||jsonb_build_object('expires_at',gmi.news_binding_time(source_deadline));
        IF request->>'version'='official-web-search-v1' THEN
            expected:=discovery;
        ELSE
            SELECT jsonb_agg(c ORDER BY ord) INTO expected
                FROM jsonb_array_elements(search#>'{snapshot,candidates}') WITH ORDINALITY s(c,ord) WHERE ord<=3;
            expected:=jsonb_build_object('version','official-web-extract-v1','search',discovery,
                'search_response_sha256',search#>'{snapshot,response_sha256}','pages',expected);
            page_grant:=(web->'page_permission')||jsonb_build_object('expires_at',gmi.news_binding_time(source_deadline));
            SELECT jsonb_agg(jsonb_build_object('url',p->'url','permission',page_grant) ORDER BY ord)
                INTO permissions FROM jsonb_array_elements(expected->'pages') WITH ORDINALITY s(p,ord);
            IF (web#>>'{page_permission,expires_at}')::timestamptz<source_deadline
               OR (web#>>'{page_permission,retention_until}')::timestamptz<=source_deadline
            THEN RAISE EXCEPTION 'Mixed event original page permission unavailable.'; END IF;
        END IF;
        IF request IS DISTINCT FROM expected OR source_deadline>deadline
           OR (web#>>'{provider_permission,expires_at}')::timestamptz<source_deadline
           OR (web#>>'{provider_permission,retention_until}')::timestamptz<=source_deadline
        THEN RAISE EXCEPTION 'Mixed event original web request or permission differs.'; END IF;
        expected:=jsonb_build_object('version','official-web-collection-binding-v1',
            'owner_user_id',p_owner,'attempt_id',p_attempt,'request_sha256',job.request_sha256,
            'parent_execution_sha256',execution.sha256,
            'policy_sha256',encode(sha256(gmi.news_binding_canonical(policy,0)),'hex'),
            'operation_id',row.operation_id,'session_id',job.session_id,'worker_id',job.worker_id,'fence',job.fence,
            'request',request,'supplier_quote',web->CASE request->>'version'
                WHEN 'official-web-search-v1' THEN 'search_quote' ELSE 'extract_quote' END,
            'provider_permission',provider,'page_permissions',permissions,
            'created_at',gmi.news_binding_time(started),'deadline_at',gmi.news_binding_time(source_deadline));
        IF b IS DISTINCT FROM expected
        THEN RAISE EXCEPTION 'Mixed event saved web binding differs.'; END IF;
    END LOOP;
    -- Independently verify journal chain, retained bytes and posted money.
    -- Unknown supplier credits remain held; this read never releases them.
    pages:=convert_from(gmi.read_official_web_event_input_internal(p_owner,p_attempt),'UTF8')::jsonb;
    records:=steam||(pages->'records');
    IF jsonb_array_length(records) NOT BETWEEN 1 AND 23
       OR (SELECT count(DISTINCT encode(sha256(gmi.news_binding_canonical(r,0)),'hex'))
            FROM jsonb_array_elements(records) r)<>jsonb_array_length(records)
    THEN RAISE EXCEPTION 'Mixed event requires usable unique substantive evidence.'; END IF;
    SELECT jsonb_agg(r ORDER BY encode(sha256(gmi.news_binding_canonical(r,0)),'hex'))
        INTO records FROM jsonb_array_elements(records) r;
    -- Command receipts store timestamptz as +00:00, while the typed journal
    -- serializes UTC as Z. Normalize only their typed time field before hashing;
    -- preserve receipt order, microseconds and every evidence/accounting field.
    journal_value:=(to_jsonb(journal)-ARRAY['binding_content','session_id','credential_digest','session_policy'])
        ||jsonb_build_object('version','news-collection-run-v1',
            'collection_receipts',(SELECT COALESCE(jsonb_agg(r||jsonb_build_object(
                'updated_at',gmi.news_binding_time((r->>'updated_at')::timestamptz)) ORDER BY ord),'[]'::jsonb)
                FROM jsonb_array_elements(journal.collection_receipts) WITH ORDINALITY receipts(r,ord)),
            'created_at',gmi.news_binding_time(journal.created_at),'updated_at',gmi.news_binding_time(journal.updated_at),
            'source_deadline_at',gmi.news_binding_time(journal.source_deadline_at),'closed_at',gmi.news_binding_time(journal.closed_at));
    scope:=jsonb_build_object('version','event-model-scope-v1','owner_user_id',p_owner,'attempt_id',p_attempt,
        'request_sha256',job.request_sha256,'parent_execution_sha256',execution.sha256,
        'checkpoint_sha256',encode(sha256(gmi.news_binding_canonical(checkpoint,0)),'hex'),
        'news_binding_sha256',journal.binding_sha256,
        'news_collection_sha256',encode(sha256(gmi.news_binding_canonical(journal_value,0)),'hex'),
        'web_collection_sha256',pages->'collection_sha256',
        'phase_started_at',gmi.news_binding_time(started),'phase_deadline_at',gmi.news_binding_time(deadline));
    RETURN gmi.news_binding_canonical(jsonb_build_object('scope',scope,'records',records,
        'cost',policy#>'{news,cost}','authorization_reference',policy->'authorization_reference'),0);
END;
$event_model_input$;
"""
